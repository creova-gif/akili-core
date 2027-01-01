# ============================================================
# GMAIL OAUTH SERVER — Akili
# Browser-based OAuth flow for Gmail accounts
#
# Flow:
#   1. Owner visits /gmail/auth?account=personal in browser
#   2. Redirected to Google login (any Gmail account — no dev link)
#   3. Google redirects back to /gmail/callback
#   4. Token saved to config/ and confirmation sent to Telegram
# ============================================================

import os
import json
import logging
import aiofiles
import aiohttp
from aiohttp import web
from integrations.webstyle import page

log = logging.getLogger("REACH.GmailOAuth")

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.modify",
]

CREDENTIALS = {
    "personal": "config/gmail_personal_credentials.json",
    "business": "config/gmail_business_credentials.json",
}
TOKENS = {
    "personal": "config/gmail_personal_token.json",
    "business": "config/gmail_business_token.json",
}

_pending: dict = {}


def _redirect_uri() -> str:
    domain = os.environ.get("AKILI_DEV_DOMAIN", "localhost:8080")
    return f"https://{domain}/gmail/callback"


async def _load_creds(account: str) -> dict | None:
    path = CREDENTIALS.get(account)
    if not path or not os.path.exists(path):
        return None
    async with aiofiles.open(path) as f:
        content = await f.read()
        raw = json.loads(content)
    return raw.get("installed") or raw.get("web") or raw


async def handle_gmail_auth(request: web.Request) -> web.Response:
    """Step 1 — Build Google OAuth URL and redirect the owner."""
    account = request.rel_url.query.get("account", "personal")
    creds = await _load_creds(account)

    if not creds:
        return page(
            "Gmail Auth",
            f"""
  <h1 class="pg-title pg-title--fail">Credentials missing</h1>
  <p class="pg-sub">account: {account}</p>
  <span class="pg-label">Expected file</span>
  <code class="pg-code">{CREDENTIALS.get(account)}</code>
  <p class="pg-text" style="margin-top:16px">Download OAuth client credentials from
     Google Cloud Console and save the file at that path.</p>""",
            status=404, center=True,
        )

    import urllib.parse, secrets
    state = secrets.token_urlsafe(16)
    _pending[state] = account

    redirect_uri = _redirect_uri()

    params = {
        "client_id":     creds["client_id"],
        "redirect_uri":  redirect_uri,
        "response_type": "code",
        "scope":         " ".join(SCOPES),
        "access_type":   "offline",
        "prompt":        "consent",
        "state":         state,
    }

    auth_url = creds["auth_uri"] + "?" + urllib.parse.urlencode(params)

    log.info(f"[Gmail OAuth] Redirecting to Google auth — account: {account}")

    # Direct 302 redirect — opens Google login immediately in any real browser
    raise web.HTTPFound(location=auth_url)


