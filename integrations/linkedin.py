# ============================================================
# LINKEDIN INTEGRATION — Akili PULSE Agent
# Accounts: personal profile + company page (config/accounts.json)
# ============================================================

import logging
import aiohttp
import asyncio
from config.accounts import LINKEDIN_ACCOUNTS, OWNER_NAME, ORG_NAME, BRAND_WEBSITE

log = logging.getLogger("PULSE.LinkedIn")

BASE_URL = "https://api.linkedin.com/v2"

_OWNER_TAG = "#" + OWNER_NAME.title().replace(" ", "")
_ORG_TAG   = "#" + ORG_NAME.title().replace(" ", "")
_SITE      = BRAND_WEBSITE.replace("https://", "").replace("http://", "").rstrip("/")

ACCOUNT_VOICE = {
    "personal": {
        "sign_off": f"\n\n— {OWNER_NAME} | Founder, {ORG_NAME}\n🌍 {_SITE}" if _SITE else f"\n\n— {OWNER_NAME} | Founder, {ORG_NAME}",
        "hashtags": f"{_OWNER_TAG} {_ORG_TAG} #Founder #Entrepreneurship #BuildingInPublic",
    },
    "company": {
        "sign_off": f"\n\n📌 Learn more: {_SITE}" if _SITE else "",
        "hashtags": f"{_ORG_TAG} #EmergingMarkets #Innovation #Startups",
    },
}

_PERSONAL_KEY = next((k for k, a in LINKEDIN_ACCOUNTS.items() if a.get("type") == "personal"), "personal")
_COMPANY_KEY  = next((k for k, a in LINKEDIN_ACCOUNTS.items() if a.get("type") == "company"), "company")


class LinkedInClient:

    def __init__(self):
        self.accounts = LINKEDIN_ACCOUNTS
        first = LINKEDIN_ACCOUNTS.get(_PERSONAL_KEY) or next(iter(LINKEDIN_ACCOUNTS.values()), {})
        self.token = first.get("token", "")
        log.info("LinkedIn: personal profile + company page")

    def _is_configured(self) -> bool:
        return bool(self.token)

    @property
    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.token}",
            "Content-Type": "application/json",
            "X-Restli-Protocol-Version": "2.0.0",
        }

    def _build_post_payload(self, author_urn: str, text: str) -> dict:
        return {
            "author": author_urn,
            "lifecycleState": "PUBLISHED",
            "specificContent": {
                "com.linkedin.ugc.ShareContent": {
                    "shareCommentary": {"text": text},
                    "shareMediaCategory": "NONE",
                }
            },
            "visibility": {
                "com.linkedin.ugc.MemberNetworkVisibility": "PUBLIC"
            },
        }

    async def post_to_both(self, personal_text: str, company_text: str) -> list:
        results = []
        r1 = await self.post_text(_PERSONAL_KEY, personal_text)
        results.append(r1)
        await asyncio.sleep(5)
        r2 = await self.post_text(_COMPANY_KEY, company_text)
        results.append(r2)
        return results

    async def get_member_urn(self) -> str:
        """Fetch member URN via /v2/userinfo (requires openid scope)."""
        async with aiohttp.ClientSession() as s:
            async with s.get(f"{BASE_URL}/userinfo", headers=self._headers) as r:
                if r.status == 200:
                    data = await r.json()
                    return f"urn:li:person:{data['sub']}"
                return ""

    async def get_profile(self) -> dict:
        if not self._is_configured():
            return {"error": "Not configured"}
        async with aiohttp.ClientSession() as s:
            async with s.get(f"{BASE_URL}/userinfo", headers=self._headers) as r:
                if r.status == 200:
                    data = await r.json()
                    return {
                        "name": data.get("name", ""),
                        "given_name": data.get("given_name", ""),
                        "family_name": data.get("family_name", ""),
                        "email": data.get("email", ""),
                        "sub": data.get("sub", ""),
                    }
                return {"error": f"HTTP {r.status}"}

    async def post_text(self, account_key: str, text: str) -> dict:
        if not self._is_configured():
            return {"error": "LinkedIn not configured — add LINKEDIN_* secrets"}
        acc = self.accounts.get(account_key)
        if not acc:
            return {"error": f"Unknown LinkedIn account: {account_key}"}

        # For personal account, resolve URN dynamically from userinfo
        author_urn = acc["urn"]
        if account_key == _PERSONAL_KEY and not author_urn:
            author_urn = await self.get_member_urn()
        if not author_urn:
            return {"error": f"Missing URN for {acc['label']} — cannot post"}

        voice = ACCOUNT_VOICE.get(account_key, ACCOUNT_VOICE.get("personal" if acc.get("type") == "personal" else "company", {}))
        full_text = f"{text}{voice.get('sign_off', '')}\n\n{voice.get('hashtags', '')}"
        payload = self._build_post_payload(author_urn, full_text)

        async with aiohttp.ClientSession() as s:
            async with s.post(f"{BASE_URL}/ugcPosts", json=payload, headers=self._headers) as r:
                if r.status in (200, 201):
                    data = await r.json()
                    log.info(f"[LinkedIn] ✅ Posted as {acc['label']}")
                    return {"success": True, "post_id": data.get("id"), "account": acc["label"]}
                err = await r.text()
                log.error(f"[LinkedIn] Post error ({r.status}): {err}")
                return {"error": err, "status": r.status}

    def build_thought_leadership_post(self, topic: str, insight: str, lesson: str) -> str:
        return (
            f"🌍 {topic}\n\n"
            f"{insight}\n\n"
            f"{lesson}\n\n"
            f"This is what building {ORG_NAME} taught me.\n\n"
            f"Follow along for the journey."
        )

    async def format_status(self) -> str:
        if not self._is_configured():
            return "💼 LINKEDIN — ⚪ Not configured (add LINKEDIN_* secrets)"
        profile = await self.get_profile()
        if "error" not in profile:
            name = profile.get("name", OWNER_NAME)
            company_urn = self.accounts.get(_COMPANY_KEY, {}).get("urn", "")
            company_ok = "✅ company page" if company_urn else "⚠️ company page missing URN"
            return f"💼 LINKEDIN STATUS\n  ✅ {name} (personal) + {company_ok} — connected"
        return f"💼 LINKEDIN — ❌ {profile.get('error', 'Not connected')}"
