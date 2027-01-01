# ============================================================
# SNAPCHAT INTEGRATION — Akili PULSE Agent
# Goal: daily content strategy + streak tracking
#
# Snapchat's organic posting API is not available for third-party
# apps — this is industry-wide. Strategy: AKILI generates rich
# content briefs, visual direction, and Spotlight scripts and
# delivers them to the owner's Telegram automatically every morning.
# The owner shoots and posts from their phone. AKILI handles strategy.
#
# All handles/brand names resolve from config/accounts.json.
# ============================================================

import os
import json
import logging
import aiofiles
from datetime import datetime, timedelta
from config.accounts import (
    SNAPCHAT_ACCOUNT, INSTAGRAM_ACCOUNTS, TIKTOK_ACCOUNT,
    MUSIC_CONFIG, GITHUB_CONFIG, BRAND_WEBSITE, ORG_NAME,
)

log = logging.getLogger("PULSE.Snapchat")

STREAK_FILE = "akili-life/logs/snapchat_streak.json"

CREATOR_TARGETS = {
    "subscribers_needed":         50,
    "daily_posting_streak":       28,
    "min_story_views":           100,
    "spotlight_submissions_week":  3,
}

# ── Config-derived handles ────────────────────────────────────
def _ig_handle(role: str, fallback: str = "") -> str:
    for acc in INSTAGRAM_ACCOUNTS.values():
        if acc.get("role") == role and acc.get("handle"):
            return acc["handle"]
    return fallback

_IG_ALL      = [a["handle"] for a in INSTAGRAM_ACCOUNTS.values() if a.get("handle")]
_IG_PRIMARY  = _ig_handle("primary", _IG_ALL[0] if _IG_ALL else "")
_IG_PERSONAL = _ig_handle("personal", _IG_PRIMARY)
_IG_STUDIO   = _ig_handle("studio", _IG_PRIMARY)
_IG_BUSINESS = _ig_handle("business", _IG_PRIMARY)
_TT          = TIKTOK_ACCOUNT.get("handle", "")
_SNAP        = SNAPCHAT_ACCOUNT.get("handle", "")
_SITE        = BRAND_WEBSITE
_REPOS       = ", ".join(GITHUB_CONFIG.get("repos", [])[:4])
_STUDIO      = MUSIC_CONFIG.get("studio", "the studio")

CONTENT_PILLARS = {
    "music": {
        "theme":       "Music Monday / Fresh Friday",
        "description": "Unreleased music previews, studio snippets, listening sessions",
        "hook":        "Exclusive on Snap first 🎵",
        "visual":      "Close-up of speakers / headphones / studio screen with waveform",
        "filter":      "Keep it raw — minimal filter. Maybe a warm tone.",
        "text_style":  f"Bold white text, bottom third: caption + {_IG_PRIMARY}",
        "duration":    "10–15 sec Story / 30 sec Spotlight",
        "audio":       "Your own unreleased track playing in background",
        "cta":         f"Tap to listen 👆 | Full release {_IG_PRIMARY}",
    },
    "studio": {
        "theme":       "Studio Sessions",
        "description": f"{_STUDIO} process — recording, mixing, beat-making",
        "hook":        "Behind the beats 🎙️",
        "visual":      "Wide shot of studio booth OR overhead of mixing board",
        "filter":      "Slightly desaturated / moody — feels authentic",
        "text_style":  "Handwritten-style font: 'Day X in the studio'",
        "duration":    "10–20 sec — fast cuts work well",
        "audio":       "Ambient studio sound or beat playing softly",
        "cta":         f"Book a session → {_IG_STUDIO} | {_SITE}",
    },
    "founder": {
        "theme":       "Founder Life",
        "description": f"Day-in-life building {ORG_NAME} — meetings, code, decisions",
        "hook":        f"Building {ORG_NAME} from the inside 🔥",
        "visual":      "Screen recordings of product + face cam reaction / desk setup",
        "filter":      "Bright, natural light — professional but real",
        "text_style":  f"Clean sans-serif: 'Founder mode 💻 {_IG_BUSINESS}'",
        "duration":    "15–30 sec — show don't tell",
        "audio":       "Lo-fi instrumental or your own music quietly",
        "cta":         f"Follow the journey → {_IG_BUSINESS} | {_SITE}",
    },
    "tech": {
        "theme":       "Tech Tuesday",
        "description": f"{ORG_NAME} products — {_REPOS}",
        "hook":        f"The tech side of {ORG_NAME} 💡",
        "visual":      "Phone screen recording of the app / laptop with code",
        "filter":      "Cool blue tone — techy feel",
        "text_style":  f"Bold text: Product name + '{_IG_BUSINESS}'",
        "duration":    "15 sec — quick demo style",
        "audio":       "Upbeat track — feels like a product launch",
        "cta":         f"Try it → {_SITE}",
    },
    "personal": {
        "theme":       "Real Life",
        "description": "Lifestyle moments — travel, food, thoughts",
        "hook":        "Real life. No filter. 🌍",
        "visual":      "POV shots, selfie, street views — whatever is actually happening",
        "filter":      "No filter or subtle warmth — keep it real",
        "text_style":  "Casual: whatever comes to mind in the moment",
        "duration":    "Any length — this is the most natural",
        "audio":       "Ambient sound or trending audio",
        "cta":         f"Follow {_IG_PERSONAL} for the full journey",
    },
}

