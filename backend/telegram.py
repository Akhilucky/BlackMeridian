"""Opt-in private Telegram bridge for the existing simulated mission runtime."""
import argparse
import hashlib
import http.client
import json
import logging
import os
import re
import ssl
import threading
import uuid

import certifi
from sqlalchemy.exc import IntegrityError

from backend.core.runtime import MissionRuntime
from backend.deadbolt.policy import authorize_research
from backend.research.wikipedia import ResearchError, ResearchLimiter, search

logger = logging.getLogger(__name__)
HELP = ("BLACKMERIDIAN / private assistant\n"
        "Ask a question or send /research <topic> for Wikipedia passages and links.\n"
        "Simulations: Restore simulated power; /status; /mission <id>.\n"
        "Project creation, code changes, external systems and voice are not connected.")


class TelegramError(Exception):
    pass


class TelegramClient:
    def __init__(self, token: str):
        if not re.fullmatch(r"[0-9]{5,20}:[A-Za-z0-9_-]{20,100}", token):
            raise ValueError("Invalid Telegram bot token format")
        self._token = token

    def call(self, method: str, payload: dict):
        if method not in {"getUpdates", "sendMessage", "getMe"}:
            raise TelegramError("Unsupported Telegram method")
        context = ssl.create_default_context(cafile=certifi.where())
        connection = http.client.HTTPSConnection("api.telegram.org", 443, timeout=15, context=context)
        try:
            connection.request("POST", f"/bot{self._token}/{method}",
                               body=json.dumps(payload), headers={"Content-Type": "application/json"})
            response = connection.getresponse()
            raw = response.read(262145)
            if response.status in (401, 404):
                raise TelegramError("Telegram rejected the bot token. Check the current token from BotFather.")
            if response.status == 409:
                raise TelegramError("Telegram reports another bot consumer or a configured webhook.")
            if response.status != 200 or len(raw) > 262144:
                raise TelegramError("Telegram request failed. Try again later.")
            data = json.loads(raw)
            if not isinstance(data, dict) or data.get("ok") is not True:
                raise TelegramError("Telegram request failed")
            return data.get("result")
        except ssl.SSLCertVerificationError as exc:
            raise TelegramError("Could not verify Telegram's HTTPS certificate.") from exc
        except (OSError, http.client.HTTPException, ValueError) as exc:
            # Never include request URLs or raw exception text: the token is in the URL.
            raise TelegramError("Telegram unavailable or returned an invalid response") from exc
        finally:
            connection.close()


def authorized_text(update: dict, chat_id: int) -> str | None:
    message = update.get("message")
    if not isinstance(message, dict):
        return None
    chat, sender = message.get("chat"), message.get("from")
    if not isinstance(chat, dict) or not isinstance(sender, dict):
        return None
    if chat.get("type") != "private" or chat.get("id") != chat_id or sender.get("id") != chat_id:
        return None
    text = message.get("text")
    return text.strip() if isinstance(text, str) and 0 < len(text) <= 200 else None


