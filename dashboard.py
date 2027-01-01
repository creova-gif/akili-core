# ============================================================
# AKILI DASHBOARD — data layer
# Serves the static Command Center (web/) plus a JSON status
# endpoint the UI polls. All personal strings come from config.
# ============================================================

import os
import json
import re
import logging
from datetime import datetime
import aiofiles
from aiohttp import web

from config.accounts import (
    INSTAGRAM_ACCOUNTS, TWITTER_ACCOUNT, TIKTOK_ACCOUNT, SNAPCHAT_ACCOUNT,
    LINKEDIN_ACCOUNTS, FACEBOOK_ACCOUNTS, EMAIL_ACCOUNTS, GITHUB_CONFIG,
    MUSIC_CONFIG, OWNER_NAME, OWNER_LOCATION, ORG_NAME, BRAND_WEBSITE,
)

log = logging.getLogger("AKILI.Dashboard")

WEB_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")

# ── Data helpers ─────────────────────────────────────────────

async def _streak_data() -> dict:
    try:
        async with aiofiles.open("akili-life/logs/snapchat_streak.json") as f:
            content = await f.read()
            return json.loads(content)
    except Exception:
        return {"streak": 0, "last_posted": "—", "total_days": 0}


async def _recent_activity(n: int = 20) -> list[dict]:
    entries = []
    try:
        async with aiofiles.open("logs/akili.log") as f:
            async for line in f:
                line = line.strip()
                if not line:
                    continue
                m = re.match(r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}),\d+ \| (\w+) \| ([^\|]+) \| (.+)$", line)
                if m:
                    ts, level, source, msg = m.groups()
                    source = source.strip()
                    msg    = msg.strip()
                    if any(x in msg for x in ["terminated by other getUpdates", "HTTP Request", "getUpdates", "file_cache"]):
                        continue
                    if "httpx" in source.lower():
                        continue
                    if "HEARTBEAT" in msg and "OK" in msg:
                        continue
                    entries.append({
                        "ts":     ts[11:16],
                        "date":   ts[:10],
                        "level":  level,
                        "source": source,
                        "msg":    msg[:100] + ("…" if len(msg) > 100 else ""),
                    })
    except Exception:
        pass
    return entries[-n:]


def _integration_status() -> dict:
    env = os.environ
    gh  = GITHUB_CONFIG
    return {
        "twitter":   {"label": "Twitter",      "mark": "X",
                      "handle": TWITTER_ACCOUNT.get("handle") or "X account",
                      "ok": bool(env.get("TWITTER_API_KEY"))},
        "github":    {"label": "GitHub",        "mark": "GH",
                      "handle": f"{gh.get('org','—')} · {len(gh.get('repos',[]))} repos",
                      "ok": bool(env.get("GITHUB_TOKEN"))},
        "instagram": {"label": "Instagram",     "mark": "IG",
                      "handle": f"{len(INSTAGRAM_ACCOUNTS)} accounts",
                      "ok": os.path.exists("config/instagram_token.json")},
        "linkedin":  {"label": "LinkedIn",      "mark": "LI",
                      "handle": " + ".join(a.get("label","") for a in LINKEDIN_ACCOUNTS.values()) or "LinkedIn",
                      "ok": bool(env.get("LINKEDIN_ACCESS_TOKEN"))},
        "snapchat":  {"label": "Snapchat",      "mark": "SC",
                      "handle": SNAPCHAT_ACCOUNT.get("handle") or "Snapchat",
                      "ok": bool(env.get("SNAPCHAT_ACCESS_TOKEN"))},
        "tiktok":    {"label": "TikTok",        "mark": "TT",
                      "handle": TIKTOK_ACCOUNT.get("handle") or "TikTok",
                      "ok": bool(env.get("TIKTOK_ACCESS_TOKEN"))},
        "facebook":  {"label": "Facebook",      "mark": "FB",
                      "handle": " + ".join(a.get("label","") for a in FACEBOOK_ACCOUNTS.values()) or "Facebook",
                      "ok": bool(env.get("FACEBOOK_ACCESS_TOKEN"))},
        "gmail":     {"label": "Gmail",         "mark": "GM",
                      "handle": " + ".join(a.get("label","") for a in EMAIL_ACCOUNTS.values()) or "Gmail",
                      "ok": os.path.exists("config/gmail_business_token.json")},
        "openai":    {"label": "OpenAI",        "mark": "AI",
                      "handle": "Image generation",
                      "ok": bool(env.get("OPENAI_API_KEY"))},
    }


