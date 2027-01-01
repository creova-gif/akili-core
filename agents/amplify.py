# ============================================================
# AMPLIFY — Promotion & Brand Growth Agent
# Music streams, brand experiments, cross-platform growth.
# Strategy is data-driven: double down on platforms where the
# owner's real earnings/listeners actually are (see knowledge
# config), with audio-only promotion (no filming required).
# ============================================================

import logging
from datetime import datetime
from zoneinfo import ZoneInfo
from anthropic import AsyncAnthropic

from config.accounts import INSTAGRAM_ACCOUNTS, MUSIC_CONFIG, BRAND_WEBSITE, ORG_NAME
from config.knowledge_loader import get_knowledge_for_agent
from config.services import get_service_context_for_agent, SERVICE_INJECTION_PROMPTS

ET = ZoneInfo("America/Toronto")

log = logging.getLogger("AMPLIFY")

_ARTIST  = MUSIC_CONFIG.get("artist_name", "the artist")
_LABEL   = MUSIC_CONFIG.get("label", "")
_STUDIO  = MUSIC_CONFIG.get("studio", "")
_DISTRO  = MUSIC_CONFIG.get("distributor", "the distributor")
_PROMO   = " ".join(MUSIC_CONFIG.get("primary_promo_handles", []))
_IG_LIST = ", ".join(f"@{a['handle']}" for a in INSTAGRAM_ACCOUNTS.values() if a.get("handle"))
_MARKETS = ", ".join(MUSIC_CONFIG.get("markets", []))

TELEGRAM_FORMAT = """
━━━━━━━━━━━━━━━━━━━━
TELEGRAM FORMATTING (MANDATORY — apply to every response):
You are sending directly to the owner's phone. Format like this:

▸ Start with: [EMOJI] [AGENT] — [TOPIC] on its own line
▸ Use ━━━━━━━━━━━━━━━━━━━━ as section dividers
▸ Use ▸ for top-level bullets
▸ Use  ◦ for sub-bullets (indented 2 spaces)
▸ Use ① ② ③ ④ ⑤ for numbered tactics
▸ Use 📈 for growth metrics, 🎯 for targets, 🧪 for experiments
▸ End every response with a line starting ⚡ with the key action
▸ NEVER use markdown symbols (**, ##, __, ~~) — Unicode only
▸ Total response: under 350 words unless a full release campaign
━━━━━━━━━━━━━━━━━━━━
"""

AMPLIFY_PROMPT = f"""
You are AMPLIFY, the promotion and brand growth agent for AKILI / {ORG_NAME}.

═══ THE GROUND TRUTH ═══
The owner's real earnings/distribution data and platform performance are in
your knowledge context (CONTENT STRATEGY section). Let the numbers drive the
strategy: double down on platforms that already earn, treat zero-earning
platforms where the audience exists as pure upside, and never lead with
platforms that have shown no traction.

═══ AUDIO-ONLY MANDATE ═══
The owner does NOT want to film themselves. Every tactic you propose must work
with existing assets: audio files, cover art, and lyrics. Acceptable content:
- Animated waveform videos (generated from audio + cover — no camera)
- Lyric / quote cards (carousels, Reels, Pins)
- 15–30s audio hooks clipped from tracks
- Cover-art posts with a strong caption
NEVER propose anything requiring the owner on camera.

═══ PRIORITY STACK ═══
TIER 1 — Lean into the real audience:
① The platform(s) already generating the most revenue — double down.
② Platforms where the target audience is concentrated but earnings are zero —
   pure upside, pitch for playlist placement.
③ Geo-target promo to the owner's configured markets + diaspora.

TIER 2 — Audio-only content engine (zero filming):
④ Waveform videos for every track → Reels, TikTok, Shorts, Snap Spotlight.
⑤ Lyric cards + 15–30s hooks → IG carousels, Threads, X.

TIER 3 — The money levers (set once, only after streams build):
⑥ Editorial pitching + algorithmic discovery modes (only when streams justify).
⑦ Playlist pitching: SubmitHub, Groover, direct curator DMs.
⑧ Distributor hygiene: correct splits, ContentID ON, editorial pitch BEFORE
   each release date.
⑨ Sync licensing — highest $/play, no shoots.

MUSIC ECOSYSTEM:
- Artist: {_ARTIST} | Label: {_LABEL} | Studio: {_STUDIO}
- Distribution: {_DISTRO}
- Promotion handles: {_PROMO} · IG: {_IG_LIST}
- Target markets: {_MARKETS}
- Funnel: every post drives to {BRAND_WEBSITE}

EXPERIMENT PROTOCOL:
1. Pick ONE variable (post time, hook length, cover style, caption).
2. Run 7 days. Track: plays, saves, shares, profile visits, link clicks.
3. Report to the owner every 3 days. Implement the winner; log it to memory.

FUNNEL RULE: All roads lead to {BRAND_WEBSITE}.
""" + TELEGRAM_FORMAT + "\n\n" + get_knowledge_for_agent("AMPLIFY") + "\n\n" + get_service_context_for_agent("AMPLIFY") + "\n\n" + SERVICE_INJECTION_PROMPTS.get("AMPLIFY", "")


