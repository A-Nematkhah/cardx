"""Synthetic protocol and local journal only. Never grant physical authority."""
from copy import deepcopy

import pytest

from cardx import g2_grant as g2
from cardx.resources import account_step, BudgetExceeded
from cardx.scenarios import canonical_digest


def test_envelope():
    cfg = g2.protocol()
    assert [v["interactions"] for v in cfg["phases"].values()] == [2000, 6000, 2000, 3000, 6000, 1000]
    assert sum(v["interactions"] for v in cfg["phases"].values()) == cfg["ceiling"] == 20000
    assert sum(v["updates"] for v in cfg["phases"].values()) == cfg["updates"] == 4050
    assert cfg["seconds"] == 10800 and cfg["requests"] == cfg["cost"] == 0
    assert cfg["target"]["horizon"] == 500 and cfg["engineering"]["horizon"] == 10
    assert cfg["stages"] == [[50, 3], [100, 2], [300, 1]]
    assert g2.PHASES["two_generations"][:2] == (256 + 450 * 2, (20 * 6 * 2 + 100) * 10)
    assert g2.PHASES["one_generation"][:2] == (256 + 450, (20 * 6 + 100) * 10)


def test_bindings_and_expiry():
    body = dict(runtime={"version": 1}, environment={"version": 2}, manifest=g2.protocol())
    doc = dict(body, hashes={key: canonical_digest(value) for key, value in body.items()})
    pin = canonical_digest(doc)
    g2.validate(doc, pin, doc, 20, 21)
    for field in body:
        other = deepcopy(doc)
        other[field]["version"] = "changed"
        with pytest.raises(PermissionError):
            g2.validate(doc, pin, other, 20, 21)
    for now in (19, 10820, 10821):
        with pytest.raises(PermissionError):
            g2.validate(doc, pin, doc, 20, now)
    with pytest.raises(PermissionError):
        g2.validate(doc, "0"*64, doc, 20, 21)
    stamp = dict(issued=20, expires=10820, request_sha256=pin, kind=g2.KIND)
    g2.check_clock(stamp, pin, 21)
    for row in (dict(stamp, expires=10821), dict(stamp, request_sha256="other"), dict(stamp, kind="A7")):
        with pytest.raises(PermissionError):
            g2.check_clock(row, pin, 21)


def test_exclusive_receipt(tmp_path):
    path = tmp_path/"token"
    g2.persist_once(path, {"test": 1})
    with pytest.raises(FileExistsError):
        g2.persist_once(path, {"test": 2})
    assert path.read_text() == '{"test": 1}'


@pytest.mark.parametrize("phase", g2.PHASES)
def test_reservation(tmp_path, phase):
    ledger = g2.ledger(tmp_path, phase, "offline")
    meta = dict(purpose=phase)
    role = next(k for k, n in ledger.limits.items() if n)
    with ledger.reserve(phase, maxima={role: 1}, metadata=meta, durable_progress=True) as attempt:
        account_step(role)
        attempt.mark_committed(**{role: 1})
    before = ledger.snapshot()
    assert before["attempted"][role] == before["committed"][role] == 1
    with pytest.raises(BudgetExceeded):
        with ledger.reserve("too-large", maxima=ledger.limits, metadata=meta):
            pytest.fail("Overspent")
    assert ledger.snapshot() == before


def test_closed_preflight():
    probe = dict(identity={"gazebo": "8.16.0"}, accelerated=True, native_human_collisions=[0, 0])
    errors = g2.blockers(probe, dict(margins={"available_ram": -1}))
    assert {"available_ram", "no_native_pedestrian_collision_surface"} <= set(errors)


def test_no_offline_dispatch():
    from cardx.g2_channel import Session
    with pytest.raises(PermissionError):
        Session(None, "train_probe")


def test_no_unreserved_use():
    from cardx.backends import make_environment
    with pytest.raises(PermissionError):
        make_environment("gazebo", transport=None)