def _account_count() -> int:
    return (len(INSTAGRAM_ACCOUNTS) + (1 if TWITTER_ACCOUNT.get("handle") else 0)
            + len(LINKEDIN_ACCOUNTS) + (1 if TIKTOK_ACCOUNT.get("handle") else 0)
            + (1 if SNAPCHAT_ACCOUNT.get("handle") else 0) + len(FACEBOOK_ACCOUNTS)
            + len(EMAIL_ACCOUNTS))


def _agents() -> list[dict]:
    """Agent profiles for the dashboard — built from config so every
    name, handle, and task string follows the operator's accounts.json."""
    repos        = GITHUB_CONFIG.get("repos", [])
    gh_org       = GITHUB_CONFIG.get("org", "your org")
    repo_count   = len(repos)
    primary      = repos[0] if repos else "your product"
    site         = BRAND_WEBSITE.replace("https://", "").replace("http://", "").rstrip("/")
    ig_handles   = " · ".join(a["handle"] if a["handle"].startswith("@") else f"@{a['handle']}" for a in INSTAGRAM_ACCOUNTS.values() if a.get("handle")) or "no IG accounts configured"
    li_labels    = " + ".join(a.get("label", "") for a in LINKEDIN_ACCOUNTS.values()) or "LinkedIn"
    fb_labels    = " + ".join(a.get("label", "") for a in FACEBOOK_ACCOUNTS.values()) or "Facebook"
    emails       = [a.get("address") for a in EMAIL_ACCOUNTS.values()]
    mail_personal = emails[0] if len(emails) > 0 and emails[0] else "personal inbox"
    mail_business = emails[1] if len(emails) > 1 and emails[1] else "business inbox"
    label        = MUSIC_CONFIG.get("label") or ORG_NAME
    studio       = MUSIC_CONFIG.get("studio") or "the studio"
    distro       = MUSIC_CONFIG.get("distributor") or "distributor"

    return [
        {
            "name": "SHIELD", "status": "active",
            "desc": "Security · GitHub · System health · Uptime monitoring",
            "model": "claude-sonnet-4-5 · Fast monitoring loops",
            "command": f"run GitHub org scan for all {repo_count} {gh_org} repos and report",
            "command_label": "org scan",
            "tasks": [
                f"Monitor {repo_count} {gh_org} repos every 30 min",
                f"Check {site} + bot uptime",
                "System health: CPU & memory via psutil",
                "Secret scanner: detect hardcoded API keys",
                "Instant alert to the owner on any breach or downtime",
                "Never deletes anything without double confirmation",
            ],
        },
        {
            "name": "PULSE", "status": "active",
            "desc": "Social media · Carousel builder · A/B experiments · Hashtag intel",
            "model": "claude-sonnet-4-5 · High-volume content generation",
            "command": "generate this week content calendar for all accounts",
            "command_label": "week calendar",
            "tasks": [
                f"{ig_handles} (IG)",
                f"{TWITTER_ACCOUNT.get('handle') or 'X account'} (X) · {li_labels} (LinkedIn)",
                f"{SNAPCHAT_ACCOUNT.get('handle') or 'Snapchat'} (Snapchat) · {fb_labels} (Facebook)",
                f"{TIKTOK_ACCOUNT.get('handle') or 'TikTok'} (TikTok) · Carousel builder · A/B experiments",
                "Hashtag intelligence per configured set",
                "Image generation for posts (OpenAI)",
            ],
        },
        {
            "name": "REACH", "status": "active",
            "desc": "Email · DMs · Repurposing · Auto-responder",
            "model": "claude-sonnet-4-5 · Fast comms and classification",
            "command": "check all Gmail inboxes and flag urgent emails",
            "command_label": "inbox sweep",
            "tasks": [
                f"Monitor {mail_personal} (personal)",
                f"Monitor {mail_business} (business)",
                f"Auto-reply DMs in {OWNER_NAME}'s voice",
                "Flag urgent emails (investors, press, clients) instantly",
                "Repurpose 1 piece of content into 6 platform formats",
                f"Draft email campaigns for music + {ORG_NAME}",
            ],
        },
        {
            "name": "INTEL", "status": "active",
            "desc": "Research · Leads · VC tracking · Daily briefs",
            "model": "claude-sonnet-4-5 · Deep research and synthesis",
            "command": f"vc tracker {primary}",
            "command_label": "VC tracker",
            "tasks": [
                "Daily morning brief → market news + today's priorities",
                f"VC tracker: {primary} investors",
                f"Lead generation for {ORG_NAME}",
                f"Outreach pitch generator: personalized from {OWNER_NAME}",
                f"Competitor monitoring across {ORG_NAME} product markets",
                "Deep research on any topic via web search",
            ],
        },
        {
            "name": "AMPLIFY", "status": "active",
            "desc": f"Music promo · {distro} · Playlist pitching · Snap Creator",
            "model": "claude-sonnet-4-5 · Creative promotion and growth",
            "command": f"create a music release campaign plan for {label} latest release",
            "command_label": "release plan",
            "tasks": [
                f"{distro} + Spotify for Artists stream tracking",
                f"Playlist pitching for {label} & {studio} releases",
                "Snapchat Creator program score + daily story script",
                "Cross-pollinate: music fans ↔ tech audience ↔ personal brand",
                "Posting time experiments + engagement growth optimization",
                f"{label} release campaign planning",
            ],
        },
    ]


