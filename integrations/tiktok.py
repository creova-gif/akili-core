# ============================================================
# TIKTOK INTEGRATION — Akili PULSE Agent
# Account: config/accounts.json → tiktok.handle
# ============================================================

import logging
import aiohttp
import asyncio
from config.accounts import TIKTOK_ACCOUNT, MUSIC_CONFIG, INSTAGRAM_ACCOUNTS, OWNER_NAME, ORG_NAME

log = logging.getLogger("PULSE.TikTok")

BASE_URL = "https://open.tiktokapis.com/v2"

_OWNER_TAG   = "#" + OWNER_NAME.title().replace(" ", "")
_MUSIC_TAG   = "#" + ORG_NAME.title().replace(" ", "") + "Music"
_STUDIO_NAME = MUSIC_CONFIG.get("studio", "")
_STUDIO_TAG  = "#" + _STUDIO_NAME.title().replace(" ", "") if _STUDIO_NAME else ""
_STUDIO_HANDLE = next((f"@{a['handle']}" for a in INSTAGRAM_ACCOUNTS.values()
                       if a.get("handle") and a.get("role") == "studio"), "the studio")
_MARKETS     = MUSIC_CONFIG.get("markets", [])
_MARKET_TAGS = " ".join("#" + m.title().replace(" ", "") for m in _MARKETS)

TIKTOK_CONTENT_TYPES = {
    "music_snippet": {
        "description": "15-30 second unreleased music preview",
        "hashtags": f"{_MUSIC_TAG} #NewMusic {_OWNER_TAG} {_MARKET_TAGS} {_STUDIO_TAG} #MusicProducer".replace("  ", " "),
        "hook": "Drop everything 🎵",
    },
    "studio_session": {
        "description": "Studio process — beat making, recording, mixing",
        "hashtags": f"#StudioSession #BehindTheBeats #MusicProduction {_STUDIO_TAG} {_MUSIC_TAG}",
        "hook": f"Inside {_STUDIO_HANDLE} 🎙️",
    },
    "founder_music": {
        "description": "The crossover — founder who makes music",
        "hashtags": f"#FounderWhoMakesMusic {_MUSIC_TAG} {_OWNER_TAG} #MusicAndTech",
        "hook": "CEO by day. Producer by night. 🌍",
    },
    "trending_audio": {
        "description": f"{ORG_NAME} content on trending TikTok audio",
        "hashtags": f"{_MUSIC_TAG} #fyp #foryoupage {_OWNER_TAG}",
        "hook": f"{ORG_NAME} on the trending sounds 🔥",
    },
    "music_release": {
        "description": "New music announcement and push",
        "hashtags": f"#NewMusic {_MUSIC_TAG} {_OWNER_TAG} #OutNow #Stream #Spotify",
        "hook": "OUT NOW 🚨",
    },
}


