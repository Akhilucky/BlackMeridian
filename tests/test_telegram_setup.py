import pytest

from backend.setup.telegram import pairing_chat
from backend.telegram import TelegramError


def update(chat_id: int, text: str, kind: str = "private", sender: int | None = None):
    return {"message": {"chat": {"id": chat_id, "type": kind},
        "from": {"id": sender if sender is not None else chat_id}, "text": text}}


def test_pairing_requires_exact_code_private_chat_and_matching_sender():
    code = "0123456789abcdef"
    assert pairing_chat([update(123, f"/pair {code}")], code) == 123
    assert pairing_chat([update(123, "/pair wrong")], code) is None
    assert pairing_chat([update(123, f"/pair {code}", kind="group")], code) is None
    assert pairing_chat([update(123, f"/pair {code}", sender=999)], code) is None
    assert pairing_chat([update(123, "text /pair " + code)], code) is None
    assert pairing_chat([{}, None, {"message": None}], code) is None


def test_pairing_rejects_multiple_accounts_and_invalid_updates():
    with pytest.raises(TelegramError):
        pairing_chat([update(1, "/pair x"), update(2, "/pair x")], "x")
    with pytest.raises(TelegramError):
        pairing_chat({}, "x")


def test_interactive_setup_keeps_token_out_of_output(monkeypatch, capsys):
    from backend.setup import telegram as setup

    token = "12345:" + "a" * 30
    code = "0123456789abcdef"
    calls = []
    class Client:
        def __init__(self, supplied):
            assert supplied == token
        def call(self, method, payload):
            if method == "getMe":
                return {"username": "ExampleBot"}
            return [{"update_id": 18, **update(123, f"/pair {code}")}]
    monkeypatch.setattr(setup, "port_available", lambda: True)
    monkeypatch.setattr(setup.getpass, "getpass", lambda prompt: token)
    monkeypatch.setattr(setup.secrets, "token_hex", lambda n: code)
    monkeypatch.setattr(setup, "TelegramClient", Client)
    values = iter(["", "y"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(values))
    for name in ("BLACKMERIDIAN_TELEGRAM_BOT_TOKEN", "BLACKMERIDIAN_TELEGRAM_CHAT_ID",
                 "BLACKMERIDIAN_TELEGRAM_ENABLED", "BLACKMERIDIAN_TELEGRAM_START_OFFSET"):
        monkeypatch.delenv(name, raising=False)
    def start(app, **kwargs):
        calls.append((app, kwargs, setup.os.environ["BLACKMERIDIAN_TELEGRAM_CHAT_ID"]))
        assert setup.os.environ["BLACKMERIDIAN_TELEGRAM_BOT_TOKEN"] == token
        assert setup.os.environ["BLACKMERIDIAN_TELEGRAM_ENABLED"] == "1"
        assert setup.os.environ["BLACKMERIDIAN_TELEGRAM_START_OFFSET"] == "19"
    monkeypatch.setattr(setup.uvicorn, "run", start)
    setup.main()
    assert calls[0][0] == "backend.api.main:app" and calls[0][2] == "123"
    assert token not in capsys.readouterr().out


def test_pairing_ignores_non_ascii_message():
    assert pairing_chat([update(123, "/pair 🔒")], "abc") is None
