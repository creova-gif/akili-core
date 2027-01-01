# ============================================================
# INSTAGRAM INTEGRATION — Akili PULSE Agent
# Accounts: configured in config/accounts.json → instagram
# Per-account tone/hashtags/cta can be overridden in config;
# defaults are derived from each account's "role".
# ============================================================

import logging
import aiohttp
import asyncio
from config.accounts import INSTAGRAM_ACCOUNTS, BRAND_WEBSITE, OWNER_NAME, ORG_NAME

log = logging.getLogger("PULSE.Instagram")

BASE_URL = "https://graph.facebook.com/v18.0"

_OWNER_TAG = "#" + OWNER_NAME.title().replace(" ", "")
_ORG_TAG   = "#" + ORG_NAME.title().replace(" ", "")
_SITE      = BRAND_WEBSITE.replace("https://", "").replace("http://", "").rstrip("/")

_ROLE_DEFAULTS = {
    "personal": {
        "tone": "Personal. Real. Founder journey.",
        "hashtags": f"{_OWNER_TAG} {_ORG_TAG} #FounderLife #BuildingInPublic #CreativeTech",
        "cta": f"🌍 Building {ORG_NAME} — {_SITE}",
    },
    "org": {
        "tone": "Professional. Visionary. Global tech.",
        "hashtags": f"{_ORG_TAG} #EmergingMarkets #TechInnovation #Startups",
        "cta": f"💡 Explore — {_SITE}",
    },
    "music": {
        "tone": "Music-first. Creative. Energetic.",
        "hashtags": f"{_ORG_TAG} {_OWNER_TAG} #NewMusic #StudioLife #IndependentArtist",
        "cta": "🎵 Stream now — link in bio",
    },
    "studio": {
        "tone": "Studio culture. Production process. Raw and authentic.",
        "hashtags": f"{_ORG_TAG} #StudioSession #MusicProduction #BehindTheBeats",
        "cta": "🎙️ Book a session — link in bio",
    },
    "_default": {
        "tone": "On-brand. Authentic.",
        "hashtags": f"{_ORG_TAG} {_OWNER_TAG}",
        "cta": f"🌍 {_SITE}",
    },
}


def _voice_for(key: str, acc: dict) -> dict:
    """Per-account voice: config overrides > role defaults > generic default."""
    base = dict(_ROLE_DEFAULTS.get(acc.get("role", "_default"), _ROLE_DEFAULTS["_default"]))
    for field in ("tone", "hashtags", "cta"):
        if acc.get(field):
            base[field] = acc[field]
    return base


