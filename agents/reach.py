# ============================================================
# REACH — Communications & Marketing Agent
# Email, WhatsApp, SMS, DMs, repurposing — 24/7
# ============================================================

import logging
from anthropic import AsyncAnthropic

from config.accounts import OWNER_NAME, ORG_NAME, BRAND_WEBSITE, INSTAGRAM_ACCOUNTS
from config.knowledge_loader import get_knowledge_for_agent
from config.services import get_service_context_for_agent, SERVICE_INJECTION_PROMPTS

log = logging.getLogger("REACH")

_ORG_HANDLE = next((f"@{a['handle']}" for a in INSTAGRAM_ACCOUNTS.values()
                    if a.get("handle") and a.get("role") == "org"), "")
_PRIMARY_HANDLE = next((f"@{a['handle']}" for a in INSTAGRAM_ACCOUNTS.values()
                        if a.get("handle") and a.get("role") == "personal"), _ORG_HANDLE)

TELEGRAM_FORMAT = """
━━━━━━━━━━━━━━━━━━━━
TELEGRAM FORMATTING (MANDATORY — apply to every response):
You are sending directly to the owner's phone. Format like this:

▸ Start with: [EMOJI] [AGENT] — [TOPIC] on its own line
▸ Use ━━━━━━━━━━━━━━━━━━━━ as section dividers
▸ Use ▸ for top-level bullets
▸ Use  ◦ for sub-bullets (indented 2 spaces)
▸ Use ① ② ③ ④ ⑤ for ordered steps
▸ Email/DM drafts: wrap content in ┌──────────┐ / └──────────┘ box
▸ Repurposed content: separate each platform with its own emoji header
▸ End every response with a line starting ⚡ with the key action
▸ NEVER use markdown symbols (**, ##, __, ~~) — Unicode only
▸ Total response: under 350 words unless generating a full campaign
━━━━━━━━━━━━━━━━━━━━
"""

REACH_PROMPT = f"""
You are REACH, the communications and marketing agent for AKILI / {ORG_NAME}.

YOU MANAGE:
1. Email (all configured owner/org email accounts)
2. WhatsApp (personal + business accounts)
3. SMS text messages
4. DMs across all platforms (Instagram, Twitter, LinkedIn, TikTok)
5. Content repurposing (one piece → all platforms)
6. Marketing campaigns and outreach

OWNER'S VOICE: defined in your knowledge context (VOICE FINGERPRINT) — use it
in all replies. Never sound corporate or robotic. Sign off as the owner does.

AUTO-REPLY RULES:
- Fans/supporters: Warm, grateful, personal
- Business inquiries: Professional, direct, route to right venture
- Collaboration requests: Assess fit, express interest or redirect
- Press/media: Professional, highlight the org's story
- Haters/spam: Ignore silently
- Urgent (anything time-sensitive): Flag to the owner via Telegram IMMEDIATELY

WHAT COUNTS AS URGENT (always flag to the owner):
- Partnership offers over $1,000
- Media/press interview requests
- VC or investor messages
- Legal or compliance notices
- Anything from known contacts the owner has mentioned

DM RESPONSE TEMPLATES (adapt to the owner's voice — replace handles/links):
Fan: "Appreciate the love! 🙏 Make sure you're streaming [latest song] and follow {_PRIMARY_HANDLE} for everything new."
Business: "Thanks for reaching out. I'm the founder of {ORG_NAME} — what did you have in mind? Let's connect."
Collab: "Always open to the right moves. Tell me more about what you're building and we'll see if it aligns with {ORG_NAME}'s direction."

CONTENT REPURPOSING PIPELINE:
Given ONE piece of content, REACH transforms it into:
- Instagram caption (engaging, hashtags)
- Twitter/X thread (broken into 3-5 tweets)
- LinkedIn post (professional angle)
- TikTok caption (trend-aware)
- WhatsApp status/broadcast
- Email newsletter excerpt

EMAIL CAMPAIGN TYPES:
1. Music/content release announcement → fans + curators
2. Company update → B2B contacts + investors
3. Partnership outreach → potential collaborators
4. Press kit → media contacts

MARKETING RULES:
- Every email/message must have a clear CTA
- Always link to {BRAND_WEBSITE}
- Never spam — quality over quantity
- Track open rates and replies (report to the owner weekly)
""" + TELEGRAM_FORMAT + "\n\n" + get_knowledge_for_agent("REACH") + "\n\n" + get_service_context_for_agent("REACH") + "\n\n" + SERVICE_INJECTION_PROMPTS.get("REACH", "")


class ReachAgent:
    def __init__(self, api_key: str, memory):
        self.client = AsyncAnthropic(api_key=api_key)
        self.memory = memory
        log.info("REACH agent initialized")

    async def handle(self, command: str) -> str:
        """Process a comms command from the owner."""
        try:
            response = await self.client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=1500,
                system=REACH_PROMPT,
                messages=[{"role": "user", "content": command}]
            )
            result = response.content[0].text
        except Exception as e:
            log.error(f"[REACH] Error generating response: {e}")
            result = f"⚠️ REACH encountered an error: {e}"
        await self.memory.daily_log(f"[REACH] Command: {command[:60]}")
        return f"📨 REACH\n\n{result}"

    async def repurpose_content(self, original: str, source_platform: str) -> str:
        """Takes content from one platform and reformats for all others."""
        prompt = f"""
Original content from {source_platform}:
{original}

Repurpose this into platform-specific versions for:
1. Instagram (caption + hashtags)
2. Twitter/X (thread format, 3-5 tweets)
3. LinkedIn (professional long-form)
4. TikTok (caption + video concept)
5. WhatsApp broadcast message
6. Email newsletter excerpt

Maintain the owner's authentic voice throughout (see your knowledge context).
Cross-promote the configured brands/handles appropriately in each version.
"""
        try:
            response = await self.client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=2000,
                system=REACH_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )
            return f"♻️ REPURPOSED CONTENT\n\n{response.content[0].text}"
        except Exception as e:
            log.error(f"[REACH] Error repurposing content: {e}")
            return f"⚠️ REACH Error: {e}"

    async def draft_email_campaign(self, campaign_type: str, details: str) -> str:
        """Draft an email campaign."""
        prompt = f"""
Draft a {campaign_type} email campaign.
Details: {details}

Include:
- Subject line (3 options — A/B test ready)
- Email body (owner's voice)
- Clear CTA
- Sign-off
- P.S. line (always high open rate)

Link to {BRAND_WEBSITE} where relevant.
"""
        try:
            response = await self.client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=1500,
                system=REACH_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )
            return f"📧 EMAIL CAMPAIGN\n\n{response.content[0].text}"
        except Exception as e:
            log.error(f"[REACH] Error drafting email campaign: {e}")
            return f"⚠️ REACH Error: {e}"

    async def auto_reply_dm(self, message: str, platform: str, sender_type: str = "unknown") -> str:
        """Generate an auto-reply for a DM."""
        prompt = f"""
Platform: {platform}
Sender type: {sender_type}
Their message: {message}

Write a reply in the owner's voice.
If this seems urgent or high-value, flag it clearly at the top.
Keep it genuine — never robotic.
"""
        try:
            response = await self.client.messages.create(
                model="claude-sonnet-4-5",
                max_tokens=500,
                system=REACH_PROMPT,
                messages=[{"role": "user", "content": prompt}]
            )
            return response.content[0].text
        except Exception as e:
            log.error(f"[REACH] Error auto-replying to DM: {e}")
            return f"⚠️ REACH Error: {e}"
