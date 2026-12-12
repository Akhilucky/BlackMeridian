import plistlib
from pathlib import Path

import pytest

from backend.setup import service


def test_service_install_contains_no_credentials_and_removes_only_its_file(tmp_path, monkeypatch):
    target = tmp_path / "LaunchAgents" / "com.blackmeridian.telegram.plist"
    monkeypatch.setattr(service.sys, "platform", "darwin")
    monkeypatch.setattr(service, "agent_path", lambda: target)
    calls = []
    monkeypatch.setattr(service.subprocess, "run", lambda command, **kwargs: calls.append(command))
    service.install(Path("/project"), "/python")
    payload = plistlib.loads(target.read_bytes())
    assert payload["Label"] == service.LABEL and payload["RunAtLoad"] is True
    assert payload["ProgramArguments"] == ["/python", "-m", "backend.setup.telegram", "--start"]
    assert "token" not in str(payload).lower()
    assert target.stat().st_mode & 0o777 == 0o600
    with pytest.raises(service.ServiceError, match="already exists"):
        service.install(Path("/project"), "/python")
    service.uninstall()
    assert not target.exists() and len(calls) == 2


def test_uninstall_rejects_unrecognized_file(tmp_path, monkeypatch):
    target = tmp_path / "agent.plist"
    target.write_bytes(plistlib.dumps({"Label": "different", "ProgramArguments": ["else"]}))
    monkeypatch.setattr(service.sys, "platform", "darwin")
    monkeypatch.setattr(service, "agent_path", lambda: target)
    with pytest.raises(service.ServiceError, match="not recognized"):
        service.uninstall()
    assert target.exists()


def test_malformed_agent_is_not_removed(tmp_path, monkeypatch):
    target = tmp_path / "agent.plist"
    target.write_bytes(plistlib.dumps(["not a dictionary"]))
    monkeypatch.setattr(service.sys, "platform", "darwin")
    monkeypatch.setattr(service, "agent_path", lambda: target)
    with pytest.raises(service.ServiceError, match="not recognized"):
        service.uninstall()
    assert target.exists()
