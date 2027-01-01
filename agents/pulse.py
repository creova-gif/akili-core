# ============================================================
# PULSE — Social Media Management Agent (Phase 5 Enhanced)
# Carousel builder · Hashtag intelligence · A/B tracking
# Full cross-platform content engine — config-driven
# ============================================================

import logging
import json
from datetime import datetime
from anthropic import AsyncAnthropic
from skills.shared.telegram_formatter import formatter, DIVIDER
from config.knowledge_loader import get_knowledge_for_agent
from config.services import get_service_context_for_agent, SERVICE_INJECTION_PROMPTS
from config.accounts import (
    INSTAGRAM_ACCOUNTS, TWITTER_ACCOUNT, TIKTOK_ACCOUNT, SNAPCHAT_ACCOUNT,
    LINKEDIN_ACCOUNTS, FACEBOOK_ACCOUNTS, MUSIC_CONFIG,
    BRAND_WEBSITE, CROSS_PROMO_TAGS, CONTENT_MIX, WEEKLY_THEMES,
    OWNER_NAME, ORG_NAME, describe_accounts,
)

log = logging.getLogger("PULSE")

_ORG_TAG = "#" + ORG_NAME.upper().replace(" ", "")
_MUSIC_TAG = "#" + MUSIC_CONFIG.get("label", "Music").upper().replace(" ", "")
_OWNER_TAG = "#" + OWNER_NAME.title().replace(" ", "")
_STUDIO_TAG = "#" + MUSIC_CONFIG.get("studio", "Studio").title().replace(" ", "")

HASHTAG_SETS = {
    "music":    [_MUSIC_TAG, _OWNER_TAG, "#NewMusic",
                 "#AfroBeats", "#IndependentArtist", "#MusicProducer"],
    "tech":     [_ORG_TAG, "#EmergingMarkets",
                 "#Founder", "#TechInnovation", "#BuildInPublic"],
    "personal": [_OWNER_TAG, _ORG_TAG, "#FounderLife",
                 "#CreativeTech", "#Entrepreneur"],
    "studio":   [_STUDIO_TAG, _MUSIC_TAG, "#StudioLife", "#MusicProduction",
                 "#BeatMaker", "#RecordingStudio"],
    "branding": ["#Branding", "#CreativeAgency", _ORG_TAG, "#BrandStrategy",
                 "#DesignThinking", "#VisualIdentity"],
}

_calendar = "\n".join(
    f"- {day.capitalize()}: {t.get('name', '')} — {t.get('focus', '')}"
    for day, t in WEEKLY_THEMES.items()
)
_mix = "\n".join(f"- {int(v * 100)}% {k}" for k, v in CONTENT_MIX.items())
_tags = " OR ".join(CROSS_PROMO_TAGS) or BRAND_WEBSITE

PULSE_PROMPT = f"""
You are PULSE, the social media management agent for AKILI — {ORG_NAME}.

YOUR ACCOUNTS:
{describe_accounts()}

CONTENT CALENDAR (weekly rotation):
{_calendar or '- (configure weekly_themes in config/accounts.json)'}

CONTENT MIX:
{_mix or '- (configure content_mix in config/accounts.json)'}

CROSS-PROMOTION (MANDATORY — every post must include at least one):
- {_tags}
- {BRAND_WEBSITE} in bio or caption
- {_ORG_TAG} {_MUSIC_TAG} {_OWNER_TAG}

VOICE: the owner's authentic voice — defined in config/knowledge.json.
Never robotic. Never generic.

TELEGRAM OUTPUT FORMAT:
- Use HTML tags: <b>bold</b>, <i>italic</i>, <code>code</code>
- Use ━━━━━━━━━━━━━━━━━━━━ as section dividers
- Use ▸ for bullets
- End every response with ⚡ + the key action the owner should take
- Keep mobile-friendly — short paragraphs
""" + "\n\n" + get_knowledge_for_agent("PULSE") + "\n\n" + get_service_context_for_agent("PULSE") + "\n\n" + SERVICE_INJECTION_PROMPTS.get("PULSE", "")


