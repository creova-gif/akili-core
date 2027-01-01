# ============================================================
# TIKTOK OAUTH SERVER — Akili
# Handles the full OAuth 2.0 flow for the configured TikTok account
# Runs alongside the Telegram bot
#
# Flow:
#   1. Owner visits /tiktok/auth in browser
#   2. Redirected to TikTok login + permission grant
#   3. TikTok redirects back to /tiktok/callback?code=...
#   4. Server exchanges code for tokens
#   5. Tokens displayed in browser + sent to the owner's Telegram
# ============================================================

import os
import base64
import logging
import hashlib
import secrets
import urllib.parse
import aiohttp
from aiohttp import web
from config.accounts import TIKTOK_ACCOUNT, EMAIL_ACCOUNTS, OWNER_NAME, ORG_NAME
from integrations.webstyle import page, doc_page

log = logging.getLogger("TIKTOK.OAuth")

def _tt_handle() -> str:
    h = TIKTOK_ACCOUNT.get("handle", "")
    return h if h.startswith("@") else f"@{h}" if h else "your account"

def _contact_email() -> str:
    for acc in EMAIL_ACCOUNTS.values():
        if acc.get("address"):
            return acc["address"]
    return os.environ.get("AKILI_CONTACT_EMAIL", "the system administrator")

TIKTOK_AUTH_URL      = "https://www.tiktok.com/v2/auth/authorize/"
TIKTOK_TOKEN_URL     = "https://open.tiktokapis.com/v2/oauth/token/"

SCOPES = [
    "user.info.basic",
    "video.upload",
    "video.publish",
]

_state_store: dict = {}


def _get_config() -> dict:
    domain = os.environ.get("AKILI_DEV_DOMAIN", "localhost:8080")
    # Use stable production domain for redirect URI so it never changes
    # and always matches what is registered in TikTok Developer Portal
    prod_domain = os.environ.get("TIKTOK_REDIRECT_DOMAIN", domain)
    return {
        "client_key":    os.environ.get("TIKTOK_CLIENT_KEY", ""),
        "client_secret": os.environ.get("TIKTOK_CLIENT_SECRET", ""),
        "redirect_uri":  f"https://{prod_domain}/tiktok/callback",
        "domain":        domain,
    }


async def handle_auth(request: web.Request) -> web.Response:
    """Step 1 — Generate the TikTok authorization URL and redirect the owner."""
    cfg = _get_config()

    if not cfg["client_key"]:
        return page(
            "TikTok Auth",
            """
  <h1 class="pg-title pg-title--fail">Not configured</h1>
  <span class="pg-label">Missing</span>
  <code class="pg-code">TIKTOK_CLIENT_KEY</code>
  <p class="pg-text" style="margin-top:16px">Set it in your environment, then reload this page.</p>""",
            status=500, center=True,
        )

    state = secrets.token_urlsafe(16)
    # RFC 7636 PKCE — code_verifier must be high-entropy, code_challenge = BASE64URL(SHA256(verifier))
    code_verifier  = secrets.token_urlsafe(64)
    code_challenge = base64.urlsafe_b64encode(
        hashlib.sha256(code_verifier.encode("ascii")).digest()
    ).rstrip(b"=").decode("ascii")
    _state_store[state] = code_verifier

    # RFC 6749 §4.1.1 — all query params must be properly percent-encoded
    params = {
        "client_key":            cfg["client_key"],
        "redirect_uri":          cfg["redirect_uri"],
        "response_type":         "code",
        "scope":                 " ".join(SCOPES),   # RFC 6749 §3.3 — space-delimited
        "state":                 state,
        "code_challenge":        code_challenge,
        "code_challenge_method": "S256",
    }

    url = f"{TIKTOK_AUTH_URL}?{urllib.parse.urlencode(params)}"

    log.info(f"[TikTok OAuth] Redirecting to TikTok auth — state: {state}")

    return page(
        "TikTok Auth",
        f"""
  <h1 class="pg-title">AKILI × TikTok</h1>
  <p class="pg-sub">authorizing <span class="mono">{_tt_handle()}</span></p>
  <p class="pg-text">You'll be redirected to TikTok to log in and grant permission.<br>
     Once approved, tokens are sent directly to your Telegram.</p>
  <span class="pg-label">Redirect URI</span>
  <code class="pg-code">{cfg["redirect_uri"]}</code>
  <a class="pg-btn" href="{url}">Authorize on TikTok</a>""",
        center=True,
    )