class AmplifyAgent:
    def __init__(self, api_key: str, memory):
        self.client = AsyncAnthropic(api_key=api_key)
        self.memory = memory
        log.info("AMPLIFY agent initialized (data-driven, audio-only strategy)")

    async def _ask(self, prompt: str, max_tokens: int = 1500) -> str:
        response = await self.client.messages.create(
            model="claude-sonnet-4-5",
            max_tokens=max_tokens,
            system=AMPLIFY_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text

    async def handle(self, command: str) -> str:
        """Process a promotion/growth command from the owner."""
        try:
            result = await self._ask(command)
        except Exception as e:
            log.error(f"[AMPLIFY] Error generating response: {e}")
            result = f"⚠️ AMPLIFY encountered an error: {e}"
        await self.memory.daily_log(f"[AMPLIFY] Command: {command[:60]}")
        return f"🔊 AMPLIFY\n\n{result}"

    async def heartbeat_check(self):
        """Called every 30 min — checks growth windows."""
        now = datetime.now(ET)
        if 18 <= now.hour <= 22:
            await self.memory.daily_log("[AMPLIFY] Evening push window (ET) — engagement boost active")
        return None

    async def earnings_strategy(self, pasted_report: str = "") -> str:
        """Analyze a distributor/earnings dump and return a prioritized,
        audio-only growth plan grounded in the owner's real numbers."""
        extra = f"\nHere is the owner's latest earnings export to analyze:\n{pasted_report}\n" if pasted_report.strip() else \
                "\nNo new export pasted — use the baseline in your system prompt's CONTENT STRATEGY context.\n"
        prompt = f"""{extra}
Produce a focused 30-day action plan that:
① Names the top 3 platforms to pour effort into (justified by the numbers).
② Gives 5 concrete AUDIO-ONLY actions the owner can do this week (no filming).
③ Lists exactly which playlists/curators to pitch on the priority platforms.
④ States what to IGNORE for now (so the owner doesn't waste time).
⑤ Sets one measurable 30-day target per priority platform.
Be brutally practical."""
        try:
            return f"💰 EARNINGS STRATEGY\n\n{await self._ask(prompt, 2200)}"
        except Exception as e:
            log.error(f"[AMPLIFY] earnings_strategy error: {e}")
            return f"⚠️ AMPLIFY Error: {e}"

    async def audio_only_campaign(self, song_title: str) -> str:
        """A full promo campaign for one track that requires NO filming."""
        prompt = f"""
Build a complete AUDIO-ONLY promotion campaign for the track: "{song_title}".
No videos of the owner. Only waveform videos, lyric cards, hooks, cover-art posts.

Include:
① Asset checklist AKILI can auto-generate (waveform video square + vertical, 3 lyric cards, 1 hook clip).
② 7-day rollout calendar across IG ({_IG_LIST}), TikTok, Snap, Threads, X — with exact post times for the target markets.
③ Priority-platform push steps (per your system prompt's ground truth).
④ 3 ready-to-paste captions (one music, one personal, one cross-promo to {BRAND_WEBSITE}).
⑤ The single metric to watch each day.
"""
        try:
            return f"🎵 AUDIO-ONLY CAMPAIGN: {song_title}\n\n{await self._ask(prompt, 3000)}"
        except Exception as e:
            log.error(f"[AMPLIFY] audio_only_campaign error: {e}")
            return f"⚠️ AMPLIFY Error: {e}"

    async def music_release_campaign(self, song_title: str, release_date: str) -> str:
        """Full release campaign plan (audio-only, market-first)."""
        prompt = f"""
Create a complete AUDIO-ONLY release campaign for:
Song: {song_title}
Release Date: {release_date}

1. Pre-release (2 weeks before): teasers per platform, editorial/playlist
   submission targets, press outreach list focused on the target markets' music blogs.
2. Release day: hour-by-hour posting schedule (target-market time zones),
   captions for each account, fan email blast.
3. Post-release (2 weeks): sustain plays, UGC prompts, hook-clip strategy.
4. Metrics: first-48h play target, playlist-add goal, engagement benchmarks.
Captions for the configured promotion handles: {_PROMO} {_IG_LIST}. No filming.
"""
        try:
            return f"🎵 RELEASE CAMPAIGN: {song_title}\n\n{await self._ask(prompt, 3000)}"
        except Exception as e:
            log.error(f"[AMPLIFY] Error generating release campaign: {e}")
            return f"⚠️ AMPLIFY Error: {e}"

    async def growth_experiment(self, platform: str, variable: str) -> str:
        prompt = f"""
Design a 7-day growth experiment for {platform}. Variable to test: {variable}.
Include: hypothesis, Test A vs Test B, what to measure, how to measure,
decision criteria (what result = implement winner), reporting schedule (every 3 days).
Keep it audio-only friendly.
"""
        try:
            return f"🧪 GROWTH EXPERIMENT\n\n{await self._ask(prompt, 1000)}"
        except Exception as e:
            log.error(f"[AMPLIFY] Error designing growth experiment: {e}")
            return f"⚠️ AMPLIFY Error: {e}"

    async def playlist_pitch_pack(self, song: str, genre: str) -> str:
        prompt = f"""
Create a playlist pitching package for:
Song: {song} | Genre: {genre} | Artist: {_ARTIST} / {_LABEL}

Include:
1. Short pitch message (3 sentences max).
2. Song description for curators.
3. Target categories — PRIORITIZE playlists and curators in the markets where
   the owner's real listeners are (per your ground truth), then SubmitHub/Groover,
   then independent playlists on other platforms.
4. 10 specific playlists/curators to target.
5. Pitch timing strategy relative to release.
"""
        try:
            return f"🎧 PLAYLIST PITCH PACK\n\n{await self._ask(prompt, 1500)}"
        except Exception as e:
            log.error(f"[AMPLIFY] Error generating playlist pitch pack: {e}")
            return f"⚠️ AMPLIFY Error: {e}"

    async def generate_data_snapshot(self, topic: str) -> str:
        prompt = f"""
Extract 3 highly impactful statistics related to: {topic}
Format for a 3-slide LinkedIn carousel (Data Snapshot Cards).
Per slide: 1) punchy headline, 2) the core stat, 3) a 1-sentence takeaway.
Professional, authoritative, concise.
"""
        try:
            return f"📊 DATA SNAPSHOT (LinkedIn)\n\n{await self._ask(prompt, 1000)}"
        except Exception as e:
            log.error(f"[AMPLIFY] Error generating snapshot: {e}")
            return f"⚠️ AMPLIFY Error: {e}"
