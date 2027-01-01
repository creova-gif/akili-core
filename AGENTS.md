# Akili Core — agent notes

Python multi-agent automation system. aiohttp web layer + python-telegram-bot + Anthropic SDK.

## Layout

- `agents/` — SHIELD, PULSE, REACH, INTEL, AMPLIFY, JUSTTECH (one file each)
- `api/` — `/api/command` etc. (aiohttp handlers)
- `config/` — loaders + git-ignored JSON (`*.example.json` are committed templates)
- `integrations/` — one module per platform + `webstyle.py` (shared page shell) + `tiktok_oauth.py` (`create_web_app(core)` builds all routes)
- `dashboard.py` — data layer only; UI lives in `web/` (static app)
- `main.py` — entry point: `AkiliCore`, `route_command`, Telegram handlers, `_run_web_server`
- `tests/` — pytest suite, no secrets needed

## Commands

```bash
uv sync                                # or: pip install -r requirements.txt
python -m compileall -q agents api config integrations memory scheduler skills
python -m pytest -q                    # 28 tests, no credentials required
python main.py                         # needs TELEGRAM_TOKEN, ANTHROPIC_API_KEY, AKILI_OWNER_CHAT_ID
```

## Conventions

- All personal data resolves from `config/*.json` via `*_env` keys — never hardcode handles, org names, emails
- Secrets gate: `AKILI_API_SECRET` protects `POST /api/command` (hmac.compare_digest)
- UI: shared shell via `integrations/webstyle.py` `page()`/`doc_page()`; brand tokens in `web/css/brand.css`; SVG icons only, no emoji in UI chrome
- Python >= 3.11.5 (uv.lock pins — do not lower)
