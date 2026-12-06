"""Prevent overlapping local runtimes against the same database on one host."""
import fcntl
import hashlib
import os
import tempfile
from contextlib import contextmanager


@contextmanager
def single_runtime(database_url: str):
    digest = hashlib.sha256(database_url.encode()).hexdigest()
    path = os.path.join(tempfile.gettempdir(), f"blackmeridian-{digest}.lock")
    with open(path, "a+") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise RuntimeError("Another BlackMeridian runtime owns this database on this host") from exc
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
