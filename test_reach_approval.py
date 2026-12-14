import asyncio
import os

os.environ.setdefault("JUSTIN_CHAT_ID", "12345")

import scheduler.reach_autoresponder as ra
from scheduler.reach_autoresponder import ReachAutoResponder


class FakeBot:
    def __init__(self):
        self.sent = []

    async def send_message(self, chat_id=None, text=None, parse_mode=None):
        self.sent.append({"chat_id": chat_id, "text": text})


class FakeApp:
    def __init__(self):
        self.bot = FakeBot()


class FakeGmail:
    def __init__(self):
        self.sent = []

    async def send_email(self, to=None, subject=None, body=None, account=None, reply_to_id=None):
        self.sent.append({"to": to, "subject": subject, "body": body,
                          "account": account, "reply_to_id": reply_to_id})


class FakeMessage:
    def __init__(self, text):
        self.content = [type("C", (), {"text": text})()]


class FakeClient:
    async def messages_create(self, **kwargs):
        return FakeMessage("Thanks for reaching out — happy to chat next week.")


class FakeClientWrapper:
    def __init__(self):
        self.messages = type("M", (), {"create": FakeClient().messages_create})()


class FakeTracker:
    def __init__(self):
        self.logged = []

    async def log_action(self, agent, action_type, summary=None, metadata=None):
        self.logged.append({"agent": agent, "type": action_type, "summary": summary})
        return "act_fake123"


def make_responder():
    app = FakeApp()
    gmail = FakeGmail()
    responder = ReachAutoResponder(app, gmail)
    responder.client = FakeClientWrapper()
    tracker = FakeTracker()
    ra.outcome_tracker = tracker
    return responder, app, gmail, tracker


EMAIL = {
    "id": "msg42",
    "from": "someone@example.com",
    "subject": "Collab idea",
    "snippet": "Loved your work, want to collaborate",
    "body": "Loved your work, want to collaborate",
}


async def test_draft_queued_not_sent():
    print("--- Test: draft queued, nothing sent ---")
    responder, app, gmail, _ = make_responder()
    result = await responder._auto_reply(EMAIL, "collab", "business")
    assert result is not None, "expected pending result dict"
    assert gmail.sent == [], f"sent mail without approval: {gmail.sent}"
    assert result["approval_id"] in responder.pending
    assert any("needs approval" in m["text"] for m in app.bot.sent), \
        "no approval request sent to Telegram"
    print(f"✅ draft queued as {result['approval_id']}, gmail untouched\n")


async def test_send_approves_and_dispatches():
    print("--- Test: SEND token dispatches ---")
    responder, app, gmail, tracker = make_responder()
    result = await responder._auto_reply(EMAIL, "collab", "business")
    approval_id = result["approval_id"]
    resp = await responder.handle_approval(f"SEND {approval_id}")
    assert resp and "✅" in resp, f"unexpected response: {resp}"
    assert len(gmail.sent) == 1 and gmail.sent[0]["to"] == "someone@example.com"
    assert gmail.sent[0]["reply_to_id"] == "msg42"
    assert tracker.logged and tracker.logged[0]["type"] == "approved_reply_email"
    assert approval_id not in responder.pending
    print(f"✅ sent after approval, logged as {tracker.logged[0]['type']}\n")


async def test_skip_discards():
    print("--- Test: SKIP discards ---")
    responder, app, gmail, _ = make_responder()
    result = await responder._auto_reply(EMAIL, "fan", "personal")
    approval_id = result["approval_id"]
    resp = await responder.handle_approval(f"SKIP {approval_id}")
    assert resp and "⏭" in resp
    assert approval_id not in responder.pending
    assert gmail.sent == []
    print("✅ skipped, nothing sent\n")


async def test_edit_sends_modified_body():
    print("--- Test: EDIT sends modified body ---")
    responder, app, gmail, _ = make_responder()
    result = await responder._auto_reply(EMAIL, "press", "business")
    approval_id = result["approval_id"]
    resp = await responder.handle_approval(f"EDIT {approval_id} Custom reply text here")
    assert resp and "✏️" in resp
    assert gmail.sent[0]["body"] == "Custom reply text here"
    print("✅ edited body sent\n")


async def test_foreign_tokens_fall_through():
    print("--- Test: foreign EDIT/SKIP ids return None ---")
    responder, app, gmail, _ = make_responder()
    assert await responder.handle_approval("EDIT li_10_9 new caption") is None
    assert await responder.handle_approval("SKIP li_10_9") is None
    assert await responder.handle_approval("POST li_10_9") is None
    resp = await responder.handle_approval("SEND reach_nonexistent")
    assert resp and "⚠️" in resp  # SEND is reach-only: warn rather than fall through
    print("✅ non-reach tokens fall through to scheduler\n")


async def main():
    await test_draft_queued_not_sent()
    await test_send_approves_and_dispatches()
    await test_skip_discards()
    await test_edit_sends_modified_body()
    await test_foreign_tokens_fall_through()
    print("All REACH approval tests passed.")


if __name__ == "__main__":
    asyncio.run(main())
