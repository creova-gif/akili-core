# ============================================================
# PULSE SCHEDULER — Phase 3A
# Auto-generates content on schedule, sends to Telegram for approval
# POST / EDIT / SKIP approval flow via Telegram
# ============================================================

import asyncio
import json
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo
from anthropic import AsyncAnthropic

ET = ZoneInfo("America/Toronto")   # EDT in summer, EST in winter — auto-adjusts


def _et_now() -> datetime:
    """Current time in Eastern Time (handles DST automatically)."""
    return datetime.now(ET)

log = logging.getLogger("PULSE.Scheduler")

ANTHROPIC_KEY  = os.environ.get("ANTHROPIC_API_KEY", "")
AKILI_OWNER_CHAT_ID = os.environ.get("AKILI_OWNER_CHAT_ID", "")

from config.accounts import (
    INSTAGRAM_ACCOUNTS, TWITTER_ACCOUNT, TIKTOK_ACCOUNT, SNAPCHAT_ACCOUNT,
    LINKEDIN_ACCOUNTS, FACEBOOK_ACCOUNTS, OWNER_NAME, ORG_NAME,
    BRAND_WEBSITE, CROSS_PROMO_TAGS,
    WEEKLY_THEMES as _CFG_THEMES, POSTING_SCHEDULE as _CFG_SCHEDULE,
)
from config.knowledge_loader import get_knowledge_for_agent
from agents.pulse import HASHTAG_SETS

# Themes from config/accounts.json — map name/focus → theme/focus keyed by weekday
WEEKLY_THEMES = {
    day.capitalize(): {"theme": t.get("name", "Brand"), "focus": t.get("focus", "")}
    for day, t in _CFG_THEMES.items()
}

# Posting hours (local time) from config posting_schedule — "H:MM" → hour int
POST_SCHEDULE = {
    platform: [int(t.split(":")[0]) for t in times]
    for platform, times in _CFG_SCHEDULE.items()
}

PLATFORM_ACCOUNTS = {
    "instagram": [f"@{a['handle']}" for a in INSTAGRAM_ACCOUNTS.values() if a.get("handle")],
    "twitter":   [TWITTER_ACCOUNT["handle"]] if TWITTER_ACCOUNT.get("handle") else [],
    "linkedin":  [a["label"] for a in LINKEDIN_ACCOUNTS.values() if a.get("label")],
    "tiktok":    [TIKTOK_ACCOUNT["handle"]] if TIKTOK_ACCOUNT.get("handle") else [],
    "facebook":  [a["label"] for a in FACEBOOK_ACCOUNTS.values() if a.get("label")],
}

_tag_lines = "\n".join(f"{k.title()}: {' '.join(v)}" for k, v in HASHTAG_SETS.items())
BRAND_VOICE = f"""You are writing content for {OWNER_NAME} — founder of {ORG_NAME}.
VOICE: authentic, visionary, confident — defined in config/knowledge.json. Never corporate. Never generic.
MANDATORY: Every post mentions at least one of: {', '.join(CROSS_PROMO_TAGS) or BRAND_WEBSITE}
HASHTAG SETS:
{_tag_lines}

{get_knowledge_for_agent("PULSE")}"""

PLATFORM_RULES = {
    "instagram": "Instagram post: engaging caption 150-220 chars, 8-12 hashtags, strong opening line, emoji where natural.",
    "twitter":   "Twitter/X: punchy tweet max 260 chars OR 4-tweet thread. Max 3 hashtags.",
    "linkedin":  "LinkedIn: professional 150-300 words. Thought leadership. 3-5 hashtags.",
    "tiktok":    "TikTok caption: short 80-120 chars, trend-aware, with video concept in [brackets].",
    "facebook":  f"Facebook: conversational, community feel, 100-200 chars, link to {BRAND_WEBSITE}.",
}


