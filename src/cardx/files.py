"""Atomic publication of run artifacts."""

from __future__ import annotations

import hashlib
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Union

PathLike = Union[str, Path]
_PUBLICATION = ContextVar("cardx_publication_account", default=None)


@contextmanager
def track_publication(account):
    token = _PUBLICATION.set(account)
    try:
        yield
    finally:
        _PUBLICATION.reset(token)


def publish_path(source, target, *, replace=None):
    """Retry the same staged artifact on specific transient Windows errors."""
    if replace is None:
        replace = os.replace
    for attempt in range(6):
        try:
            replace(source, target)
            return
        except PermissionError as error:
            if getattr(error, "winerror", None) not in (5, 32, 33) or attempt == 5:
                raise
            start = time.perf_counter()
            time.sleep(0.05 * 2**attempt)
            account = _PUBLICATION.get()
            if account is not None:
                account.publication_retries += 1
                account.publication_retry_seconds += time.perf_counter() - start


@contextmanager
def atomic_output(path: PathLike):
    """Publish a binary stream to its target only after a successful write."""
    target = Path(path)
    stream = NamedTemporaryFile(
        mode="wb", dir=target.parent, prefix=f".{target.name}.", suffix=".tmp", delete=False
    )
    temporary = Path(stream.name)
    flushed = False
    try:
        with stream:
            yield stream
            stream.flush()
            os.fsync(stream.fileno())
            flushed = True
        publish_path(temporary, target)
    finally:
        if not flushed:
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