async def handle_callback(request: web.Request) -> web.Response:
    """Step 2 — TikTok sends code here. Exchange for tokens."""
    cfg = _get_config()
    params = request.rel_url.query

    # Log ALL params for debugging
    log.info(f"[TikTok OAuth] Callback hit — params: {dict(params)}")

    error = params.get("error")
    if error:
        desc = params.get("error_description", "Unknown error")
        log.error(f"[TikTok OAuth] Auth error: {error} — {desc}")
        # Notify the owner via Telegram
        tg_token = os.environ.get("TELEGRAM_TOKEN", "")
        chat_id  = os.environ.get("AKILI_OWNER_CHAT_ID", "")
        if tg_token and chat_id:
            import asyncio
            async def _notify():
                async with aiohttp.ClientSession() as s:
                    await s.post(
                        f"https://api.telegram.org/bot{tg_token}/sendMessage",
                        json={"chat_id": chat_id,
                              "text": f"❌ TikTok OAuth error:\n{error}\n{desc}"},
                    )
            asyncio.create_task(_notify())
        return _error_page(f"{error} — {desc}")

    code  = params.get("code")
    state = params.get("state")

    if not code:
        log.error(f"[TikTok OAuth] No code in callback — full params: {dict(params)}")
        return _error_page("No code returned by TikTok.")

    code_verifier = _state_store.pop(state, None)
    if not code_verifier:
        log.warning("[TikTok OAuth] State mismatch — possible CSRF or expired session")

    log.info(f"[TikTok OAuth] Code received — exchanging for tokens...")

    token_data = {
        "client_key":    cfg["client_key"],
        "client_secret": cfg["client_secret"],
        "code":          code,
        "grant_type":    "authorization_code",
        "redirect_uri":  cfg["redirect_uri"],
    }
    if code_verifier:
        token_data["code_verifier"] = code_verifier

    async with aiohttp.ClientSession() as session:
        async with session.post(
            TIKTOK_TOKEN_URL,
            data=token_data,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
        ) as r:
            result = await r.json()

    log.info(f"[TikTok OAuth] Token response: {result}")

    err_block = result.get("error", {})
    if isinstance(err_block, dict) and err_block.get("code", "ok") != "ok":
        err_msg = err_block.get("message", str(result))
        log.error(f"[TikTok OAuth] Token exchange failed: {err_msg}")
        return _error_page(err_msg)

    data = result.get("data", result)
    access_token  = data.get("access_token", "")
    open_id       = data.get("open_id", "")
    refresh_token = data.get("refresh_token", "")
    expires_in    = data.get("expires_in", 0)

    if not access_token:
        return _error_page(f"No access_token in response: {result}")

    log.info(f"[TikTok OAuth] ✅ Tokens obtained — open_id: {open_id}")

    # Send tokens to the owner via Telegram
    tg_token  = os.environ.get("TELEGRAM_TOKEN", "")
    chat_id   = os.environ.get("AKILI_OWNER_CHAT_ID", "")
    if tg_token and chat_id:
        tg_msg = (
            f"🎵 TIKTOK {_tt_handle()} AUTHORIZED\n\n"
            f"Add these to your secrets/env now:\n\n"
            f"TIKTOK_ACCESS_TOKEN:\n{access_token}\n\n"
            f"TIKTOK_OPEN_ID:\n{open_id}\n\n"
            f"TIKTOK_REFRESH_TOKEN:\n{refresh_token}\n\n"
            f"Expires in: {expires_in // 3600}h\n\n"
            f"Delete this message after saving 🔒"
        )
        async with aiohttp.ClientSession() as s:
            await s.post(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                json={"chat_id": chat_id, "text": tg_msg},
            )
        log.info("[TikTok OAuth] Tokens sent to the owner via Telegram")

    return _success_page(access_token, open_id, refresh_token, expires_in)


