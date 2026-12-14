"""Atomic publication of run artifacts."""

from __future__ import annotations

import hashlib
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile
from time import sleep
from typing import Union

PathLike = Union[str, Path]


@contextmanager
def atomic_output(path: PathLike):
    """Publish a binary stream to its target only after a successful write."""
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
        for attempt in range(6):
            try:
                os.replace(temporary, target)
                break
            except PermissionError as error:
                if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 5:
                    raise
                sleep(0.05 * 2**attempt)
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
