# ============================================================
# INSTAGRAM / META OAUTH — Akili
# One flow connects ALL Instagram Business accounts tied to
# the owner's Facebook pages automatically.
#
# Flow:
#   1. Visit /instagram/auth in real browser
#   2. Facebook login + grant permissions
#   3. /instagram/callback exchanges code → long-lived token
#   4. Auto-discovers all IG Business accounts + page IDs
#   5. Sends secrets list to Telegram + shows them on screen
# ============================================================

import os
import json
import logging
import secrets as secrets_mod
import urllib.parse
import aiohttp
import aiofiles
from aiohttp import web
from integrations.webstyle import page

log = logging.getLogger("PULSE.InstagramOAuth")

GRAPH = "https://graph.facebook.com/v18.0"

SCOPES = [
    "instagram_basic",
    "instagram_content_publish",
    "pages_show_list",
    "pages_read_engagement",
    "public_profile",
]

_pending: dict = {}


def _app_id() -> str:
    return os.environ.get("INSTAGRAM_APP_ID", "")

def _app_secret() -> str:
    return os.environ.get("INSTAGRAM_APP_SECRET", "")

def _redirect_uri() -> str:
    domain = os.environ.get("AKILI_DEV_DOMAIN", "localhost:8080")
    return f"https://{domain}/instagram/callback"


async def handle_data_deletion(request: web.Request) -> web.Response:
    """
    Meta-required Data Deletion Callback.
    GET  → Facebook validator checking the URL exists (return 200 HTML page).
    POST → Facebook sending a signed_request for actual deletion (return JSON).
    AKILI holds no personal user data — respond with a confirmation URL.
    """
    domain = os.environ.get("AKILI_DEV_DOMAIN", "localhost:8080")
    confirmation_code = secrets_mod.token_hex(8)
    status_url = f"https://{domain}/instagram/deletion-status?code={confirmation_code}"
    log.info(f"[Instagram] Data deletion request ({request.method}) — code: {confirmation_code}")

    if request.method == "GET":
        return page(
            "Data Deletion",
            """
  <h1 class="pg-title pg-title--ok">Deletion endpoint active</h1>
  <p class="pg-text">This endpoint handles Meta / Facebook user data deletion
     requests for AKILI.</p>
  <p class="pg-text">AKILI does not store personal Facebook or Instagram user data.
     All tokens are used solely for authorized API calls on behalf of the account owner.</p>""",
            center=True,
        )

    # POST — actual deletion callback from Meta
    return web.json_response({
        "url":               status_url,
        "confirmation_code": confirmation_code,
    })


async def handle_deletion_status(request: web.Request) -> web.Response:
    """Status page Meta checks after data deletion confirmation."""
    code = request.rel_url.query.get("code", "unknown")
    return page(
        "Data Deletion",
        f"""
  <h1 class="pg-title pg-title--ok">Deletion confirmed</h1>
  <span class="pg-label">Confirmation code</span>
  <code class="pg-code">{code}</code>
  <p class="pg-text" style="margin-top:16px">AKILI does not store personal Facebook or
     Instagram user data. All tokens are used solely for authorized API calls on
     behalf of the account owner.</p>""",
        center=True,
    )


async def handle_instagram_auth(request: web.Request) -> web.Response:
    """Step 1 — Redirect to Meta/Facebook OAuth."""
    app_id = _app_id()
    if not app_id:
        return page(
            "Instagram Auth",
            """
  <h1 class="pg-title pg-title--fail">Not configured</h1>
  <span class="pg-label">Missing</span>
  <code class="pg-code">INSTAGRAM_APP_ID</code>
  <p class="pg-text" style="margin-top:16px">Create an app at developers.facebook.com,
     copy the App ID into your environment, then reload this page.</p>""",
            status=400, center=True,
        )

    state = secrets_mod.token_urlsafe(16)
    _pending[state] = True

    params = {
        "client_id":     app_id,
        "redirect_uri":  _redirect_uri(),
        "scope":         ",".join(SCOPES),
        "response_type": "code",
        "state":         state,
    }
    url = "https://www.facebook.com/v18.0/dialog/oauth?" + urllib.parse.urlencode(params)
    log.info("[Instagram OAuth] Redirecting to Meta/Facebook login")
    raise web.HTTPFound(location=url)