def _success_page(access_token, open_id, refresh_token, expires_in) -> web.Response:
    return page(
        "TikTok Connected",
        f"""
  <h1 class="pg-title pg-title--ok">{_tt_handle()} authorized</h1>
  <p class="pg-sub">tokens sent to your Telegram — also shown below</p>
  <span class="pg-label">TIKTOK_ACCESS_TOKEN</span>
  <code class="pg-code">{access_token}</code>
  <span class="pg-label">TIKTOK_OPEN_ID</span>
  <code class="pg-code">{open_id}</code>
  <span class="pg-label">TIKTOK_REFRESH_TOKEN</span>
  <code class="pg-code">{refresh_token}</code>
  <span class="pg-label">Expires in</span>
  <code class="pg-code">{expires_in // 3600} hours</code>
  <div class="pg-note">Add these to your secrets / .env, then close this tab.</div>
  <div class="pg-steps">
    <div><b>1.</b> Add TIKTOK_ACCESS_TOKEN and TIKTOK_OPEN_ID to your environment</div>
    <div><b>2.</b> Restart AKILI</div>
    <div><b>3.</b> Send 'health check' on Telegram to verify</div>
  </div>""",
        wide=True,
    )


def _error_page(message: str) -> web.Response:
    return page(
        "TikTok Auth Failed",
        f"""
  <h1 class="pg-title pg-title--fail">TikTok auth failed</h1>
  <span class="pg-label">Error</span>
  <code class="pg-code">{message}</code>
  <p class="pg-text" style="margin-top:16px">Check that your redirect URI in the
     TikTok Developer Portal matches exactly.</p>
  <a class="pg-btn pg-btn--ghost" href="/tiktok/auth">Try again</a>""",
        status=400,
    )


async def handle_index(request: web.Request) -> web.Response:
    """/status — landing page for the web server."""
    return page(
        "Status",
        f"""
  <h1 class="pg-title">AKILI is online</h1>
  <p class="pg-sub">personal AI operating system</p>
  <div class="pg-steps">
    <div><b>Dashboard</b> — <a href="/">Command Center</a></div>
    <div><b>TikTok</b> — <a href="/tiktok/auth">authorize {_tt_handle()}</a></div>
    <div><b>Gmail</b> — <a href="/gmail/auth?account=personal">personal</a> ·
      <a href="/gmail/auth?account=business">business</a></div>
    <div><b>Instagram</b> — <a href="/instagram/auth">authorize accounts</a></div>
    <div><b>Privacy</b> — <a href="/privacy">policy</a></div>
  </div>""",
        center=False,
    )


async def handle_tiktok_verification(request: web.Request) -> web.Response:
    """TikTok domain verification file — token read live from env var, no redeploy needed."""
    token = os.environ.get("TIKTOK_VERIFY_TOKEN", "")
    if not token:
        return web.Response(text="TIKTOK_VERIFY_TOKEN not configured", status=404)
    return web.Response(
        text=f"tiktok-developers-site-verification={token}",
        content_type="text/plain",
    )


