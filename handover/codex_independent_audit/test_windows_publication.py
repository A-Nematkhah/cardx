import errno
from pathlib import Path

import pytest

from cardx import files


@pytest.mark.parametrize("permanent", [False, True])
def test_windows_replace_retries_transient_denial_preserving_previous(tmp_path, monkeypatch, permanent):
    dest = tmp_path / "manifest.json"
    dest.write_bytes(b"previous")
    replace = files.os.replace
    calls = []

    def blocked(source, target):
        assert Path(target).read_bytes() == b"previous"
        assert Path(source).read_bytes() == b"new"
        calls.append(source)
        if permanent or len(calls) == 1:
            denial = PermissionError(errno.EACCES, "file sharing conflict")
            denial.winerror = 5
            raise denial
        replace(source, target)

    monkeypatch.setattr(files.os, "replace", blocked)
    if permanent:
        with pytest.raises(PermissionError):
            files.atomic_write_bytes(dest, b"new")
        assert dest.read_bytes() == b"previous"
        assert 1 < len(calls) <= 6
    else:
        files.atomic_write_bytes(dest, b"new")
        assert dest.read_bytes() == b"new" and len(calls) == 2
    assert list(tmp_path.iterdir()) == [dest]
