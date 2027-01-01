# AKILI — Personal Multi-Agent AI Operating System

AKILI is a multi-agent AI automation system: a Telegram bot front-end backed by Claude-powered agents that run monitoring, content, outreach, research, and music-promotion workflows. All personal data — accounts, handles, products, knowledge — lives in git-ignored JSON config you supply at install.

## Agents

- **SHIELD** (`agents/shield.py`) — system health, GitHub monitoring, security
- **PULSE** (`agents/pulse.py`) — social media content + scheduling across configured accounts
- **REACH** (`agents/reach.py`) — outreach, email, auto-replies
- **INTEL** (`agents/intel.py`) — research, daily briefs, lead generation
- **AMPLIFY** (`agents/amplify.py`) — music release + audience growth strategy
- **JustTech** (`agents/justtech.py`) — tech content channel scripts

## Integrations (`integrations/`)

One module per platform: Instagram, Twitter/X, LinkedIn, Snapchat, Facebook, TikTok, Gmail, GitHub monitor, voice (ElevenLabs), audio visualizer. Each reads its accounts from `config/accounts.json`; platform OAuth helpers (`*_oauth.py`) serve `/tiktok/auth`, `/instagram/auth`, `/gmail/auth` flows on the web app.

## Config

| File | Purpose |
|---|---|
| `config/accounts.json` | accounts, handles, owner identity, GitHub org/repos, music config, posting schedule |
| `config/knowledge.json` | knowledge base injected into agent prompts |
| `config/services.json` | services catalog (offerings, pricing, contact) |

All three are git-ignored; `*.example.json` templates are committed. Copy → fill in → run.

## Scheduler (`scheduler/`)

- `pulse_scheduler.py` — timed content posts per `posting_schedule` in accounts.json
- `reach_autoresponder.py` — inbox triage + auto-replies
- `intel_live.py` — live intel feed
- `justtech_optimizer.py` — channel posting cadence
- `intel_lead_engine.py` (in `integrations/`) — lead generation

## Web app

`integrations/tiktok_oauth.py:create_web_app()` mounts the dashboard (`/`), OAuth flows, `/privacy` (platform-review-ready privacy policy rendered from config), and the command API (`/command`, `/status/platforms`, `/feed`).

## Memory (`memory/manager.py`)

PARA-method personal knowledge directories (entities/areas/projects) generated from the ecosystem defined in accounts.json.
