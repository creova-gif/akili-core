# Akili Core

<p align="center">
  <img src="assets/brand/logo-light.png" alt="Akili Core" width="333" />
</p>

**A multi-agent automation platform — modular agents for monitoring, outreach, and operational tasks, coordinated through a central dispatcher.**

[![ci](https://github.com/creova-gif/akili-core/actions/workflows/ci.yml/badge.svg)](https://github.com/creova-gif/akili-core/actions/workflows/ci.yml)
[![Status](https://img.shields.io/badge/status-active_development-yellow)]()
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> **AKILI is config-driven: every personal account, handle, product, and knowledge base lives in git-ignored JSON config files you supply at install time.** The repo ships `config/*.example.json` templates — copy them, fill in your own accounts, and the whole system runs against your ecosystem, not anyone else's.

---

## What this is

Akili Core is a modular multi-agent system: a set of independent Python agents, each responsible for one category of task, coordinated through a shared dispatcher and API layer. It's built as a personal automation platform, not a SaaS product — think of it as infrastructure for running several small, focused automations without duplicating boilerplate for each one.

---

## Architecture

- **Agents** (`agents/`) — each agent is a self-contained module handling one responsibility (monitoring, outreach, system health, content, research). Agents are designed to be added or removed independently.
- **API layer** (`api/`) — request handling shared across agents
- **Config layer** (`config/`) — all personal data (accounts, handles, products, knowledge base, services) lives in `accounts.json`, `knowledge.json`, `services.json` — git-ignored, with `*.example.json` templates committed
- **Integrations** (`integrations/`) — one module per platform (Instagram, Twitter/X, LinkedIn, Snapchat, Facebook, TikTok, Gmail, GitHub, voice)
- **Dashboard** (`dashboard.py` + `web/`) — branded Command Center static app; `dashboard.py` is the data layer (`/api/status`). The command bar posts to `/api/command`, which is routed through the live agent core when running, and is gated by `AKILI_API_SECRET`
- **Dispatcher pattern** — agents are invoked through a common interface rather than each managing their own scheduling/auth independently

This structure is the actual reusable/interesting part of this repo — a clean pattern for running multiple small automated agents against a shared credential and scheduling layer, if you're building something similar.

---

## Tech Stack

| Layer | Technology |
|---|---|
| Language | Python |
| LLM | Anthropic Claude |
| Messaging | Telegram Bot API |
| Scheduling | `schedule` |
| System monitoring | `psutil` |

*(Specific third-party integrations beyond what's listed above are intentionally not detailed here.)*

---

## Security Notes (read before touching this repo)

This repo went through a security hardening pass:
- A previously-committed API key was found in git history (not current code) and has been **purged from all history and rotated**.
- Personal operational data (logs, activity tracking) has been **removed from git history entirely** and is now git-ignored going forward — this repo's history no longer contains that data at any point.
- If you fork or extend this: **never commit `.env`, credentials, or any file under a personal-data path.** Check `.gitignore` before adding new data-producing agents.

---

## Getting Started (Local Dev)

### Prerequisites
- Python 3.11.5+
- Your own API keys (Anthropic, Telegram Bot token, any other integration you enable) — **never commit these**

### Installation

```bash
git clone https://github.com/creova-gif/akili-core.git
cd akili-core
pip install -r requirements.txt   # or: pip install -e .

# 1. Environment — API keys and secrets
cp .env.example .env
# fill in TELEGRAM_TOKEN, ANTHROPIC_API_KEY, AKILI_OWNER_CHAT_ID, and any
# platform keys you want to enable (all optional beyond the core three)

# 2. Personal config — accounts, handles, products, knowledge, services
cp config/accounts.example.json  config/accounts.json
cp config/knowledge.example.json config/knowledge.json
cp config/services.example.json  config/services.json
# fill in your own accounts/handles — these files are git-ignored

# 3. Run
python main.py
```

---

## Contributing

Contributions welcome — see `CONTRIBUTING.md`. Please report security issues privately per `SECURITY.md`.

## License

MIT — see `LICENSE`.