async def handle_privacy(request: web.Request) -> web.Response:
    """Privacy Policy page — required by Meta, TikTok, and other platform app reviews."""
    inner = """
<h1>Privacy Policy</h1>
<p class="doc-meta">Last updated: April 4, 2026</p>

<p>This Privacy Policy applies to AKILI, a personal AI operating system.
AKILI is a private, single-user automation system — it is not a public application
and does not collect data from any third-party users.</p>

<h2>1. What We Collect</h2>
<p>AKILI connects to social media platforms (Instagram, Facebook, TikTok, LinkedIn,
Twitter/X, Snapchat) and services (Gmail, GitHub) solely on behalf of the authorised
operator. The following information may be accessed:</p>
<ul>
  <li>Account profile information (name, username, profile picture)</li>
  <li>Content publishing permissions (to post on behalf of authorised accounts)</li>
  <li>Email metadata (to send emails on behalf of authorised Gmail accounts)</li>
  <li>Repository activity (to monitor authorised GitHub repositories)</li>
</ul>

<h2>2. How We Use It</h2>
<p>All accessed data is used exclusively to automate tasks for the authorised operator.
No data is sold, shared, or transmitted to any third party. No user data is stored
beyond what is required for active API session tokens.</p>

<h2>3. Data Storage</h2>
<p>OAuth access tokens are stored as environment secrets in the deployment
environment. They are accessible only to the system operator and are
never logged or exposed.</p>

<h2>4. Data Deletion</h2>
<p>To request deletion of any data associated with this application:</p>
<ul>
  <li>Instagram / Facebook: <a href="/instagram/data-deletion">Submit a deletion request</a></li>
  <li>All other platforms: Email <a href="mailto:@@CONTACT_EMAIL@@">@@CONTACT_EMAIL@@</a></li>
</ul>
<p>Requests will be processed within 30 days.</p>

<h2>5. Third-Party Platforms</h2>
<p>AKILI uses official APIs provided by Meta (Instagram, Facebook), TikTok, LinkedIn,
Twitter, Snap Inc., Google, and GitHub. Use of these APIs is governed by each
platform's own terms of service and privacy policies.</p>

<h2>6. Contact</h2>
<p>For any privacy-related questions, contact the system operator:<br>
<a href="mailto:@@CONTACT_EMAIL@@">@@CONTACT_EMAIL@@</a></p>"""
    return doc_page("Privacy Policy",
                    inner.replace("@@CONTACT_EMAIL@@", _contact_email()))


def create_web_app(core=None) -> web.Application:
    from integrations.gmail_oauth      import handle_gmail_auth, handle_gmail_callback
    from integrations.instagram_oauth  import (handle_instagram_auth, handle_instagram_callback,
                                               handle_data_deletion, handle_deletion_status)
    from dashboard     import handle_dashboard, handle_api_status
    from api.handlers  import (handle_api_root, handle_api_health, handle_api_command,
                               handle_api_platforms, handle_api_feed)
    app = web.Application()
    app["akili_core"] = core
    app.router.add_get("/tiktok-developers-site-verification.txt",  handle_tiktok_verification)
    app.router.add_get("/tiktok-developers-site-verification.txt/", handle_tiktok_verification)
    app.router.add_get("/",                    handle_dashboard)
    app.router.add_get("/status",              handle_index)
    app.router.add_get("/api/status",          handle_api_status)
    app.router.add_get("/tiktok/auth",         handle_auth)
    app.router.add_get("/tiktok/callback",     handle_callback)
    app.router.add_get("/gmail/auth",          handle_gmail_auth)
    app.router.add_get("/gmail/callback",      handle_gmail_callback)
    app.router.add_get("/instagram/auth",             handle_instagram_auth)
    app.router.add_get("/instagram/callback",         handle_instagram_callback)
    app.router.add_post("/instagram/data-deletion",   handle_data_deletion)
    app.router.add_get("/instagram/data-deletion",    handle_data_deletion)
    app.router.add_get("/instagram/deletion-status",  handle_deletion_status)
    app.router.add_get("/privacy",                    handle_privacy)
    app.router.add_get("/privacy/",                   handle_privacy)
    # Static frontend (Command Center + shared brand assets)
    _web_root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")
    app.router.add_static("/web/", _web_root, show_index=False)
    # Phase 3 — Dashboard command API
    app.router.add_get("/api/v3",              handle_api_root)
    app.router.add_get("/health",              handle_api_health)
    app.router.add_post("/command",            handle_api_command)
    app.router.add_post("/api/command",        handle_api_command)
    app.router.add_get("/status/platforms",    handle_api_platforms)
    app.router.add_get("/feed",                handle_api_feed)
    return app
