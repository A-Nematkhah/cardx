"""Use real Windows sharing denial and subprocess interruption on synthetic files."""
import os
from pathlib import Path
import subprocess
import sys
from time import perf_counter, sleep

import numpy as np
import pytest

from cardx import files, transitions
from cardx.resources import BudgetJournal


_READER = r"""
import ctypes
from ctypes import wintypes
from pathlib import Path
import sys
import time
target, ready, release = map(Path, sys.argv[1:])
kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
kernel.CreateFileW.restype = wintypes.HANDLE
kernel.CloseHandle.argtypes = [wintypes.HANDLE]
handle = kernel.CreateFileW(str(target), 0x80000000, 3, None, 3, 0x80, None)
if handle == ctypes.c_void_p(-1).value:
    raise ctypes.WinError(ctypes.get_last_error())
ready.touch()
try:
    until = time.monotonic() + 15
    while not release.exists() and time.monotonic() < until:
        time.sleep(.01)
finally:
    kernel.CloseHandle(handle)
"""


@pytest.mark.skipif(os.name != "nt", reason="Native Windows CreateFile sharing flags")
@pytest.mark.parametrize("release_after_first", [True, False])
def test_native_windows_publication_with_concurrent_reader(tmp_path, monkeypatch, release_after_first):
    dest, ready, release = [tmp_path / name for name in ("manifest", "ready", "release")]
    dest.write_bytes(b"old")
    journal = BudgetJournal(tmp_path / "budget", {})
    reader = subprocess.Popen([sys.executable, "-B", "-c", _READER, str(dest), str(ready), str(release)],
                              creationflags=subprocess.CREATE_NO_WINDOW)
    replace = os.replace
    denied = []
    temp_paths = []
    journal_writes = []
    def observe(source, target):
        if target != dest:
            assert target == journal.path
            journal_writes.append(source)
            return replace(source, target)
        temp_paths.append(source)
        try:
            replace(source, target)
        except PermissionError as error:
            denied.append(error.winerror)
            assert source.read_bytes() == b"new" and target.read_bytes() == b"old"
            if release_after_first:
                release.touch()
                assert reader.wait(timeout=5) == 0
            raise

    try:
        end = perf_counter() + 10
        while not ready.exists() and reader.poll() is None and perf_counter() < end:
            sleep(.01)
        assert ready.exists()
        monkeypatch.setattr(files.os, "replace", observe)
        with journal.reserve("write", maxima={}, metadata={}):
            if release_after_first:
                files.atomic_write_bytes(dest, b"new")
                assert dest.read_bytes() == b"new" and len(denied) == 1
            else:
                with pytest.raises(PermissionError):
                    files.atomic_write_bytes(dest, b"new")
                assert dest.read_bytes() == b"old" and len(denied) == 6
        assert set(denied) <= {5, 32, 33}
        assert len(set(temp_paths)) == 1
        assert len(set(journal_writes)) == 2  # independent reservation and settlement
        receipt = journal.snapshot()["settlements"]["write"]
        assert receipt["publication_retries"] == (1 if release_after_first else 5)
        assert receipt["publication_retry_seconds_subset_of_wall"] > 0
    finally:
        release.touch()
        if reader.poll() is None:
            assert reader.wait(timeout=5) == 0
    if not release_after_first:
        orphan, = tmp_path.glob(".manifest.*.tmp")
        assert orphan.read_bytes() == b"new"
        files.atomic_write_bytes(dest, b"new")
        assert dest.read_bytes() == b"new" and orphan.read_bytes() == b"new"


def test_interrupted_writer_leaves_previous_target_and_retains_orphan(tmp_path):
    src = str(Path("src").resolve())
    target = tmp_path / "document"
    target.write_bytes(b"old")
    child = ("import os,sys; sys.path.insert(0,sys.argv[1]); "
             "from cardx.files import atomic_output\n"
             "with atomic_output(sys.argv[2]) as output:\n"
             " output.write(b'incomplete'); output.flush(); os.fsync(output.fileno()); os._exit(87)\n")
    proc = subprocess.run([sys.executable, "-B", "-c", child, src, str(target)], timeout=15, check=False)
    assert proc.returncode == 87 and target.read_bytes() == b"old"
    orphan, = tmp_path.glob(".document.*.tmp")
    assert orphan.read_bytes() == b"incomplete"
    files.atomic_write_bytes(target, b"next")
    assert target.read_bytes() == b"next" and orphan.read_bytes() == b"incomplete"


def test_manifest_recovery_uses_same_durable_shard(tmp_path, monkeypatch):
    row = {name: np.zeros(shape, dtype=dtype) for name, (dtype, shape) in transitions.SCHEMA.items()}
    real_write = transitions.write_json
    with transitions.open_recorder(tmp_path, {"probe": True}, shard_size=1) as recorder:
        def fail_manifest(path, document):
            if document["shards"]:
                raise PermissionError("synthetic persistent manifest denial")
            real_write(path, document)

        with monkeypatch.context() as patch:
            patch.setattr(transitions, "write_json", fail_manifest)
            with pytest.raises(PermissionError):
                recorder.append(**{**row, "training_step": 1})
        assert transitions.load_manifest(tmp_path)[1] == transitions.EMPTY
        durable, = tmp_path.glob("shard-*.npz")
        assert recorder.flush()["step"] == 1
    assert [durable] == list(tmp_path.glob("shard-*.npz"))
    assert len(list(transitions.iter_shards(tmp_path))) == 1


def test_unrelated_permission_error_is_not_retried(tmp_path, monkeypatch):
    source, target = tmp_path / "source", tmp_path / "target"
    source.write_bytes(b"staged")
    target.write_bytes(b"old")
    calls = []
    def deny(*args):
        calls.append(args)
        raise PermissionError("ordinary ACL denial")
    with pytest.raises(PermissionError):
        files.publish_path(source, target, replace=deny)
    assert len(calls) == 1 and target.read_bytes() == b"old" and source.read_bytes() == b"staged"