class InstagramClient:

    def __init__(self):
        self.accounts = INSTAGRAM_ACCOUNTS
        log.info("Instagram: " + " · ".join(f"@{a['handle']}" for a in INSTAGRAM_ACCOUNTS.values() if a.get("handle")))

    def _is_configured(self, key: str) -> bool:
        acc = self.accounts.get(key, {})
        return bool(acc.get("ig_user_id") and acc.get("token"))

    def _get_account(self, key: str) -> dict:
        acc = self.accounts.get(key)
        if not acc:
            raise ValueError(f"Unknown Instagram account: '{key}'. Valid: {list(self.accounts.keys())}")
        if not acc["ig_user_id"] or not acc["token"]:
            raise ValueError(f"Missing credentials for {acc['handle']} — add to your environment")
        return acc

    async def post_photo(self, account_key: str, image_url: str, caption: str) -> dict:
        """Post a photo. image_url must be publicly accessible."""
        acc = self._get_account(account_key)
        uid, tok = acc["ig_user_id"], acc["token"]

        async with aiohttp.ClientSession() as s:
            async with s.post(f"{BASE_URL}/{uid}/media", data={
                "image_url": image_url, "caption": caption, "access_token": tok,
            }) as r:
                body = await r.json()
                if "error" in body:
                    log.error(f"[IG] Container error ({acc['handle']}): {body['error']}")
                    return {"error": body["error"], "account": acc["handle"]}
                creation_id = body["id"]

            async with s.post(f"{BASE_URL}/{uid}/media_publish", data={
                "creation_id": creation_id, "access_token": tok,
            }) as r:
                result = await r.json()
                if "id" in result:
                    log.info(f"[IG] ✅ Posted to {acc['handle']} — {result['id']}")
                    return {"success": True, "post_id": result["id"], "account": acc["handle"]}
                return {"error": result, "account": acc["handle"]}

    async def post_reel(self, account_key: str, video_url: str, caption: str) -> dict:
        """Post a Reel (video)."""
        acc = self._get_account(account_key)
        uid, tok = acc["ig_user_id"], acc["token"]

        async with aiohttp.ClientSession() as s:
            async with s.post(f"{BASE_URL}/{uid}/media", data={
                "media_type": "REELS", "video_url": video_url,
                "caption": caption, "access_token": tok,
            }) as r:
                body = await r.json()
                if "error" in body:
                    return {"error": body["error"], "account": acc["handle"]}
                creation_id = body["id"]

            for _ in range(12):
                await asyncio.sleep(15)
                async with s.get(
                    f"{BASE_URL}/{creation_id}?fields=status_code&access_token={tok}"
                ) as r:
                    st = await r.json()
                    if st.get("status_code") == "FINISHED":
                        break

            async with s.post(f"{BASE_URL}/{uid}/media_publish", data={
                "creation_id": creation_id, "access_token": tok,
            }) as r:
                result = await r.json()
                if "id" in result:
                    log.info(f"[IG] ✅ Reel posted to {acc['handle']}")
                    return {"success": True, "post_id": result["id"], "account": acc["handle"]}
                return {"error": result, "account": acc["handle"]}

    async def post_story(self, account_key: str, image_url: str) -> dict:
        """Post a Story."""
        acc = self._get_account(account_key)
        uid, tok = acc["ig_user_id"], acc["token"]

        async with aiohttp.ClientSession() as s:
            async with s.post(f"{BASE_URL}/{uid}/media", data={
                "image_url": image_url, "media_type": "STORIES", "access_token": tok,
            }) as r:
                body = await r.json()
                if "error" in body:
                    return {"error": body["error"], "account": acc["handle"]}
                creation_id = body["id"]

            async with s.post(f"{BASE_URL}/{uid}/media_publish", data={
                "creation_id": creation_id, "access_token": tok,
            }) as r:
                result = await r.json()
                if "id" in result:
                    log.info(f"[IG] ✅ Story posted to {acc['handle']}")
                    return {"success": True, "account": acc["handle"]}
                return {"error": result, "account": acc["handle"]}

    async def get_insights(self, account_key: str) -> dict:
        """Get follower count and media count."""
        acc = self._get_account(account_key)
        uid, tok = acc["ig_user_id"], acc["token"]
        url = f"{BASE_URL}/{uid}?fields=followers_count,media_count,biography&access_token={tok}"
        async with aiohttp.ClientSession() as s:
            async with s.get(url) as r:
                data = await r.json()
                data["handle"] = acc["handle"]
                return data

    async def get_all_insights(self) -> list:
        """Insights for all 4 accounts."""
        results = []
        for key in self.accounts:
            if not self._is_configured(key):
                results.append({"handle": self.accounts[key]["handle"], "error": "Not configured"})
                continue
            try:
                insight = await self.get_insights(key)
                results.append(insight)
            except Exception as e:
                results.append({"handle": self.accounts[key]["handle"], "error": str(e)})
        return results

    def build_caption(self, account_key: str, core_message: str, include_cta: bool = True) -> str:
        """Build a complete branded caption for a specific account."""
        acc = self.accounts.get(account_key, {})
        voice = _voice_for(account_key, acc)
        hashtags = voice.get("hashtags", f"{_ORG_TAG} {_OWNER_TAG}")
        cta = voice.get("cta", f"🌍 {_SITE}") if include_cta else ""
        return f"{core_message}\n\n{cta}\n\n{hashtags}"

    async def coordinated_drop(self, image_url: str, messages: dict) -> list:
        """Post same image to multiple accounts with different captions."""
        results = []
        for account_key, message in messages.items():
            caption = self.build_caption(account_key, message)
            result = await self.post_photo(account_key, image_url, caption)
            results.append(result)
            await asyncio.sleep(8)
        return results

    async def format_status(self) -> str:
        lines = ["📸 INSTAGRAM STATUS\n"]
        for key, acc in self.accounts.items():
            if not self._is_configured(key):
                lines.append(f"  ⚪ {acc['handle']} — not configured (add secrets)")
                continue
            try:
                insight = await self.get_insights(key)
                followers = insight.get("followers_count", "N/A")
                posts = insight.get("media_count", "N/A")
                err = insight.get("error", "")
                if err:
                    lines.append(f"  ❌ {acc['handle']} — {err}")
                else:
                    lines.append(f"  ✅ {acc['handle']} — {followers} followers · {posts} posts")
            except Exception as e:
                lines.append(f"  ❌ {acc['handle']} — {str(e)[:60]}")
        return "\n".join(lines)