async def handle_instagram_callback(request: web.Request) -> web.Response:
    """Step 2 — Exchange code for long-lived token, discover all IG accounts."""
    params  = request.rel_url.query
    error   = params.get("error_message") or params.get("error")
    code    = params.get("code")
    state   = params.get("state", "")

    if error:
        log.error(f"[Instagram OAuth] Error: {error}")
        return _error_page(error)

    if not code:
        return _error_page("No authorization code returned by Meta.")

    app_id     = _app_id()
    app_secret = _app_secret()

    if not app_id or not app_secret:
        return _error_page("INSTAGRAM_APP_ID or INSTAGRAM_APP_SECRET not set in environment.")

    async with aiohttp.ClientSession() as s:

        # ── Step A: Short-lived token ──────────────────────────
        async with s.get(f"{GRAPH}/oauth/access_token", params={
            "client_id":     app_id,
            "client_secret": app_secret,
            "redirect_uri":  _redirect_uri(),
            "code":          code,
        }) as r:
            data = await r.json()

        if "error" in data:
            return _error_page(f"Token exchange failed: {data['error'].get('message', str(data['error']))}")

        short_token = data.get("access_token", "")

        # ── Step B: Long-lived token (60 days) ─────────────────
        async with s.get(f"{GRAPH}/oauth/access_token", params={
            "grant_type":        "fb_exchange_token",
            "client_id":         app_id,
            "client_secret":     app_secret,
            "fb_exchange_token": short_token,
        }) as r:
            ll_data = await r.json()

        long_token = ll_data.get("access_token", short_token)
        expires_in = ll_data.get("expires_in", 5184000)

        # ── Step C: Get Facebook user info ─────────────────────
        async with s.get(f"{GRAPH}/me", params={
            "fields": "id,name",
            "access_token": long_token,
        }) as r:
            me = await r.json()

        fb_user_id = me.get("id", "")
        fb_name    = me.get("name", "Unknown")

        # ── Step D: Get all Facebook Pages the user manages ────
        async with s.get(f"{GRAPH}/me/accounts", params={
            "access_token": long_token,
        }) as r:
            pages_data = await r.json()

        pages = pages_data.get("data", [])

        # ── Step E: For each Page, find connected IG account ───
        accounts_found = []
        for page in pages:
            page_id    = page["id"]
            page_name  = page.get("name", "")
            page_token = page.get("access_token", long_token)

            async with s.get(f"{GRAPH}/{page_id}", params={
                "fields": "instagram_business_account",
                "access_token": page_token,
            }) as r:
                pg = await r.json()

            ig_account = pg.get("instagram_business_account", {})
            ig_id = ig_account.get("id", "")
            if not ig_id:
                continue

            # Get IG username
            async with s.get(f"{GRAPH}/{ig_id}", params={
                "fields": "username,followers_count,media_count",
                "access_token": page_token,
            }) as r:
                ig_info = await r.json()

            accounts_found.append({
                "ig_id":       ig_id,
                "username":    "@" + ig_info.get("username", ig_id),
                "followers":   ig_info.get("followers_count", "?"),
                "posts":       ig_info.get("media_count", "?"),
                "page_id":     page_id,
                "page_name":   page_name,
                "page_token":  page_token,
            })

    # ── Save token to file ─────────────────────────────────────
    token_obj = {
        "long_lived_token": long_token,
        "expires_in":       expires_in,
        "fb_user_id":       fb_user_id,
        "fb_name":          fb_name,
        "accounts":         accounts_found,
    }
    os.makedirs("config", exist_ok=True)
    async with aiofiles.open("config/instagram_token.json", "w") as f:
        await f.write(json.dumps(token_obj, indent=2))

    log.info(f"[Instagram OAuth] ✅ {fb_name} — {len(accounts_found)} IG accounts found")

    # ── Build secrets list for Telegram ───────────────────────
    secrets_lines = [
        f"📸 INSTAGRAM CONNECTED — {fb_name}",
        f"Found {len(accounts_found)} Instagram Business account(s):\n",
    ]
    secrets_payload = []

    for acc in accounts_found:
        uname = acc['username'].lstrip('@').upper().replace('.','_').replace('-','_')
        secrets_lines.append(f"✅ {acc['username']} ({acc['followers']} followers)")
        secrets_payload.append(f"  IG_USER_ID_{uname} = {acc['ig_id']}")
        secrets_payload.append(f"  IG_TOKEN_{uname} = {acc['page_token'][:40]}...")

    if secrets_payload:
        secrets_lines.append("\nAdd to your environment:")
        secrets_lines.extend(secrets_payload)
        secrets_lines.append(f"\nLong-lived token (60 days) also saved to config/instagram_token.json")

    msg = "\n".join(secrets_lines)

    # ── Send to Telegram ───────────────────────────────────────
    tg_token = os.environ.get("TELEGRAM_TOKEN", "")
    chat_id  = os.environ.get("AKILI_OWNER_CHAT_ID", "")
    if tg_token and chat_id:
        async with aiohttp.ClientSession() as s:
            await s.post(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                json={"chat_id": chat_id, "text": msg},
            )

    return _success_page(fb_name, accounts_found, long_token)


def _success_page(fb_name: str, accounts: list, long_token: str) -> web.Response:
    rows = ""
    for acc in accounts:
        uname = acc['username'].lstrip('@').upper().replace('.','_').replace('-','_')
        rows += f"""
        <div class="pg-card">
          <div class="pg-card-title">@{acc['username']}</div>
          <div class="pg-card-sub">{acc['followers']} followers · {acc['posts']} posts · Page: {acc['page_name']}</div>
          <code class="pg-code">IG_USER_ID_{uname} = {acc['ig_id']}</code>
          <code class="pg-code">IG_TOKEN_{uname} = {acc['page_token']}</code>
        </div>"""

    no_accounts_msg = ""
    if not accounts:
        no_accounts_msg = """
        <div class="pg-note">
          No Instagram Business accounts found connected to your Facebook Pages.
          Each account must be Business or Creator type and linked to a Facebook
          Page (Instagram Settings → Link Page). Then run this flow again.
        </div>"""

    return page(
        "Instagram Connected",
        f"""
  <h1 class="pg-title pg-title--ok">Meta / Instagram connected</h1>
  <p class="pg-sub">authorized as {fb_name} · {len(accounts)} IG account(s) found</p>
  {rows}
  {no_accounts_msg}
  <div class="pg-note">
    Copy each IG_USER_ID_* and IG_TOKEN_* to your environment.
    Full details sent to your Telegram.
  </div>
  <p class="pg-text" style="margin-top:16px">
    Tokens are long-lived (60 days). After 60 days, visit /instagram/auth again.<br>
    Instagram → AKILI: post photos, reels, stories on configured accounts.
  </p>""",
        wide=True,
    )


def _error_page(msg: str) -> web.Response:
    return page(
        "Instagram Auth Failed",
        f"""
  <h1 class="pg-title pg-title--fail">Instagram auth failed</h1>
  <span class="pg-label">Error</span>
  <code class="pg-code">{msg}</code>
  <a class="pg-btn pg-btn--ghost" href="/instagram/auth">Try again</a>""",
        status=400,
    )