async def handle_gmail_callback(request: web.Request) -> web.Response:
    """Step 2 — Exchange code for tokens and save to disk."""
    params  = request.rel_url.query
    error   = params.get("error")
    code    = params.get("code")
    state   = params.get("state")
    account = _pending.pop(state, "personal")

    if error:
        log.error(f"[Gmail OAuth] Error: {error}")
        return _error_page(error, account)

    if not code:
        return _error_page("No authorization code returned by Google.", account)

    creds = await _load_creds(account)
    if not creds:
        return _error_page(f"Credentials file missing for '{account}'.", account)

    redirect_uri = _redirect_uri()
    log.info(f"[Gmail OAuth] Exchanging code for tokens — account: {account}")

    token_data = {
        "code":          code,
        "client_id":     creds["client_id"],
        "client_secret": creds["client_secret"],
        "redirect_uri":  redirect_uri,
        "grant_type":    "authorization_code",
    }

    async with aiohttp.ClientSession() as session:
        async with session.post(creds["token_uri"], data=token_data) as r:
            result = await r.json()

    if "error" in result:
        err = result.get("error_description", result["error"])
        log.error(f"[Gmail OAuth] Token exchange failed: {err}")
        return _error_page(err, account)

    access_token  = result.get("access_token", "")
    refresh_token = result.get("refresh_token", "")
    expires_in    = result.get("expires_in", 3600)
    scope         = result.get("scope", "")

    # Fetch email address via Gmail profile endpoint (works with gmail scopes, no userinfo scope needed)
    email = ""
    async with aiohttp.ClientSession() as session:
        async with session.get(
            "https://gmail.googleapis.com/gmail/v1/users/me/profile",
            headers={"Authorization": f"Bearer {access_token}"},
        ) as r:
            profile = await r.json()
            email = profile.get("emailAddress", "unknown")

    # Save token file in google-auth format
    token_obj = {
        "token":         access_token,
        "refresh_token": refresh_token,
        "token_uri":     creds["token_uri"],
        "client_id":     creds["client_id"],
        "client_secret": creds["client_secret"],
        "scopes":        SCOPES,
        "expiry":        None,
    }
    token_path = TOKENS[account]
    os.makedirs(os.path.dirname(token_path), exist_ok=True)
    async with aiofiles.open(token_path, "w") as f:
        await f.write(json.dumps(token_obj, indent=2))

    log.info(f"[Gmail OAuth] ✅ Token saved → {token_path} | Email: {email}")

    # Send confirmation to the owner via Telegram
    tg_token = os.environ.get("TELEGRAM_TOKEN", "")
    chat_id  = os.environ.get("AKILI_OWNER_CHAT_ID", "")
    if tg_token and chat_id:
        msg = (
            f"📧 GMAIL CONNECTED — {account.upper()}\n\n"
            f"✅ Account: {email}\n"
            f"Token saved to: {token_path}\n\n"
            f"Add to your environment:\n"
            f"GMAIL_{account.upper()}_ADDRESS = {email}\n\n"
            f"Then restart AKILI — Gmail is live."
        )
        async with aiohttp.ClientSession() as s:
            await s.post(
                f"https://api.telegram.org/bot{tg_token}/sendMessage",
                json={"chat_id": chat_id, "text": msg},
            )

    return _success_page(account, email, token_path)


def _success_page(account: str, email: str, token_path: str) -> web.Response:
    secret_key = f"GMAIL_{account.upper()}_ADDRESS"
    return page(
        "Gmail Connected",
        f"""
  <h1 class="pg-title pg-title--ok">Gmail {account} connected</h1>
  <p class="pg-sub">authorized as {email}</p>
  <span class="pg-label">Token saved to</span>
  <code class="pg-code">{token_path}</code>
  <div class="pg-note">One more step — add this to your environment, then restart AKILI.</div>
  <span class="pg-label">{secret_key}</span>
  <code class="pg-code">{email}</code>
  <div class="pg-steps">
    <div><b>1.</b> Open your .env file or secrets store</div>
    <div><b>2.</b> Set {secret_key} = {email}</div>
    <div><b>3.</b> Restart AKILI — Gmail read/send goes live</div>
  </div>
  <p class="pg-text" style="margin-top:20px">Other inbox:
     <a href="/gmail/auth?account={'personal' if account == 'business' else 'business'}">
     /gmail/auth?account={'personal' if account == 'business' else 'business'}</a></p>""",
        wide=True,
    )


def _error_page(message: str, account: str) -> web.Response:
    return page(
        "Gmail Auth Failed",
        f"""
  <h1 class="pg-title pg-title--fail">Gmail auth failed</h1>
  <span class="pg-label">Error</span>
  <code class="pg-code">{message}</code>
  <p class="pg-text" style="margin-top:16px">On <b>redirect_uri_mismatch</b>, add this
     to your Google Cloud OAuth client's authorized redirect URIs:</p>
  <code class="pg-code" style="margin-top:8px">{_redirect_uri()}</code>
  <a class="pg-btn pg-btn--ghost" href="/gmail/auth?account={account}">Try again</a>""",
        status=400,
    )
