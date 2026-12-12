import json

import pytest

from backend import credentials


class FakeKeychain:
    def __init__(self): self.data = None
    def set_password(self, service, account, data): self.data = data
    def get_password(self, service, account): return self.data
    def delete_password(self, service, account): self.data = None


def test_keychain_round_trip_and_forget(monkeypatch):
    backend = FakeKeychain()
    monkeypatch.setattr(credentials, "_backend", lambda: backend)
    token = "12345:" + "a" * 30
    credentials.save(token, 123)
    assert credentials.load() == (token, 123)
    credentials.forget()
    with pytest.raises(credentials.CredentialError):
        credentials.load()


def test_invalid_pairing_never_saved(monkeypatch):
    backend = FakeKeychain()
    monkeypatch.setattr(credentials, "_backend", lambda: backend)
    with pytest.raises(credentials.CredentialError):
        credentials.save("bad token", 123)
    assert backend.data is None
    backend.data = json.dumps({"token": "bad", "chat_id": 123})
    with pytest.raises(credentials.CredentialError):
        credentials.load()


def test_no_insecure_backend_on_non_macos(monkeypatch):
    monkeypatch.setattr(credentials.sys, "platform", "linux")
    with pytest.raises(credentials.CredentialError, match="macOS Keychain"):
        credentials._backend()


def test_insecure_keyring_backend_is_rejected(monkeypatch):
    import sys
    import types

    monkeypatch.setattr(credentials.sys, "platform", "darwin")
    module = types.ModuleType("keyring")
    module.get_keyring = lambda: FakeKeychain()
    monkeypatch.setitem(sys.modules, "keyring", module)
    with pytest.raises(credentials.CredentialError, match="no insecure fallback"):
        credentials._backend()
