# ============================================================
# SERVICE CATALOG — loader
# Loads the services agents should represent from
# config/services.json (git-ignored) or config/services.example.json
# (committed template). Agents weave these into content, replies,
# and lead research — context for selling, never a hard pitch.
# ============================================================

import os
import json

_CONFIG_DIR   = os.path.dirname(os.path.abspath(__file__))
_SERVICES_JSON    = os.path.join(_CONFIG_DIR, "services.json")
_SERVICES_EXAMPLE = os.path.join(_CONFIG_DIR, "services.example.json")


def _load() -> dict:
    for path in (_SERVICES_JSON, _SERVICES_EXAMPLE):
        if os.path.exists(path):
            try:
                with open(path) as f:
                    return json.load(f)
            except Exception:
                continue
    return {}


_data = _load()

SERVICE_CATALOG          = dict(_data.get("catalog", {}))
_SERVICE_CATEGORIES      = dict(_data.get("categories", {}))
SERVICE_INJECTION_PROMPTS = dict(_data.get("injection_prompts", {}))


def get_service_context_for_agent(agent: str) -> str:
    """Returns the service context for a specific agent's system prompt."""
    services = [s for s in SERVICE_CATALOG.values() if agent in s.get("agent", "")]
    if not services:
        return ""
    lines = ["SERVICES YOU REPRESENT (weave in naturally — never like an ad):"]
    for s in services:
        lines.append(f"• {s['name']}: {s['description']}")
        lines.append(f"  Proof: {s['proof']} | Link: {s['cta']}")
    return "\n".join(lines)


def get_all_services_summary() -> str:
    """Summary of all services — for INTEL and general Akili awareness."""
    lines = ["FULL SERVICE CATALOG:"]
    for category, keys in _SERVICE_CATEGORIES.items():
        lines.append(f"\n{category.upper()}:")
        for key in keys:
            if key in SERVICE_CATALOG:
                s = SERVICE_CATALOG[key]
                lines.append(f"  • {s['name']} — {s['price_hint']} — {s['cta']}")
    return "\n".join(lines)
