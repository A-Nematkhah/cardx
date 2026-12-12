import json
import os
import subprocess
import sys

import pytest

from cardx.resources import BudgetJournal


@pytest.mark.skipif(os.name != "nt", reason="Windows handle lifecycle")
def test_owner_exclusion_and_exited_handle(tmp_path):
    from scripts.detached_launch import process_alive, claim_owner
    owner = tmp_path / "owner.json"
    claim_owner(owner)
    with pytest.raises(SystemExit):
        claim_owner(owner)
    with subprocess.Popen([sys.executable, "-c", "input()"], stdin=subprocess.PIPE) as child:
        assert process_alive(child.pid)
        child.communicate(b"done\n", timeout=10)
        assert child.returncode == 0
        assert not process_alive(child.pid)
        owner.write_text(json.dumps({"pid": child.pid}))
        claim_owner(owner)
        assert json.loads(owner.read_text())["pid"] == os.getpid()


def test_fractional_commit_rejected(tmp_path):
    ledger = BudgetJournal(tmp_path, {"train_probe": 1})
    with ledger.reserve("fault", maxima={"train_probe": 1}, metadata={}) as attempt:
        attempt.used["train_probe"] = 1
    rows = [json.loads(line) for line in ledger.path.read_text().splitlines()]
    rows[1]["committed"]["train_probe"] = 0.5
    ledger.path.write_text("".join(json.dumps(row) + "\n" for row in rows))
    with pytest.raises(ValueError, match="budget"):
        ledger.snapshot()


@pytest.mark.parametrize("source,mode,rid", [
    (None, "numeric", None), ("bad", "native", None), (None, "native", "bad"),
    (None, "unknown", None), ("bad", "event_aware_v1", None),
])
def test_reward_selection_fails_closed(source, mode, rid):
    from cardx.run import _resolve_reward
    with pytest.raises(ValueError):
        _resolve_reward(source, mode, rid)


def test_hot_relabel_preserves_values_and_counts(monkeypatch):
    import numpy as np
    from test_post_audit_shared import _bank
    from cardx.experience.relabel import RelabelCache, event_aware_reference_spec
    bank = _bank(np.zeros((1, 116), np.float32), True)
    cache = RelabelCache(event_aware_reference_spec())
    indices = np.array([0, 0])
    expected = cache.label_batch(bank, indices)
    monkeypatch.setattr(type(bank), "canonical_events", lambda *_: pytest.fail("recomputed cached events"))
    np.testing.assert_array_equal(cache.label_batch(bank, indices), expected)
    assert (cache.hits, cache.misses) == (3, 1)
