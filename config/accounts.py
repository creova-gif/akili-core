# ============================================================
# AKILI — ACCOUNTS CONFIG LOADER
# Loads account definitions from config/accounts.json (git-ignored)
# or falls back to config/accounts.example.json (committed template).
# Copy accounts.example.json → accounts.json and fill in your own.
#
# Any field ending in "_env" is resolved from the environment
# variable it names; the resolved value is stored under the same
# key without the suffix (e.g. "token_env": "IG_TOKEN_PRIMARY"
# exposes the env var's value as "token").
# ============================================================

import os
import json

_CONFIG_DIR   = os.path.dirname(os.path.abspath(__file__))
_ACCOUNTS_JSON    = os.path.join(_CONFIG_DIR, "accounts.json")
_ACCOUNTS_EXAMPLE = os.path.join(_CONFIG_DIR, "accounts.example.json")


def _load_raw() -> dict:
    for path in (_ACCOUNTS_JSON, _ACCOUNTS_EXAMPLE):
        if os.path.exists(path):
            try:
                with open(path) as f:
                    return json.load(f)
            except Exception:
                continue
    return {}


def _resolve(entry) -> dict:
    """Resolve *_env fields in a config entry to their env values."""
    if not isinstance(entry, dict):
        return {}
    out = {}
    for key, val in entry.items():
        if key.endswith("_env"):
            out[key[:-4]] = os.environ.get(str(val), "")
        elif isinstance(val, dict):
            out[key] = _resolve(val)
        else:
            out[key] = val
    return out


def _load_ig_token_file() -> dict:
    """Return {username: {ig_id, page_id, page_token}} from the OAuth token file
    written by /instagram/callback (config/instagram_token.json)."""
    path = os.path.join(_CONFIG_DIR, "instagram_token.json")
    if not os.path.exists(path):
        return {}
    try:
        with open(path) as f:
            data = json.load(f)
        return {
            acc.get("username", "").lstrip("@").lower(): {
                "ig_user_id": acc.get("ig_id", ""),
                "page_id":    acc.get("page_id", ""),
                "token":      acc.get("page_token", ""),
            }
            for acc in data.get("accounts", [])
        }
    except Exception:
        return {}


_raw = _load_raw()

# ── INSTAGRAM ─────────────────────────────────────────────────
# Credentials resolve from env vars; fall back to the OAuth token file.
INSTAGRAM_ACCOUNTS = _resolve(_raw.get("instagram", {}))
_token_file = _load_ig_token_file()
for _key, _acc in INSTAGRAM_ACCOUNTS.items():
    if _acc.get("ig_user_id") and _acc.get("token"):
        continue
    _handle = str(_acc.get("handle", "")).lstrip("@").lower()
    for _variant in (_handle, _handle.rstrip("_"), _key.lower()):
        if _variant and _variant in _token_file:
            _acc.update(_token_file[_variant])
            break

# ── OTHER PLATFORMS ───────────────────────────────────────────
LINKEDIN_ACCOUNTS = _resolve(_raw.get("linkedin", {}))
TWITTER_ACCOUNT   = _resolve(_raw.get("twitter", {}))
SNAPCHAT_ACCOUNT  = _resolve(_raw.get("snapchat", {}))
FACEBOOK_ACCOUNTS = _resolve(_raw.get("facebook", {}))
TIKTOK_ACCOUNT    = _resolve(_raw.get("tiktok", {}))
EMAIL_ACCOUNTS    = _resolve(_raw.get("email", {}))
GITHUB_CONFIG     = _resolve(_raw.get("github", {}))
MUSIC_CONFIG      = _resolve(_raw.get("music", {}))

# ── IDENTITY / BRAND / CROSS-PROMO ────────────────────────────
OWNER_NAME      = _raw.get("owner_name") or os.environ.get("AKILI_OWNER_NAME", "the owner")
ORG_NAME        = _raw.get("org_name")   or os.environ.get("AKILI_ORG_NAME", "your organization")
OWNER_LOCATION  = _raw.get("location")   or os.environ.get("AKILI_OWNER_LOCATION", "")
BRAND_WEBSITE   = _raw.get("website", "")
CROSS_PROMO_TAGS = list(_raw.get("cross_promo_tags", []))

# ── SCHEDULING & CONTENT ─────────────────────────────────────
POSTING_SCHEDULE = dict(_raw.get("posting_schedule", {}))
WEEKLY_THEMES    = dict(_raw.get("weekly_themes", {}))
CONTENT_MIX      = dict(_raw.get("content_mix", {}))


def describe_accounts() -> str:
    """Human-readable account list for agent system prompts."""
    lines = []
    for a in INSTAGRAM_ACCOUNTS.values():
        if a.get("handle"):
            suffix = f" — {a['purpose']}" if a.get("purpose") else ""
            lines.append(f"- Instagram: {a['handle']}{suffix}")
    if TWITTER_ACCOUNT.get("handle"):
        lines.append(f"- Twitter/X: {TWITTER_ACCOUNT['handle']}")
    if TIKTOK_ACCOUNT.get("handle"):
        lines.append(f"- TikTok: {TIKTOK_ACCOUNT['handle']}")
    if SNAPCHAT_ACCOUNT.get("handle"):
        lines.append(f"- Snapchat: {SNAPCHAT_ACCOUNT['handle']}")
    for a in LINKEDIN_ACCOUNTS.values():
        if a.get("label"):
            lines.append(f"- LinkedIn: {a['label']}")
    for a in FACEBOOK_ACCOUNTS.values():
        if a.get("label"):
            lines.append(f"- Facebook: {a['label']}")
    return "\n".join(lines) or "- (no accounts configured — see config/accounts.example.json)"