class TelegramBridge:
    def __init__(self, runtime: MissionRuntime, client: TelegramClient, chat_id: int, bot_identity: str,
                 initial_offset: int | None = None):
        self.runtime = runtime
        self.client = client
        self.chat_id = chat_id
        self.initial_offset = initial_offset
        self.research_limiter = ResearchLimiter()
        # Identity is a one-way fingerprint, not the token itself.
        self.namespace = uuid.uuid5(uuid.NAMESPACE_URL, "blackmeridian-telegram:" + bot_identity)
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None

    def handle(self, update: dict) -> str | None:
        update_id = update.get("update_id")
        if not isinstance(update_id, int) or isinstance(update_id, bool) or update_id < 0:
            return None
        text = authorized_text(update, self.chat_id)
        if text is None:
            return None
        if text.startswith("/pair "):
            return None
        if text.lower() in ("/start", "/help"):
            return HELP
        if text.lower() == "/status":
            missions = sorted(self.runtime.store.all_jobs(), key=lambda r: r.created_at, reverse=True)
            if not missions:
                return "No simulated missions yet. Send: Restore simulated power"
            report = missions[0]
            return f"Latest simulated mission: {report.status}. ID: {report.id}."
        if text.lower().startswith("/mission "):
            try:
                mission_id = str(uuid.UUID(text[9:].strip()))
            except ValueError:
                return "Send /mission followed by a full mission ID."
            job = self.runtime.store.job(mission_id)
            if job is None:
                return "Simulated mission not found."
            report = job[0]
            return (f"Simulated mission {report.id}: {report.status}. "
                    f"Time: {report.evaluation.recovery_time} simulated minutes; "
                    f"repair units used: {report.evaluation.resource_cost}.")
        is_question = bool(re.match(r"^(?:what|who|where|when|why|how|which|is|are|can|explain)\b", text, re.I)) or text.endswith("?")
        explicit = re.match(r"^/(?:research|ask)(?:\s+|$)(.*)$", text, re.I | re.S)
        if explicit or is_question:
            question = explicit.group(1).strip() if explicit else text
            if not question:
                return "Send /research followed by a question or topic."
            if not self.research_limiter.allow():
                return "Research limit reached. Please try again in a minute."
            research_id = str(uuid.uuid4())
            reference = f"research:{research_id}"
            decision = authorize_research(research_id, question, frozenset({"research.wikipedia.read"}))
            # Do not log the question; fail closed if its proposal and policy audit cannot be written.
            self.runtime.store.record_audit(reference, [
                ("research_proposed", {"provider": "en.wikipedia.org"}),
                ("policy_decision", decision.model_dump(mode="json"))])
            if not decision.allowed:
                return "Research request denied by policy."
            try:
                result = search(question)
            except ResearchError:
                self.runtime.store.record_audit(reference, [("research_failed", {})])
                return "Research is temporarily unavailable. Please try again later."
            self.runtime.store.record_audit(reference, [("research_completed", {"sources": len(result.sources)})])
            if not result.sources:
                return "I couldn't find a matching English Wikipedia article. Try different wording."
            return "Relevant English Wikipedia passages (not independently verified):\n\n" + "\n\n".join(
                f"{source.title}: {source.excerpt}\nSource: {source.url}" for source in result.sources) + f"\n\nResearch ID: {research_id}"
        # Deterministic mission IDs and the job's primary key prevent duplicate
        # execution if Telegram redelivers an update or the process restarts.
        mission_id = str(uuid.uuid5(self.namespace, str(update_id)))
        existing = self.runtime.store.job(mission_id)
        if existing is None:
            try:
                report = self.runtime.create(0, objective=text, planner="baseline", mission_id=mission_id)
            except ValueError:
                return HELP
            except IntegrityError:
                existing = self.runtime.store.job(mission_id)
                if existing is None:
                    raise
                report = existing[0]
        else:
            report = existing[0]
        if report.status in ("queued", "running"):
            self.runtime.start(report.id)
        return f"Simulated mission {report.id}: {report.status}. Send /status for the latest result."

    def start(self) -> None:
        self.thread = threading.Thread(target=self._poll, name="telegram-bridge", daemon=True)
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=16)

    def _poll(self) -> None:
        offset = self.initial_offset
        while not self.stop_event.is_set():
            try:
                payload = {"timeout": 10, "allowed_updates": ["message"]}
                if offset is not None:
                    payload["offset"] = offset
                updates = self.client.call("getUpdates", payload)
                if not isinstance(updates, list):
                    raise TelegramError("Invalid update list")
                for update in updates:
                    if self.stop_event.is_set():
                        return
                    if not isinstance(update, dict) or not isinstance(update.get("update_id"), int):
                        continue
                    reply = self.handle(update)
                    if reply is not None:
                        self.client.call("sendMessage", {"chat_id": self.chat_id, "text": reply})
                    offset = update["update_id"] + 1
            except Exception:
                # Avoid printing exceptions, URLs, message content, or credentials.
                logger.warning("Telegram bridge request failed; retrying")
                self.stop_event.wait(5)


def configured_bridge(runtime: MissionRuntime) -> TelegramBridge | None:
    if os.getenv("BLACKMERIDIAN_TELEGRAM_ENABLED", "0") != "1":
        return None
    token = os.getenv("BLACKMERIDIAN_TELEGRAM_BOT_TOKEN", "")
    raw_chat_id = os.getenv("BLACKMERIDIAN_TELEGRAM_CHAT_ID", "")
    if not re.fullmatch(r"[1-9][0-9]{0,19}", raw_chat_id):
        raise ValueError("Telegram requires an explicitly configured positive private chat ID")
    client = TelegramClient(token)
    identity = hashlib.sha256(token.encode()).hexdigest()
    offset = os.getenv("BLACKMERIDIAN_TELEGRAM_START_OFFSET", "")
    if offset and not re.fullmatch(r"[0-9]{1,20}", offset):
        raise ValueError("Invalid Telegram starting offset")
    return TelegramBridge(runtime, client, int(raw_chat_id), identity, int(offset) if offset else None)


def main() -> None:
    parser = argparse.ArgumentParser(description="Identify private Telegram chat IDs without printing message text")
    parser.add_argument("--identify", action="store_true", required=True)
    parser.parse_args()
    client = TelegramClient(os.environ.get("BLACKMERIDIAN_TELEGRAM_BOT_TOKEN", ""))
    try:
        updates = client.call("getUpdates", {"timeout": 0, "allowed_updates": ["message"]})
    except TelegramError:
        raise SystemExit("Could not contact Telegram. Check your token and network connection.") from None
    ids = set()
    for update in updates if isinstance(updates, list) else []:
        message = update.get("message", {}) if isinstance(update, dict) else {}
        chat = message.get("chat", {}) if isinstance(message, dict) else {}
        sender = message.get("from", {}) if isinstance(message, dict) else {}
        if isinstance(chat, dict) and isinstance(sender, dict) and chat.get("type") == "private" and chat.get("id") == sender.get("id") and isinstance(chat.get("id"), int):
            ids.add(chat["id"])
    if ids:
        print("Private chat IDs in pending updates:", *sorted(ids))
    else:
        print("No pending private messages. Send your bot /start and retry.")


if __name__ == "__main__":
    main()