DAY_PILLAR = {
    "monday":    "music",
    "tuesday":   "tech",
    "wednesday": "founder",
    "thursday":  "studio",
    "friday":    "music",
    "saturday":  "studio",
    "sunday":    "personal",
}

SPOTLIGHT_SCRIPTS = {
    "music": (
        "0–3s:  Hook — play the most addictive part of the track loud\n"
        "3–10s: Show yourself nodding / vibing — make it feel real\n"
        "10–20s: Quick studio clip or listening party vibe\n"
        f"20–28s: Text overlay: 'Full track dropping soon {_IG_PRIMARY}'\n"
        "28–30s: End on the beat drop or big lyric moment"
    ),
    "studio": (
        "0–3s:  Wide shot walking into the studio — establish the vibe\n"
        "3–10s: Close-up of hands on keys or board\n"
        "10–20s: Play a snippet of what you're working on\n"
        "20–28s: Face cam reaction to playback — show the emotion\n"
        f"28–30s: Text: '{_STUDIO} 🎙️ {_IG_STUDIO}'"
    ),
    "founder": (
        "0–3s:  Morning desk setup or laptop opening — 'Let's build'\n"
        f"3–10s: Quick screen recording of {ORG_NAME} product or dashboard\n"
        "10–20s: Speak to camera: one sentence about what you shipped today\n"
        f"20–28s: Text overlay: 'Building {ORG_NAME} for the world 🌍'\n"
        f"28–30s: End on {_SITE}"
    ),
    "tech": (
        "0–3s:  App open on phone — logo reveal moment\n"
        "3–10s: Fast demo of the core feature\n"
        "10–20s: Text: problem → solution in 2 lines\n"
        f"20–28s: 'Built by {_IG_BUSINESS} | {_SITE}'\n"
        "28–30s: CTA: 'Check it out → link in bio'"
    ),
    "personal": (
        "0–3s:  Wherever you are right now — show it\n"
        "3–15s: One honest thought about the day / journey\n"
        "15–25s: Something visually interesting nearby\n"
        f"25–30s: 'Follow {_IG_PERSONAL} for the real journey 🌍'"
    ),
}


