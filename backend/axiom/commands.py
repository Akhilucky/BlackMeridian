"""Narrow explicit command grammar; never interpret arbitrary prose as authority."""
import re

SUPPORTED = {"restore power", "restore critical infrastructure", "run blackout simulation",
             "restore simulated power", "restore simulated critical infrastructure"}


def validate_objective(text: str) -> str:
    text = text.strip()
    normalized = re.sub(r"\s+", " ", text.lower()).rstrip(".! ")
    if normalized not in SUPPORTED:
        raise ValueError("Unsupported request. Try: Restore simulated power. "
                         "Research, project creation, and self-modification are not available.")
    return text
