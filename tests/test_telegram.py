import json

import pytest

from backend.core.persistence import ReportStore
from backend.core.runtime import MissionRuntime
from backend.telegram import TelegramBridge, TelegramClient, TelegramError, authorized_text, configured_bridge


def update(number=42, chat=123, text="Restore simulated power", chat_type="private", sender=None):
    return {"update_id": number, "message": {"chat": {"id": chat, "type": chat_type},
        "from": {"id": chat if sender is None else sender}, "text": text}}


def test_telegram_authorization_is_private_and_exact():
    assert authorized_text(update(), 123) == "Restore simulated power"
    assert authorized_text(update(chat=124), 123) is None
    assert authorized_text(update(chat_type="group"), 123) is None
    assert authorized_text(update(sender=124), 123) is None
    assert authorized_text(update(text="x" * 201), 123) is None
    assert authorized_text({"message": {"chat": {"id": 123}}}, 123) is None


def test_redelivery_and_restart_do_not_create_duplicate_missions(tmp_path, monkeypatch):
    store = ReportStore(f"sqlite:///{tmp_path}/telegram.db")
    runtime = MissionRuntime(store)
    started = []
    monkeypatch.setattr(runtime, "start", lambda mission_id: started.append(mission_id))
    bridge = TelegramBridge(runtime, object(), 123, "test-identity")
    first = bridge.handle(update())
    assert "Simulated mission" in first
    mission_id = store.all_jobs()[0].id
    assert bridge.handle(update()) == first
    restarted = TelegramBridge(runtime, object(), 123, "test-identity")
    assert restarted.handle(update()) == first
    assert len(store.all_jobs()) == 1
    assert started == [mission_id, mission_id, mission_id]
    assert bridge.handle(update(number=43, chat=124)) is None
    assert bridge.handle(update(number=46, text="/pair 0123456789abcdef")) is None
    assert bridge.handle(update(number=44, text="delete all files")).startswith("BLACKMERIDIAN")
    assert len(store.all_jobs()) == 1
    assert mission_id in bridge.handle(update(number=45, text="/status"))


def test_telegram_requires_explicit_secure_configuration(tmp_path, monkeypatch):
    runtime = MissionRuntime(ReportStore(f"sqlite:///{tmp_path}/config.db"))
    monkeypatch.delenv("BLACKMERIDIAN_TELEGRAM_ENABLED", raising=False)
    assert configured_bridge(runtime) is None
    monkeypatch.setenv("BLACKMERIDIAN_TELEGRAM_ENABLED", "1")
    with pytest.raises(ValueError):
        configured_bridge(runtime)
    monkeypatch.setenv("BLACKMERIDIAN_TELEGRAM_CHAT_ID", "123")
    monkeypatch.setenv("BLACKMERIDIAN_TELEGRAM_BOT_TOKEN", "12345:" + "a" * 30)
    assert configured_bridge(runtime).chat_id == 123


def test_telegram_client_uses_fixed_destination_and_sanitizes_errors(monkeypatch):
    token = "12345:" + "a" * 30
    calls = {}
    class Response:
        status = 200
        def read(self, length): return json.dumps({"ok": True, "result": []}).encode()
    class Connection:
        def __init__(self, host, port, timeout, context):
            calls["host"] = host, port, timeout
            calls["context"] = context
        def request(self, method, path, body, headers): calls["request"] = method, path, json.loads(body)
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr("backend.telegram.http.client.HTTPSConnection", Connection)
    client = TelegramClient(token)
    assert client.call("getUpdates", {"timeout": 0}) == []
    assert calls["host"] == ("api.telegram.org", 443, 15)
    import ssl
    assert calls["context"].verify_mode == ssl.CERT_REQUIRED
    assert calls["context"].check_hostname
    assert calls["request"][0] == "POST"
    assert calls["request"][1] == f"/bot{token}/getUpdates"
    with pytest.raises(TelegramError):
        client.call("deleteWebhook", {})
    class Broken(Connection):
        def request(self, *args, **kwargs): raise OSError(f"secret {token}")
    monkeypatch.setattr("backend.telegram.http.client.HTTPSConnection", Broken)
    with pytest.raises(TelegramError) as error:
        client.call("sendMessage", {})
    assert token not in str(error.value)


def test_poll_only_replies_to_authorized_private_chat(tmp_path, monkeypatch):
    runtime = MissionRuntime(ReportStore(f"sqlite:///{tmp_path}/poll.db"))
    monkeypatch.setattr(runtime, "start", lambda mission_id: None)
    class Client:
        def __init__(self):
            self.sent = []
            self.bridge = None
            self.polls = 0
        def call(self, method, payload):
            if method == "sendMessage":
                self.sent.append(payload)
                return {}
            self.polls += 1
            if self.polls == 1:
                return [update(number=1, chat=999), update(number=2, text="Restore simulated power")]
            self.bridge.stop_event.set()
            assert payload["offset"] == 3
            return []
    client = Client()
    bridge = TelegramBridge(runtime, client, 123, "test-identity")
    client.bridge = bridge
    bridge._poll()
    assert len(client.sent) == 1 and client.sent[0]["chat_id"] == 123
    assert len(runtime.store.all_jobs()) == 1
    assert "Simulated mission" in client.sent[0]["text"]


def test_bridge_starts_after_pairing_updates(tmp_path, monkeypatch):
    runtime = MissionRuntime(ReportStore(f"sqlite:///{tmp_path}/offset.db"))
    class Client:
        def __init__(self): self.bridge = None
        def call(self, method, payload):
            assert method == "getUpdates" and payload["offset"] == 23
            self.bridge.stop_event.set()
            return []
    client = Client()
    bridge = TelegramBridge(runtime, client, 123, "identity", initial_offset=23)
    client.bridge = bridge
    bridge._poll()
    assert runtime.store.all_jobs() == []


@pytest.mark.parametrize(("status", "message"), [(401, "token"), (409, "consumer")])
def test_safe_telegram_status_diagnostics(monkeypatch, status, message):
    class Response:
        def __init__(self): self.status = status
        def read(self, length): return b'{}'
    class Connection:
        def __init__(self, *args, **kwargs): pass
        def request(self, *args, **kwargs): pass
        def getresponse(self): return Response()
        def close(self): pass
    monkeypatch.setattr("backend.telegram.http.client.HTTPSConnection", Connection)
    with pytest.raises(TelegramError, match=message):
        TelegramClient("12345:" + "a" * 30).call("getMe", {})


def test_mission_lookup_is_read_only(tmp_path, monkeypatch):
    runtime = MissionRuntime(ReportStore(f"sqlite:///{tmp_path}/lookup.db"))
    monkeypatch.setattr(runtime, "start", lambda mission_id: None)
    bridge = TelegramBridge(runtime, object(), 123, "identity")
    bridge.handle(update())
    mission = runtime.store.all_jobs()[0]
    result = bridge.handle(update(number=43, text=f"/mission {mission.id}"))
    assert mission.id in result and "queued" in result
    assert "full mission ID" in bridge.handle(update(number=44, text="/mission bad"))
    assert len(runtime.store.all_jobs()) == 1