class PulseScheduler:
    def __init__(self, telegram_app, integrations=None):
        self.app          = telegram_app
        self.integrations = integrations
        self.client       = AsyncAnthropic(api_key=ANTHROPIC_KEY)
        self.pending      = {}
        log.info("PULSE Scheduler initialized")

    async def run(self):
        while True:
            now    = _et_now()          # Eastern Time — auto EDT/EST
            hour   = now.hour
            minute = now.minute
            day    = now.strftime("%A")

            if minute == 0:
                for platform, hours in POST_SCHEDULE.items():
                    if hour in hours:
                        await self._trigger_post(platform, day, hour)

            await asyncio.sleep(60)

    async def _trigger_post(self, platform: str, day: str, hour: int):
        theme_data = WEEKLY_THEMES.get(day, {"theme": ORG_NAME, "focus": "brand story"})
        log.info(f"[Scheduler] Generating {platform} post — {day} {hour}:00")
        try:
            content     = await self._generate_content(platform, theme_data, day)
            approval_id = f"{platform}_{day}_{hour}"
            self.pending[approval_id] = {
                "platform": platform,
                "content":  content,
                "day":      day,
                "hour":     hour,
                "accounts": PLATFORM_ACCOUNTS.get(platform, []),
            }
            await self._request_approval(approval_id, platform, content, theme_data["theme"])
        except Exception as e:
            log.error(f"[Scheduler] Error generating {platform} post: {e}")

    async def _generate_content(self, platform: str, theme_data: dict, day: str) -> dict:
        prompt = f"""Today is {day}. Theme: {theme_data['theme']}. Focus: {theme_data['focus']}.
Platform: {platform}. Rule: {PLATFORM_RULES.get(platform, '')}

Write the post. Return ONLY valid JSON (no markdown):
{{"caption": "post text ready to copy-paste", "hashtags": ["tag1", "tag2"], "notes": "image/video suggestion"}}"""

        try:
            response = await self.client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=600,
                system=BRAND_VOICE,
                messages=[{"role": "user", "content": prompt}]
            )
            text = response.content[0].text.strip().replace("```json", "").replace("```", "").strip()
            return json.loads(text)
        except Exception as e:
            log.error(f"[PULSE Scheduler] AI generation error: {e}")
            raise e

    async def _request_approval(self, approval_id: str, platform: str, content: dict, theme: str):
        caption  = content.get("caption", "")
        hashtags = " ".join(content.get("hashtags", []))
        notes    = content.get("notes", "")
        accounts = PLATFORM_ACCOUNTS.get(platform, [])

        PLATFORM_EMOJI = {
            "instagram": "📸", "twitter": "🐦", "linkedin": "💼",
            "tiktok": "🎵", "facebook": "👤"
        }
        emoji = PLATFORM_EMOJI.get(platform, "📡")

        msg = (
            f"📡 <b>PULSE — POST APPROVAL</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"{emoji} <b>{platform.upper()}</b>  ·  {theme}\n"
            f"Accounts: <code>{', '.join(accounts)}</code>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"{caption}\n\n"
            f"<i>{hashtags}</i>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📸 <i>{notes}</i>\n\n"
            f"▸ ✅ <code>POST {approval_id}</code>\n"
            f"▸ ✏️ <code>EDIT {approval_id} [your text]</code>\n"
            f"▸ ❌ <code>SKIP {approval_id}</code>"
        )
        await self.app.bot.send_message(chat_id=AKILI_OWNER_CHAT_ID, text=msg, parse_mode="HTML")
        log.info(f"[Scheduler] Approval request sent: {approval_id}")

    async def handle_approval(self, text: str) -> str | None:
        text = text.strip()

        if text.upper().startswith("POST "):
            approval_id = text.split(" ", 1)[1].strip()
            if approval_id in self.pending:
                post = self.pending.pop(approval_id)
                await self._execute_post(post)
                return f"✅ Posted to {post['platform'].upper()} — {', '.join(post['accounts'])}"
            return f"⚠️ No pending post: {approval_id}"

        elif text.upper().startswith("SKIP "):
            approval_id = text.split(" ", 1)[1].strip()
            if approval_id in self.pending:
                self.pending.pop(approval_id)
                return f"⏭ Skipped: {approval_id}"
            return f"⚠️ No pending post: {approval_id}"

        elif text.upper().startswith("EDIT "):
            parts = text.split(" ", 2)
            if len(parts) >= 3:
                approval_id  = parts[1]
                new_caption  = parts[2]
                if approval_id in self.pending:
                    self.pending[approval_id]["content"]["caption"] = new_caption
                    post = self.pending.pop(approval_id)
                    await self._execute_post(post)
                    return f"✏️ Edited + posted to {post['platform'].upper()}"
            return "⚠️ Edit format: EDIT [id] [new caption]"

        return None

    async def _execute_post(self, post: dict):
        platform = post["platform"]
        content  = post["content"]
        caption  = content.get("caption", "")
        hashtags = " ".join(content.get("hashtags", []))
        full_text = f"{caption}\n\n{hashtags}".strip()

        log.info(f"[Scheduler] Executing {platform} post")
        try:
            if platform == "twitter" and self.integrations:
                await self.integrations.twitter.post_tweet(full_text[:280])

            elif platform == "linkedin" and self.integrations:
                await self.integrations.linkedin.post_text(full_text)

            elif platform in ("instagram", "tiktok", "facebook"):
                await self.app.bot.send_message(
                    chat_id=AKILI_OWNER_CHAT_ID,
                    text=(
                        f"📸 {platform.upper()} approved!\n\n"
                        f"Caption:\n{full_text}\n\n"
                        f"Post manually or reply: POSTMEDIA {platform} [image_url]"
                    )
                )
            log.info(f"[Scheduler] ✅ {platform} complete")
        except Exception as e:
            log.error(f"[Scheduler] Post error: {e}")
            await self.app.bot.send_message(
                chat_id=AKILI_OWNER_CHAT_ID,
                text=f"⚠️ PULSE: Failed to post to {platform}: {e}"
            )

    def list_pending(self) -> str:
        if not self.pending:
            return "📡 PULSE — No posts pending approval right now."
        lines = ["📡 PULSE — Pending Approvals\n━━━━━━━━━━━━━━━━━━━━\n"]
        for aid, post in self.pending.items():
            preview = post["content"].get("caption", "")[:55]
            platform = post["platform"].upper()
            lines.append(f"▸ {platform}  ·  <code>{aid}</code>\n  {preview}...\n")
        lines.append("━━━━━━━━━━━━━━━━━━━━")
        lines.append("Reply POST/EDIT/SKIP [id] to action each one.")
        return "\n".join(lines)
