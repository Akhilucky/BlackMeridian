"""Store one Telegram pairing in macOS Keychain; no plaintext fallback."""
import json
import re
import sys

SERVICE = "blackmeridian.telegram"
ACCOUNT = "private-bot"


class CredentialError(Exception):
    pass


def _backend():
    if sys.platform != "darwin":
        raise CredentialError("Saved pairing requires macOS Keychain.")
    try:
        import keyring
        backend = keyring.get_keyring()
    except Exception as exc:
        raise CredentialError("Unable to access macOS Keychain.") from exc
    if type(backend).__module__ != "keyring.backends.macOS":
        raise CredentialError("macOS Keychain is unavailable; no insecure fallback is allowed.")
    return backend


def save(token: str, chat_id: int) -> None:
    if not re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,100}", token) or type(chat_id) is not int or chat_id <= 0:
        raise CredentialError("Invalid pairing credentials.")
    try:
        _backend().set_password(SERVICE, ACCOUNT, json.dumps({"token": token, "chat_id": chat_id}))
    except CredentialError:
        raise
    except Exception as exc:
        raise CredentialError("Could not save the pairing in macOS Keychain.") from exc


def load() -> tuple[str, int]:
    try:
        value = _backend().get_password(SERVICE, ACCOUNT)
        data = json.loads(value) if value else None
        if not isinstance(data, dict) or not isinstance(data.get("token"), str) or type(data.get("chat_id")) is not int or data["chat_id"] <= 0 or not re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,100}", data["token"]):
            raise CredentialError("No valid saved pairing. Run the pairing setup first.")
        return data["token"], data["chat_id"]
    except CredentialError:
        raise
    except Exception as exc:
        raise CredentialError("Could not read the pairing from macOS Keychain.") from exc


def forget() -> None:
    try:
        backend = _backend()
        if backend.get_password(SERVICE, ACCOUNT):
            backend.delete_password(SERVICE, ACCOUNT)
    except CredentialError:
        raise
    except Exception as exc:
        raise CredentialError("Could not remove the saved pairing from macOS Keychain.") from exc