class SnapchatClient:
    """
    Snapchat strategy engine for the configured Snapchat account.
    Delivers daily content briefs, weekly queues, Spotlight scripts,
    and streak tracking to the owner via Telegram.
    """

    def __init__(self):
        self.account = SNAPCHAT_ACCOUNT
        self.handle = _SNAP
        os.makedirs("akili-life/logs", exist_ok=True)
        log.info(f"Snapchat: {self.handle} — Creator program mode (enhanced)")

    # ── Streak Tracking ───────────────────────────────────────

    async def load_streak(self) -> dict:
        if os.path.exists(STREAK_FILE):
            try:
                async with aiofiles.open(STREAK_FILE) as f:
                    content = await f.read()
                    return json.loads(content)
            except Exception:
                pass
        return {"streak": 0, "last_posted": None, "total_days": 0, "spotlight_this_week": 0}

    async def save_streak(self, data: dict):
        async with aiofiles.open(STREAK_FILE, "w") as f:
            await f.write(json.dumps(data, indent=2))

    async def mark_posted(self, include_spotlight: bool = False) -> str:
        data = await self.load_streak()
        today = datetime.now().strftime("%Y-%m-%d")
        last = data.get("last_posted")

        if last == today:
            return f"👻 Already marked today ({today}) as posted. Streak: {data['streak']} days."

        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        if last == yesterday:
            data["streak"] += 1
        elif last is None:
            data["streak"] = 1
        else:
            data["streak"] = 1

        data["last_posted"] = today
        data["total_days"] = data.get("total_days", 0) + 1
        if include_spotlight:
            data["spotlight_this_week"] = data.get("spotlight_this_week", 0) + 1

        await self.save_streak(data)
        needed = CREATOR_TARGETS["daily_posting_streak"]
        remaining = max(0, needed - data["streak"])
        msg = f"✅ Day marked! Streak: {data['streak']} days"
        if remaining > 0:
            msg += f" ({remaining} more for Creator program)"
        else:
            msg += " — Creator program target reached! 🎉"
        return msg

    async def get_streak_status(self) -> str:
        data = await self.load_streak()
        streak = data.get("streak", 0)
        last = data.get("last_posted", "never")
        total = data.get("total_days", 0)
        spotlight = data.get("spotlight_this_week", 0)
        needed = CREATOR_TARGETS["daily_posting_streak"]
        pct = min(100, int((streak / needed) * 100))

        bar_filled = int(pct / 5)
        bar = "█" * bar_filled + "░" * (20 - bar_filled)

        lines = [
            f"👻 SNAPCHAT STREAK TRACKER",
            f"Handle: @{self.handle}",
            f"",
            f"🔥 Current streak: {streak} days",
            f"📅 Last posted:    {last}",
            f"📊 Total days:     {total}",
            f"🌟 Spotlight/week: {spotlight}/{CREATOR_TARGETS['spotlight_submissions_week']}",
            f"",
            f"Creator Program Progress:",
            f"[{bar}] {pct}%",
            f"Target: {needed}-day streak",
            f"",
        ]

        if streak == 0:
            lines.append("⚠️  No streak active — post today to start!")
        elif streak < 7:
            lines.append(f"Keep going! {needed - streak} more days to Creator program.")
        elif streak < 14:
            lines.append(f"Solid! One week down. {needed - streak} to go.")
        elif streak < 28:
            lines.append(f"Almost there — {needed - streak} days left. Don't break it now!")
        else:
            lines.append("🏆 Creator program target reached!")

        lines.append("\nTo log today's post: send 'snapchat posted'")
        lines.append("To log a Spotlight: send 'snapchat spotlight posted'")
        return "\n".join(lines)

    # ── Rich Daily Content ────────────────────────────────────

    async def generate_rich_daily_content(self, day_override: str = None) -> dict:
        day = day_override or datetime.now().strftime("%A").lower()
        pillar_key = DAY_PILLAR.get(day, "personal")
        pillar = CONTENT_PILLARS[pillar_key]
        is_spotlight_day = day in ["tuesday", "thursday", "saturday"]
        streak = await self.load_streak()

        return {
            "date":        datetime.now().strftime("%Y-%m-%d"),
            "day":         day.capitalize(),
            "handle":      f"@{self.handle}",
            "pillar":      pillar_key,
            "theme":       pillar["theme"],
            "stories": [
                {
                    "slot":      "Morning (10AM)",
                    "hook":      pillar["hook"],
                    "concept":   pillar["description"],
                    "visual":    pillar["visual"],
                    "filter":    pillar["filter"],
                    "text":      pillar["text_style"],
                    "audio":     pillar["audio"],
                    "duration":  pillar["duration"],
                    "caption":   self._morning_caption(pillar_key),
                    "cta":       pillar["cta"],
                },
                {
                    "slot":      "Afternoon (2PM)",
                    "hook":      "Check-in moment 📍",
                    "concept":   "Wherever you are right now — make it interesting",
                    "visual":    "POV or surroundings — real and unplanned",
                    "filter":    "Whatever feels right in the moment",
                    "text":      "One honest line about the day so far",
                    "audio":     "Ambient sound works perfectly here",
                    "duration":  "5–10 sec — quick and real",
                    "caption":   f"Taking a break but the mind never stops 🧠 #{ORG_NAME}",
                    "cta":       f"Follow {_IG_PERSONAL}",
                },
                {
                    "slot":      "Evening (8PM)",
                    "hook":      "Day wrap 🌙",
                    "concept":   f"What got done today — {ORG_NAME} update or reflection",
                    "visual":    "Evening vibe — home, office, or wherever the day ends",
                    "filter":    "Warm, golden hour or low light",
                    "text":      "One win from today or what's coming tomorrow",
                    "audio":     "Your own music or calm lo-fi",
                    "duration":  "10–15 sec",
                    "caption":   self._evening_caption(pillar_key),
                    "cta":       f"Tomorrow we go again 🔥 {_IG_BUSINESS} | {_SITE}",
                },
            ],
            "spotlight": {
                "submit_today":  is_spotlight_day,
                "script":        SPOTLIGHT_SCRIPTS.get(pillar_key, SPOTLIGHT_SCRIPTS["personal"]),
                "caption":       f"{pillar['hook']} | {_IG_BUSINESS} | {_SITE} | #{pillar_key.capitalize()}",
                "tips":          self._spotlight_tips(),
            },
            "cross_platform": self._cross_platform_repurpose(pillar_key),
            "streak":            streak,
        }

    def _morning_caption(self, pillar: str) -> str:
        captions = {
            "music":   f"Can't stop listening to this 🎵 {_IG_PRIMARY}",
            "studio":  f"Early in the studio 🎙️ {_IG_STUDIO} — new music coming",
            "founder": f"Building day 💻 {_IG_BUSINESS} — {_SITE}",
            "tech":    f"{_REPOS}. One team. {_IG_BUSINESS}",
            "personal":"Another day. Another opportunity. Let's go 🌅",
        }
        return captions.get(pillar, f"{ORG_NAME}. Always building 🌍")

    def _evening_caption(self, pillar: str) -> str:
        captions = {
            "music":   f"This one's almost ready 👀 {_IG_PRIMARY}",
            "studio":  f"Long session but worth it 🔥 {_IG_STUDIO}",
            "founder": f"Shipped something today. {ORG_NAME} growing 🌍",
            "tech":    f"The tech stack is live. More soon 💡 {_SITE}",
            "personal":f"Real life is the content 🎬 {_IG_PERSONAL}",
        }
        return captions.get(pillar, f"Day done. {ORG_NAME} never stops 🌙")

    def _spotlight_tips(self) -> list:
        return [
            "Hook in the first 2 seconds — no slow intros",
            "Vertical 9:16 only — fills the whole screen",
            "Add text overlay so it works with sound off",
            "Use trending audio if it fits (boosts discovery)",
            "Submit between 6–9PM for best reach",
            "Don't repost the same clip as both Story and Spotlight",
        ]

    def _cross_platform_repurpose(self, pillar: str) -> dict:
        repurpose = {
            "music": {
                "tiktok":    f"Post the same 30-sec clip to {_TT} TikTok — different caption",
                "instagram": f"Reel on {_IG_PRIMARY} — same video, branded caption",
                "twitter":   f"Post the audio link + 'On Snap first 👀 {_SNAP}'",
            },
            "studio": {
                "tiktok":    "Studio process content performs well on TikTok — post immediately",
                "instagram": f"Reel on {_IG_STUDIO} with full studio tour caption",
                "twitter":   "Behind the beats thread — link to Snap for full video",
            },
            "founder": {
                "tiktok":    "Founder day-in-life — post same clip to TikTok with #FounderLife",
                "instagram": f"{_IG_PERSONAL} or {_IG_BUSINESS} Reel — add longer caption",
                "linkedin":  "Screenshot the key insight as a LinkedIn text post",
            },
            "tech": {
                "tiktok":    "App demo performs great on TikTok — post same clip",
                "instagram": f"{_IG_BUSINESS} Reel — add product description in caption",
                "linkedin":  "Share the product update as a LinkedIn post for B2B audience",
            },
            "personal": {
                "instagram": f"Personal story or casual post on {_IG_PERSONAL}",
                "twitter":   "Quote the moment in a tweet — link back to Snap",
            },
        }
        return repurpose.get(pillar, {})

    # ── Weekly Queue ──────────────────────────────────────────

    async def generate_weekly_queue(self) -> str:
        today = datetime.now()
        lines = [
            f"👻 SNAPCHAT WEEKLY QUEUE",
            f"Week of {today.strftime('%B %d, %Y')}",
            f"Handle: @{self.handle}",
            f"",
            "━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ]

        days = ["monday","tuesday","wednesday","thursday","friday","saturday","sunday"]
        today_name = today.strftime("%A").lower()
        today_idx = days.index(today_name) if today_name in days else 0

        for i, day in enumerate(days):
            pillar_key = DAY_PILLAR[day]
            pillar = CONTENT_PILLARS[pillar_key]
            is_spotlight = day in ["tuesday", "thursday", "saturday"]
            date = today + timedelta(days=(i - today_idx))

            marker = " ← TODAY" if i == today_idx else ""
            lines.append(f"\n📅 {day.capitalize()} {date.strftime('%b %d')}{marker}")
            lines.append(f"   Pillar: {pillar['theme']}")
            lines.append(f"   Hook: {pillar['hook']}")
            lines.append(f"   Visual: {pillar['visual']}")
            if is_spotlight:
                lines.append(f"   🌟 SPOTLIGHT DAY — 30-sec script ready")
            lines.append(f"   Caption: {self._morning_caption(pillar_key)}")

        lines.append("\n━━━━━━━━━━━━━━━━━━━━━━━━━━")
        lines.append(f"\n🌟 Spotlight days: Tuesday, Thursday, Saturday")
        lines.append(f"📊 Creator targets: {CREATOR_TARGETS['spotlight_submissions_week']}x Spotlight/week · {CREATOR_TARGETS['daily_posting_streak']}-day streak")
        lines.append(f"\nSend 'snapchat [day]' for full brief on any day")
        lines.append("Send 'snapchat posted' after each day to track streak")
        return "\n".join(lines)

    # ── Telegram Formatting ───────────────────────────────────

    def format_rich_brief(self, plan: dict) -> str:
        p = plan
        streak_data = p.get("streak", {})
        streak_count = streak_data.get("streak", 0)

        lines = [
            f"👻 SNAPCHAT BRIEF — {p['day']} {p['date']}",
            f"Pillar: {p['theme'].upper()}",
            f"🔥 Streak: {streak_count} days",
            f"",
            f"━━━━━━━━━━━━━━━━━━━━━━━━━━",
        ]

        for story in p["stories"]:
            lines.append(f"\n⏰ {story['slot']}")
            lines.append(f"   Hook:    {story['hook']}")
            lines.append(f"   Shoot:   {story['visual']}")
            lines.append(f"   Filter:  {story['filter']}")
            lines.append(f"   Text:    {story['text']}")
            lines.append(f"   Audio:   {story['audio']}")
            lines.append(f"   Length:  {story['duration']}")
            lines.append(f"   Caption: {story['caption']}")
            lines.append(f"   CTA:     {story['cta']}")

        spot = p["spotlight"]
        if spot["submit_today"]:
            lines.append(f"\n🌟 SPOTLIGHT — SUBMIT TODAY")
            lines.append(f"   Script:")
            for line in spot["script"].split("\n"):
                lines.append(f"   {line}")
            lines.append(f"\n   Caption: {spot['caption']}")
            lines.append(f"\n   Tips:")
            for tip in spot["tips"][:3]:
                lines.append(f"   • {tip}")
        else:
            lines.append(f"\n⚪ No Spotlight today — next: Tue/Thu/Sat")

        if p.get("cross_platform"):
            lines.append(f"\n🔄 CROSS-POST THIS CONTENT:")
            for platform, instruction in p["cross_platform"].items():
                lines.append(f"   {platform.capitalize()}: {instruction}")

        lines.append(f"\n━━━━━━━━━━━━━━━━━━━━━━━━━━")
        lines.append("✅ Done posting? Send 'snapchat posted' to log your streak")
        return "\n".join(lines)

    # ── Status ────────────────────────────────────────────────

    async def format_status(self) -> str:
        streak = await self.load_streak()
        return (
            f"👻 SNAPCHAT STATUS\n"
            f"  ✅ @{self.handle} — strategy engine active\n"
            f"  🔥 Streak: {streak.get('streak', 0)} days\n"
            f"  📌 Goal: Snapchat Creator program ({CREATOR_TARGETS['daily_posting_streak']}-day streak)\n"
            f"  📬 Auto-brief: daily at 9AM via Telegram\n"
            f"  💡 Organic API limited — briefs + manual posting strategy"
        )
