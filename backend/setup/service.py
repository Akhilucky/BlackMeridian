"""Explicit opt-in macOS LaunchAgent management; credentials stay in Keychain."""
import os
import plistlib
import subprocess
import sys
from pathlib import Path

LABEL = "com.blackmeridian.telegram"


class ServiceError(Exception):
    pass


def agent_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def install(project_dir: Path, python_path: str) -> None:
    if sys.platform != "darwin":
        raise ServiceError("Background service installation requires macOS.")
    target = agent_path()
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    payload = {"Label": LABEL,
               "ProgramArguments": [python_path, "-m", "backend.setup.telegram", "--start"],
               "WorkingDirectory": str(project_dir), "RunAtLoad": True,
               "KeepAlive": True, "ThrottleInterval": 30}
    try:
        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    except FileExistsError as exc:
        raise ServiceError("The LaunchAgent already exists. Uninstall it before reinstalling.") from exc
    except OSError as exc:
        raise ServiceError("Could not create the LaunchAgent file.") from exc
    try:
        with os.fdopen(descriptor, "wb") as output:
            plistlib.dump(payload, output)
    except OSError as exc:
        target.unlink(missing_ok=True)
        raise ServiceError("Could not write the LaunchAgent file.") from exc
    try:
        subprocess.run(["/bin/launchctl", "bootstrap", f"gui/{os.getuid()}", str(target)],
                       check=True, capture_output=True, timeout=15)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ServiceError("LaunchAgent file was created, but startup could not be verified. "
                           "See the service troubleshooting instructions.") from exc


def uninstall() -> None:
    if sys.platform != "darwin":
        raise ServiceError("Background service removal requires macOS.")
    target = agent_path()
    if not target.exists() or target.is_symlink():
        raise ServiceError("No managed LaunchAgent file was found.")
    try:
        with target.open("rb") as file:
            data = plistlib.load(file)
        if (not isinstance(data, dict) or data.get("Label") != LABEL
                or not isinstance(data.get("ProgramArguments"), list)
                or data["ProgramArguments"][-3:] != ["-m", "backend.setup.telegram", "--start"]):
            raise ServiceError("The LaunchAgent is not recognized; it was not changed.")
        subprocess.run(["/bin/launchctl", "bootout", f"gui/{os.getuid()}/{LABEL}"],
                       check=True, capture_output=True, timeout=15)
        target.unlink()
    except ServiceError:
        raise
    except (OSError, ValueError, plistlib.InvalidFileException, subprocess.SubprocessError) as exc:
        raise ServiceError("Could not stop and remove the LaunchAgent; its file was retained.") from exc
