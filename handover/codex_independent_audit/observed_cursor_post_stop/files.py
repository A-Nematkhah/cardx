"""Atomic publication of run artifacts."""

from __future__ import annotations

import hashlib
import os
import time
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Union

PathLike = Union[str, Path]


@contextmanager
def atomic_output(path: PathLike, *, replace_retries: int = 12, replace_backoff_s: float = 0.05):
    """Publish a binary stream to its target only after a successful write.

    On Windows, transient WinError 5 (Access denied) can occur when another
    scanner holds the destination briefly; retry replace before failing closed.
    """
    target = Path(path)
    stream = NamedTemporaryFile(
        mode="wb", dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False
    )
    temporary = Path(stream.name)
    try:
        with stream:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
        delay = replace_backoff_s
        last_error = None
        for attempt in range(replace_retries):
            try:
                os.replace(temporary, target)
                last_error = None
                break
            except PermissionError as exc:
                last_error = exc
                time.sleep(delay)
                delay = min(delay * 1.5, 1.0)
        if last_error is not None:
            raise last_error
    finally:
        temporary.unlink(missing_ok=True)


def atomic_write_bytes(path: PathLike, content: bytes) -> None:
    with atomic_output(path) as stream:
        stream.write(content)


def atomic_write_text(path: PathLike, content: str) -> None:
    atomic_write_bytes(path, content.encode("utf-8"))


def file_sha256(path):
    checksum = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            checksum.update(block)
    return checksum.hexdigest()