def _quick_commands() -> list[dict]:
    repos   = GITHUB_CONFIG.get("repos", [])
    gh_org  = GITHUB_CONFIG.get("org", "your org")
    primary = repos[0] if repos else "your product"
    label   = MUSIC_CONFIG.get("label") or ORG_NAME
    return [
        {"label": "Week calendar",   "cmd": "generate this week content calendar for all accounts"},
        {"label": "GitHub scan",     "cmd": f"run GitHub org scan for all {len(repos)} {gh_org} repos"},
        {"label": "Check inboxes",   "cmd": "check all Gmail inboxes and flag urgent emails"},
        {"label": "VC tracker",      "cmd": f"vc tracker {primary}"},
        {"label": "Snap script",     "cmd": "create Snapchat story script for today"},
        {"label": "Health check",    "cmd": "health check all platforms"},
        {"label": "Music campaign",  "cmd": f"generate a music release campaign for {label}"},
        {"label": "Lead gen",        "cmd": f"find leads for {ORG_NAME}"},
        {"label": "Hashtag sets",    "cmd": "hashtags tech"},
    ]


_start_time = datetime.utcnow()

def _uptime() -> str:
    delta = datetime.utcnow() - _start_time
    h, rem = divmod(int(delta.total_seconds()), 3600)
    return f"{h}h {rem // 60}m"


# ── Routes ───────────────────────────────────────────────────

async def handle_dashboard(request: web.Request) -> web.Response:
    return web.FileResponse(os.path.join(WEB_ROOT, "index.html"))


async def handle_api_status(request: web.Request) -> web.Response:
    streak       = await _streak_data()
    integrations = _integration_status()
    activity     = await _recent_activity(20)
    connected    = sum(1 for v in integrations.values() if v["ok"])
    agents       = _agents()
    repos        = list(GITHUB_CONFIG.get("repos", []))
    return web.json_response({
        "timestamp":              datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
        "uptime":                 _uptime(),
        "owner_first":            OWNER_NAME.split()[0],
        "location":               OWNER_LOCATION or "—",
        "website_host":           BRAND_WEBSITE.replace("https://", "").replace("http://", "").rstrip("/"),
        "org":                    ORG_NAME,
        "gh_org":                 GITHUB_CONFIG.get("org", "—"),
        "repos":                  repos,
        "repo_count":             len(repos),
        "account_count":          _account_count(),
        "agents":                 agents,
        "agent_count":            len(agents),
        "integrations":           integrations,
        "integrations_connected": connected,
        "integrations_total":     len(integrations),
        "snapchat_streak":        streak,
        "activity":               activity,
        "quick_commands":         _quick_commands(),
        "secret_required":        bool(os.environ.get("AKILI_API_SECRET", "").strip()),
    })