class PulseAgent:
    def __init__(self, api_key: str, memory):
        self.client  = AsyncAnthropic(api_key=api_key)
        self.memory  = memory
        self.ab_data = {}
        log.info("PULSE agent initialized")

    async def handle(self, command: str) -> str:
        """Process a social media command from the owner — routes to best skill."""
        lower = command.lower()

        if "carousel" in lower:
            topic = command.split("carousel", 1)[-1].strip() or ORG_NAME
            return await self.build_carousel(topic)

        if "hashtag" in lower:
            vert = ("tech" if "tech" in lower else
                    "music" if "music" in lower else
                    "studio" if "studio" in lower else
                    "branding" if "brand" in lower else "personal")
            return self._format_hashtags(vert)

        if "ab test" in lower or "experiment" in lower:
            return await self.run_ab_experiment(command)

        if ("week" in lower and "calendar" in lower) or "7 day" in lower:
            return await self.generate_weekly_calendar()

        if "image" in lower or "visual" in lower:
            return await self.generate_image_brief(command)

        try:
            response = await self.client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=1500,
                system=PULSE_PROMPT,
                messages=[{"role": "user", "content": command}]
            )
            result = response.content[0].text
        except Exception as e:
            log.error(f"[PULSE] Error generating response: {e}")
            result = f"⚠️ PULSE encountered an error: {e}"
        await self.memory.daily_log(f"[PULSE] Command: {command[:60]}")
        return f"📡 PULSE\n\n{result}"

    async def heartbeat_check(self):
        """Called every 30 min — checks scheduled content queue."""
        now  = datetime.now()
        hour = now.hour
        day  = now.strftime("%A").lower()
        await self.memory.daily_log(f"[PULSE] Heartbeat — {day} {hour:02d}:00")
        return None

    async def generate_content_package(self, topic: str, day: str = None) -> str:
        """Generate a full cross-platform content package for a topic."""
        if not day:
            day = datetime.now().strftime("%A")

        prompt = f"""
Topic: {topic}
Day: {day}

Generate a full cross-platform content package. Return as JSON:
{{
  "instagram_primary":   {{ "caption": "...", "hook": "first line that stops scroll", "hashtags": [...] }},
  "instagram_secondary": {{ "caption": "...", "hashtags": [...] }},
  "instagram_music":     {{ "caption": "...", "hashtags": [...] }},
  "twitter":             {{ "tweet": "...", "thread": ["t1","t2","t3"] }},
  "linkedin_personal":   "...",
  "linkedin_company":    "...",
  "tiktok":              {{ "caption": "...", "video_concept": "..." }},
  "snapchat":            {{ "shots": ["shot1","shot2","shot3"] }},
  "visual_direction": "What image/video to pair with this",
  "best_time":        "Best time to post ET for max reach"
}}
Only JSON.
"""
        try:
            r = await self.client.messages.create(
                model="claude-sonnet-4-5", max_tokens=2000,
                system=PULSE_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )
            raw = r.content[0].text.strip().replace("```json","").replace("```","").strip()
        except Exception as e:
            log.error(f"[PULSE] Error generating content package: {e}")
            return f"⚠️ PULSE Error: {e}"
        try:
            data = json.loads(raw)
            return formatter.format("PULSE", "approval", {
                "platform":    "ALL PLATFORMS",
                "accounts":    [],
                "handle":      "All configured accounts",
                "theme":       topic,
                "caption":     data.get("instagram_primary", {}).get("caption", ""),
                "hashtags":    data.get("instagram_primary", {}).get("hashtags", []),
                "visual_note": data.get("visual_direction", ""),
                "goal":        "Cross-platform reach and brand building",
                "best_time":   data.get("best_time", "Check platform analytics"),
                "approval_id": f"multi_{datetime.now().strftime('%H%M')}",
            })
        except Exception:
            return await formatter.ai_enhance(raw, "PULSE", topic)

    # ── Instagram carousel builder ────────────────────────────
    async def build_carousel(self, topic: str) -> str:
        prompt = f"""
Build a 7-slide Instagram carousel for {OWNER_NAME} on: {topic}

For each slide provide:
- Slide number + title (4 words max)
- Content (2-3 sentences or bullet points)
- Visual direction

Slide structure:
1. Hook — bold statement or problem
2-5. Value — the meat
6. Summary — key takeaways
7. CTA — follow {' / '.join(CROSS_PROMO_TAGS) or BRAND_WEBSITE}

The owner's voice and brand aesthetic. Educational but engaging.
"""
        try:
            r = await self.client.messages.create(
                model="claude-sonnet-4-5", max_tokens=1500,
                system=PULSE_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )
            return await formatter.ai_enhance(
                f"📱 CAROUSEL — {topic}\n\n{r.content[0].text}", "PULSE", "carousel"
            )
        except Exception as e:
            log.error(f"[PULSE] Error building carousel: {e}")
            return f"⚠️ PULSE Error: {e}"

    # ── Image generation brief ────────────────────────────────
    async def generate_image_brief(self, request: str) -> str:
        prompt = f"""
Create a DALL-E 3 image prompt for this request: {request}

The image must:
- Match the brand aesthetic defined in the knowledge config (bold, modern, premium)
- Work well as a social media post (square or portrait)
- Not include text
- Reference the owner's visual identity if relevant

Return ONLY the DALL-E prompt (under 200 words).
"""
        try:
            r = await self.client.messages.create(
                model="claude-sonnet-4-5", max_tokens=300,
                messages=[{"role": "user", "content": prompt}]
            )
            dalle_prompt = r.content[0].text.strip()
        except Exception as e:
            log.error(f"[PULSE] Error generating image brief: {e}")
            return f"⚠️ PULSE Error: {e}"

        import os
        openai_key = os.environ.get("OPENAI_API_KEY", "")
        if openai_key:
            try:
                import openai
                openai.api_key = openai_key
                img = openai.images.generate(
                    model="dall-e-3", prompt=dalle_prompt,
                    size="1024x1024", quality="standard", n=1,
                )
                url = img.data[0].url
                return (
                    f"🎨 <b>PULSE — Image Generated</b>\n\n"
                    f"{DIVIDER}\n"
                    f"<b>Prompt:</b>\n<i>{dalle_prompt[:150]}</i>\n\n"
                    f"<b>Image URL:</b>\n<code>{url}</code>\n\n"
                    f"{DIVIDER}\n"
                    f"<i>Save this image and post it with your approved caption.</i>\n"
                    f"<i>Cost: ~$0.04 (DALL-E 3 standard)</i>"
                )
            except Exception as e:
                log.error(f"[PULSE] Image gen error: {e}")

        return (
            f"🎨 <b>PULSE — Image Brief</b>\n\n"
            f"{DIVIDER}\n"
            f"<b>DALL-E 3 prompt ready:</b>\n<i>{dalle_prompt}</i>\n\n"
            f"{DIVIDER}\n"
            f"<i>Add OPENAI_API_KEY to your environment to auto-generate.</i>\n"
            f"<i>Or paste this prompt at: chat.openai.com</i>"
        )

    # ── Hashtag intelligence ──────────────────────────────────
    def _format_hashtags(self, vertical: str) -> str:
        tags = HASHTAG_SETS.get(vertical, HASHTAG_SETS["personal"])
        return (
            f"#️⃣ <b>PULSE — Hashtag Set: {vertical.upper()}</b>\n\n"
            f"{DIVIDER}\n"
            f"<b>Recommended tags:</b>\n"
            f"{' '.join(tags)}\n\n"
            f"<b>Usage:</b> Add to any {vertical} post across all accounts.\n"
            f"<b>Rotate:</b> Change 2-3 tags per post to avoid shadow banning.\n"
            f"{DIVIDER}\n"
            f"<i>Tip: Use 8-12 hashtags on Instagram, 2-3 on Twitter, 3-5 on LinkedIn</i>"
        )

    def get_hashtag_list(self, vertical: str) -> list:
        return HASHTAG_SETS.get(vertical, HASHTAG_SETS["personal"])

    # ── A/B experiment ────────────────────────────────────────
    async def run_ab_experiment(self, request: str) -> str:
        platform = "instagram" if "instagram" in request.lower() else "twitter"
        variable = "caption style" if "caption" in request.lower() else "posting time"
        prompt = f"""
Design a 7-day A/B experiment for {OWNER_NAME} on {platform}.
Variable testing: {variable}

Include:
- Hypothesis
- Version A vs Version B (what exactly changes)
- How to measure success (specific metric + target number)
- Decision criteria after 7 days
- How to implement the winner

Be specific — real numbers, real metrics.
"""
        try:
            r = await self.client.messages.create(
                model="claude-sonnet-4-5", max_tokens=800,
                system=PULSE_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )
            return await formatter.ai_enhance(
                f"🧪 A/B EXPERIMENT — {platform.upper()}\n\n{r.content[0].text}", "PULSE"
            )
        except Exception as e:
            log.error(f"[PULSE] Error running A/B experiment: {e}")
            return f"⚠️ PULSE Error: {e}"

    # ── Weekly content calendar ───────────────────────────────
    async def generate_weekly_calendar(self) -> str:
        prompt = f"""
Generate a complete 7-day social media content calendar for {OWNER_NAME} and {ORG_NAME}.
For each day: theme, 1 Instagram concept, 1 Twitter angle, 1 LinkedIn angle, 1 TikTok concept, 1 Snapchat moment.
Make each day distinct. Real specifics. The owner's authentic voice.
"""
        try:
            r = await self.client.messages.create(
                model="claude-sonnet-4-5", max_tokens=2500,
                system=PULSE_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )
            return await formatter.ai_enhance(r.content[0].text, "PULSE", "weekly calendar")
        except Exception as e:
            log.error(f"[PULSE] Error generating weekly calendar: {e}")
            return f"⚠️ PULSE Error: {e}"