class TikTokClient:

    def __init__(self):
        self.account = TIKTOK_ACCOUNT
        self.handle = f"@{TIKTOK_ACCOUNT.get('handle', '')}" if TIKTOK_ACCOUNT.get("handle") else "(unconfigured)"
        log.info(f"TikTok: {self.handle}")

    def _is_configured(self) -> bool:
        return bool(self.account.get("access_token"))

    @property
    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.account['access_token']}",
            "Content-Type": "application/json; charset=UTF-8",
        }

    async def post_video(
        self,
        video_url: str,
        content_type: str = "music_snippet",
        custom_caption: str = None,
        disable_duet: bool = False,
        disable_stitch: bool = False,
    ) -> dict:
        if not self._is_configured():
            return {"error": "TikTok not configured — add TIKTOK_* secrets"}

        content = TIKTOK_CONTENT_TYPES.get(content_type, TIKTOK_CONTENT_TYPES["music_snippet"])
        if custom_caption:
            caption = f"{custom_caption}\n\n{content['hashtags']}"
        else:
            caption = f"{content['hook']}\n\n{content['description']}\n\n{content['hashtags']}"

        payload = {
            "post_info": {
                "title": caption[:150],
                "privacy_level": "PUBLIC_TO_EVERYONE",
                "disable_duet": disable_duet,
                "disable_stitch": disable_stitch,
                "disable_comment": False,
            },
            "source_info": {
                "source": "PULL_FROM_URL",
                "video_url": video_url,
            },
        }

        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{BASE_URL}/post/publish/video/init/",
                json=payload,
                headers=self._headers,
            ) as r:
                data = await r.json()
                err = data.get("error", {})
                if err.get("code") != "ok":
                    log.error(f"[TikTok] Post error: {err.get('message')}")
                    return {"error": err.get("message"), "account": self.handle}
                publish_id = data.get("data", {}).get("publish_id")
                log.info(f"[TikTok] ✅ Video submitted — {publish_id}")
                return {"success": True, "publish_id": publish_id, "account": self.handle}

    async def check_status(self, publish_id: str) -> dict:
        if not self._is_configured():
            return {"error": "Not configured"}
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{BASE_URL}/post/publish/status/fetch/",
                json={"publish_id": publish_id},
                headers=self._headers,
            ) as r:
                data = await r.json()
                return {"publish_id": publish_id, "status": data.get("data", {}).get("status")}

    async def get_account_info(self) -> dict:
        if not self._is_configured():
            return {}
        async with aiohttp.ClientSession() as s:
            async with s.get(
                f"{BASE_URL}/user/info/",
                params={"fields": "display_name,follower_count,following_count,likes_count,video_count"},
                headers=self._headers,
            ) as r:
                data = await r.json()
                return data.get("data", {}).get("user", {})

    async def get_video_analytics(self, max_count: int = 10) -> list:
        if not self._is_configured():
            return []
        async with aiohttp.ClientSession() as s:
            async with s.post(
                f"{BASE_URL}/video/list/",
                json={"fields": ["id", "title", "view_count", "like_count", "share_count", "comment_count"], "max_count": max_count},
                headers=self._headers,
            ) as r:
                data = await r.json()
                return data.get("data", {}).get("videos", [])

    def build_music_release_plan(self, song_title: str, release_date: str) -> dict:
        return {
            "song": song_title,
            "account": self.handle,
            "release_date": release_date,
            "pre_release": [
                {"days_before": 14, "type": "teaser",    "concept": f"🔊 Something dropping soon... {song_title} preview"},
                {"days_before": 7,  "type": "snippet",   "concept": f"7 days. {self.handle} 🎵 #{song_title.replace(' ','')}"},
                {"days_before": 3,  "type": "countdown", "concept": f"3 days until {song_title} 🚨 {self.handle}"},
                {"days_before": 1,  "type": "hype",      "concept": f"Tomorrow. {song_title}. {self.handle} 🔥"},
            ],
            "release_day": {
                "type": "music_release",
                "caption": f"OUT NOW 🚨 {song_title} by {self.handle}\n\nStream everywhere 🌍\nLink in bio\n\n{_MUSIC_TAG} {_OWNER_TAG} #NewMusic #OutNow #Stream",
            },
            "post_release": [
                {"days_after": 3,  "concept": "React to listeners' comments"},
                {"days_after": 7,  "concept": f"Behind the scenes of making this track at {_STUDIO_HANDLE}"},
                {"days_after": 14, "concept": f"Streaming milestone update for {song_title}"},
            ],
        }

    async def format_status(self) -> str:
        if not self._is_configured():
            return f"🎵 TIKTOK — ⚪ Not configured (add TIKTOK_* secrets)"
        try:
            info = await self.get_account_info()
            followers = info.get("follower_count", "N/A")
            videos = info.get("video_count", "N/A")
            likes = info.get("likes_count", "N/A")
            return f"🎵 TIKTOK STATUS\n  ✅ {self.handle} — {followers} followers · {videos} videos · {likes} likes"
        except Exception as e:
            return f"🎵 TIKTOK — ❌ {str(e)[:60]}"
