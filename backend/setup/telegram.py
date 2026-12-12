"""Pair one Telegram private chat without saving credentials to disk."""
import argparse
import getpass
import os
import re
import secrets
import socket

import uvicorn

from pathlib import Path
import sys

from backend import credentials
from backend.setup import service
from backend.telegram import TelegramClient, TelegramError


def pairing_chat(updates: object, code: str) -> int | None:
    """Accept exactly one private sender who supplied the one-time code."""
    if not isinstance(updates, list):
        raise TelegramError("Invalid update list")
    matches: set[int] = set()
    for update in updates:
        if not isinstance(update, dict):
            continue
        message = update.get("message")
        if not isinstance(message, dict):
            continue
        chat, sender, text = message.get("chat"), message.get("from"), message.get("text")
        if not isinstance(chat, dict) or not isinstance(sender, dict) or not isinstance(text, str):
            continue
        chat_id = chat.get("id")
        if (chat.get("type") == "private" and type(chat_id) is int and chat_id > 0
                and sender.get("id") == chat_id and text.strip().isascii()
                and secrets.compare_digest(text.strip(), f"/pair {code}")):
            matches.add(chat_id)
    if len(matches) > 1:
        raise TelegramError("More than one private account sent this pairing code")
    return next(iter(matches), None)


def port_available() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        try:
            probe.bind(("127.0.0.1", 8000))
        except OSError:
            return False
    return True


def start_api(token: str, chat_id: int, offset: int | None = None) -> None:
    os.environ["BLACKMERIDIAN_TELEGRAM_BOT_TOKEN"] = token
    os.environ["BLACKMERIDIAN_TELEGRAM_CHAT_ID"] = str(chat_id)
    os.environ["BLACKMERIDIAN_TELEGRAM_ENABLED"] = "1"
    if offset is None:
        os.environ.pop("BLACKMERIDIAN_TELEGRAM_START_OFFSET", None)
    else:
        os.environ["BLACKMERIDIAN_TELEGRAM_START_OFFSET"] = str(offset)
    print("Starting BLACKMERIDIAN. Keep this terminal open; press Ctrl+C to stop.")
    print("In your Telegram bot, send /help or ask a question.")
    uvicorn.run("backend.api.main:app", host="127.0.0.1", port=8000, log_level="info")


def main() -> None:
    parser = argparse.ArgumentParser(description="Pair or start your private Telegram bot")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--start", action="store_true", help="Start using your saved Keychain pairing")
    group.add_argument("--forget", action="store_true", help="Remove saved pairing from Keychain")
    group.add_argument("--install-service", action="store_true", help="Install macOS login service")
    group.add_argument("--uninstall-service", action="store_true", help="Remove macOS login service")
    args = parser.parse_args()
    if args.install_service:
        if not port_available():
            raise SystemExit("Port 8000 is in use. Stop the foreground API before installing the service.")
        try:
            credentials.load()
            service.install(Path(__file__).resolve().parents[2], sys.executable)
        except (credentials.CredentialError, service.ServiceError) as exc:
            raise SystemExit(str(exc)) from None
        print("Login service installed. It runs while you are logged in and your Mac is awake.")
        return
    if args.uninstall_service:
        try:
            service.uninstall()
        except service.ServiceError as exc:
            raise SystemExit(str(exc)) from None
        print("Login service removed; the Keychain pairing remains saved.")
        return
    if args.forget:
        try:
            credentials.forget()
        except credentials.CredentialError as exc:
            raise SystemExit(str(exc)) from None
        print("Saved pairing removed. Stop any running bot separately.")
        return
    print("BLACKMERIDIAN / TELEGRAM SETUP")
    if not port_available():
        raise SystemExit("Port 8000 is already in use. Stop the existing BLACKMERIDIAN API first, then retry.")
    if args.start:
        try:
            token, chat_id = credentials.load()
            TelegramClient(token).call("getMe", {})
        except (credentials.CredentialError, TelegramError, ValueError) as exc:
            raise SystemExit(f"Could not start saved pairing: {exc}") from None
        start_api(token, chat_id)
        return
    print("You may save this pairing in macOS Keychain after verifying your account.")
    token = getpass.getpass("Paste the bot token from BotFather (hidden): ").strip()
    try:
        client = TelegramClient(token)
        bot = client.call("getMe", {})
        if not isinstance(bot, dict) or not isinstance(bot.get("username"), str):
            raise TelegramError("Invalid bot information")
        username = bot["username"]
        if not re.fullmatch(r"[A-Za-z0-9_]{5,32}", username):
            raise TelegramError("Invalid bot username")
        code = secrets.token_hex(8)
        print(f"On your phone, open @{username} in Telegram and send exactly:")
        print(f"/pair {code}")
        input("After sending it, press Enter here. ")
        updates = client.call("getUpdates", {"timeout": 0, "allowed_updates": ["message"]})
        chat_id = pairing_chat(updates, code)
        if chat_id is None:
            raise TelegramError("Pairing message not found. Check the bot and try again")
        update_ids = [u.get("update_id") for u in updates if isinstance(u, dict)
                      and type(u.get("update_id")) is int and u["update_id"] >= 0]
        if not update_ids:
            raise TelegramError("Pairing updates have no valid update identifiers")
        start_offset = max(update_ids) + 1
    except ValueError:
        raise SystemExit("Pairing failed: the token format is invalid. Paste the current token from BotFather without extra text.") from None
    except TelegramError as exc:
        # TelegramError contains only messages authored by this application, never the token.
        raise SystemExit(f"Pairing failed: {exc}") from None
    print("A private account sent the pairing code. Only approve if you sent that message.")
    if input("Pair this account and start the local API? [y/N] ").strip().lower() != "y":
        raise SystemExit("Pairing cancelled; no credentials were saved.")
    save = input("Save this pairing in macOS Keychain for future starts? [y/N] ").strip().lower() == "y"
    if save:
        try:
            credentials.save(token, chat_id)
        except credentials.CredentialError as exc:
            raise SystemExit(f"Pairing was not saved: {exc}") from None
        print("Saved to macOS Keychain. Use --start next time.")
    else:
        print("Pairing is temporary; you will need to pair again next time.")
    start_api(token, chat_id, start_offset)


if __name__ == "__main__":
    main()
