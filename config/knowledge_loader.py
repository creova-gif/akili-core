# ============================================================
# KNOWLEDGE BASES — loader
# Loads structured owner/org knowledge from config/knowledge.json
# (git-ignored) or config/knowledge.example.json (committed template).
# Injected into agent system prompts so agents act with real context,
# not just instructions.
# ============================================================

import os
import json

_CONFIG_DIR    = os.path.dirname(os.path.abspath(__file__))
_KNOWLEDGE_JSON    = os.path.join(_CONFIG_DIR, "knowledge.json")
_KNOWLEDGE_EXAMPLE = os.path.join(_CONFIG_DIR, "knowledge.example.json")


def _load() -> dict:
    for path in (_KNOWLEDGE_JSON, _KNOWLEDGE_EXAMPLE):
        if os.path.exists(path):
            try:
                with open(path) as f:
                    data = json.load(f)
                return {k: v for k, v in data.items() if not k.startswith("_")}
            except Exception:
                continue
    return {}


KNOWLEDGE_BASES = _load()


def get_knowledge_for_agent(agent: str) -> str:
    """
    Returns the relevant knowledge bases for each agent.
    Called when building agent system prompts.
    """
    base = KNOWLEDGE_BASES.get("OWNER_IDENTITY", "") + "\n\n" + KNOWLEDGE_BASES.get("ORG_ECOSYSTEM", "")

    agent_specific = {
        "SHIELD":  "",
        "PULSE":   KNOWLEDGE_BASES.get("MARKET_INTEL", ""),
        "REACH":   KNOWLEDGE_BASES.get("COMMUNICATION_PLAYBOOK", ""),
        "INTEL":   KNOWLEDGE_BASES.get("MARKET_INTEL", ""),
        "AMPLIFY": KNOWLEDGE_BASES.get("CONTENT_CATALOG", ""),
    }

    return base + "\n\n" + agent_specific.get(agent.upper(), "")
