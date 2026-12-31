"""G2 engineering envelope. No authorization is created by a request or preflight."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import shutil
import subprocess
from time import time, monotonic, sleep

from cardx.auth_seal import seal_authorization
from cardx.files import file_sha256
from cardx.gazebo import Jackal
from cardx.g2_memory import HostWindow, remaining_bytes
from cardx.integrated.architecture_a_worker import (
    DISK_FLOOR, START_DISK_FLOOR, DISK_LIMIT, RSS_LIMIT, RAM_FLOOR)
from cardx.integrated.baseline_physical import (
    runtime_identity, resource_margins, process_tree_rss_bytes, memory_bytes, PIN, validate_run_paths)
from cardx.integrated.external_llm_interface import load_json_strict, parse_json_strict
from cardx.resources import BudgetExceeded, BudgetJournal, _disk_bytes
from cardx.scenarios import canonical_digest
from cardx.transitions import writer_lock

REPO = Path(__file__).resolve().parents[2]
ROOT = Path(r"D:\CXG\eng01")
APPROVAL = PIN.with_name("G2_ENGINEERING_APPROVED_SHA256.txt")
KIND = "CARDX_G2_ENGINEERING_V1"
# Training, development, reconstruction/lifecycle and optimizer attempts.
PHASES = dict(contract=(0, 2000, 0, 0), benchmark=(0, 6000, 0, 0),
              independent=(1500, 500, 0, 1500), one_generation=(706, 2200, 94, 850),
              two_generations=(1156, 3400, 1444, 1700), recovery=(0, 0, 1000, 0))
DURATION = 10800


def scene_bindings():
    from cardx.g2_scene import scenes
    return {k: canonical_digest(v) for k, v in scenes().items()}


def protocol():
    phases = {}
    for phase, (train, dev, restore, updates) in PHASES.items():
        phases[phase] = dict(interactions=train+dev+restore, updates=updates,
                             limits=dict(train_probe=train, development=dev, reconstruction=restore))
    return dict(kind=KIND, root=str(ROOT), scene_bindings=scene_bindings(), phases=phases, phase_order=list(phases),
                ceiling=20000, seconds=DURATION, updates=4050, requests=0, cost=0, held_out=False,
                mannequin=dict(version="G2_BODY_V1", geometry="cylinder", radius="HumanSim",
                               length_m=1.66, z_center_m=.85, mass_kg=70., gravity=False),
                physics="gazebo-dart", instances=1, backend="Arena", method="Im", source="fixed",
                production=False, h3=False, schedule="thin3", slots=3, generations=[1, 2],
                stages=[[50, 3], [100, 2], [300, 1]], prefix=256, dev_cases=20, check_cases=100,
                target=Jackal().contract(), engineering=Jackal(horizon=10).contract(),
                populations=[0, 1, 5, 10, 15, 20],
                contract_matrix=[Jackal(count=n).contract() for n in (0, 1, 5, 10, 15, 20)],
                seeds=dict(contract=42, benchmark=60000, independent=10000, independent_eval=30000,
                           one_generation=[12000], two_generations=[15000, 18000],
                           dev=[32000, 34000], checks=[50000, 51000], recovery=70000),
                guards=dict(start_disk=START_DISK_FLOOR, runtime_disk=DISK_FLOOR,
                            disk_cap=DISK_LIMIT, rss_cap=RSS_LIMIT, ram_floor=RAM_FLOOR))


def environment():
    result = subprocess.run(
        ["wsl.exe", "-d", "Ubuntu-24.04", "--cd", str(REPO), "--", "bash", "-lc",
         "source ~/arena_ws/cardx_environment/scripts/setup_environment.sh >&2 && exec python -B g2/probe.py"],
        text=True, capture_output=True, check=True, timeout=90)
    return parse_json_strict(result.stdout)


def request(probe):
    manifest = protocol()
    runtime = runtime_identity()
    tools = {p.name: file_sha256(p) for p in (REPO/"g2").iterdir() if p.is_file()}
    env = dict(probe["identity"], instrumentation=tools, collisions=probe["native_human_collisions"])
    body = dict(manifest=manifest, runtime=runtime, environment=env)
    return dict(kind="REQUEST_ONLY_NOT_AUTHORIZATION", **body,
                hashes={k: canonical_digest(v) for k, v in body.items()})


def capacity(probe, setup=None, live=None, *, ram_floor=RAM_FLOOR):
    free = shutil.disk_usage(ROOT.anchor).free
    rss = process_tree_rss_bytes()
    available = memory_bytes()[0]
    if not available or not rss:
        raise BudgetExceeded("Missing host telemetry")
    # Aggregate G1 tree RSS is conservative: shared pages may appear in multiple processes.
    reference = probe["archived_max_tree_rss"]
    worker = (256 << 20) + 2 * 1500 * (1931+32)
    # Setup is already reflected in Windows available bytes. Never deduct it from
    # simulator-only RSS. Only actual in-flight simulator samples can replace forecast.
    if live is None:
        pending = reference
    else:
        available = min(available, live["last"])
        # Pair baseline and resident delta from the same simulator window.
        # A later drop in host availability may be from an unrelated process.
        pending = remaining_bytes(reference, max(0, live["baseline"]-live["last"]))
        if live["minimum"] < ram_floor:
            raise BudgetExceeded("Host RAM floor breached during Gazebo startup")
    extra = pending + worker
    projection = dict(projected_additional_ram_bytes=extra,
                      projected_disk_bytes=20000 * (10*16384 + 1963) + (256 << 20))
    margins = resource_margins(projection, available=available, rss=rss, free=free)
    margins["available_ram"] = available-ram_floor-extra
    # Process RSS remains a separate ceiling, even where pages are shared.
    margins["process_rss"] = RSS_LIMIT-rss-reference-worker
    return dict(host_available=available, windows_rss=rss, disk_free=free, wsl=probe["memory"],
                setup_window=setup, simulator_window=live, pending_simulator_bytes=pending,
                worker_reserve_bytes=worker, ram_floor_bytes=ram_floor,
                host_required_bytes=ram_floor+extra, forecast_source="G1_RSS_UNPAIRED" if live is None else "LIVE_HOST_DELTA",
                reference_tree_rss=probe["archived_max_tree_rss"], projection=projection, margins=margins)


def blockers(probe, resources, *, active=False):
    errors = [name for name, value in resources["margins"].items() if value < 0]
    if not probe["accelerated"]:
        errors.append("renderer")
    if probe["identity"]["gazebo"] != "8.16.0":
        errors.append("gazebo_version")
    if probe["native_human_collisions"] != [1]:
        errors.append("no_native_pedestrian_collision_surface")
    if not active and ROOT.exists():
        errors.append("run_root_already_used")
    return errors


def settled_capacity(probe, setup=None, *, ram_floor=RAM_FLOOR):
    """Allow transient probe pages to settle, then use the minimum of a fixed window."""
    # An idle WSL VM can exit during sampling and give back the RAM under test.
    with subprocess.Popen(["wsl.exe", "-d", "Ubuntu-24.04", "--", "cat"],
                          stdin=subprocess.PIPE, stdout=subprocess.DEVNULL) as keeper:
        sleep(10)
        with HostWindow() as stable:
            sleep(5)
        sample = stable.report()
        result = capacity(probe, setup=setup, ram_floor=ram_floor)
        if keeper.poll() is not None:
            raise BudgetExceeded("WSL exited during capacity measurement")
    result["settled_window"] = sample
    result["host_available"] = min(sample["minimum"], result["host_available"])
    result["margins"]["available_ram"] = result["host_available"] - result["host_required_bytes"]
    return result


def preflight():
    with HostWindow() as setup:
        probe = environment()
        document = request(probe)
    resources = settled_capacity(probe, setup=setup.report())
    problems = blockers(probe, resources)
    if not document["manifest"]["scene_bindings"]:
        problems.append("missing_independent_scene")
    pin = APPROVAL.is_file() and APPROVAL.read_text(encoding="ascii").strip() == canonical_digest(document)
    validate_run_paths(ROOT)
    return dict(request=document, request_sha256=canonical_digest(document), resources=resources,
                technical_blockers=problems, independent_pin_matches=pin,
                reserved_scope=os.environ.get("CARDX_EXECUTION_SCOPE") == "reserved",
                status="BLOCKED" if problems or not pin else "REVIEW_REQUIRED")


def validate(document, pinned_digest, current, issued, now):
    if (canonical_digest(document) != pinned_digest or canonical_digest(current) != pinned_digest
            or canonical_digest(document["manifest"]) != canonical_digest(protocol())):
        raise PermissionError("Unpinned or changed G2 request")
    for field in ("manifest", "environment", "runtime"):
        if canonical_digest(document[field]) != document["hashes"][field]:
            raise PermissionError("Changed G2 binding")
    if (type(issued) is not int or not issued <= now < issued + DURATION):
        raise PermissionError("G2 grant outside issuance window")


def persist_once(path, payload):
    with path.open("xb") as out:
        out.write(json.dumps(payload, sort_keys=True, allow_nan=False).encode())
        out.flush()
        os.fsync(out.fileno())


def issue(path):
    """Only the separately pinned request can be consumed. No pin-writing API."""
    if os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved" or not APPROVAL.is_file():
        raise PermissionError("G2 needs reserved scope and an independent request pin")
    validate_run_paths(ROOT)
    if ROOT.resolve() != ROOT or ROOT.drive.lower() != "d:":
        raise PermissionError("Unexpected physical root")
    check = preflight()
    if check["technical_blockers"] or not check["independent_pin_matches"]:
        raise PermissionError("G2 preflight failed")
    document = load_json_strict(path)
    pin = APPROVAL.read_text(encoding="ascii").strip()
    issued = int(time())
    validate(document, pin, check["request"], issued, time())
    grant = dict(kind=KIND, request_sha256=pin, issued=issued, expires=issued+DURATION)
    # Exclusive claim survives loss of the output directory. Failed publication needs review.
    claim = APPROVAL.with_name("G2-" + pin + ".consumed")
    persist_once(claim, grant)
    ROOT.mkdir(parents=True, exist_ok=False)
    persist_once(ROOT/"grant.json", grant)
    return grant


def check_clock(grant, pin, now, *, kind=KIND):
    start = grant.get("issued")
    if (type(start) is not int or not start <= now < start+DURATION
            or canonical_digest(grant) != canonical_digest(dict(
                kind=kind, request_sha256=pin, issued=start, expires=start+DURATION))):
        raise PermissionError("Invalid, future or expired G2 authorization")


def ledger(folder, phase, pin):
    return bounded_journal(folder, phase, pin, PHASES[phase])


def bounded_journal(folder, phase, pin, ceilings):
    train, dev, restore, updates = ceilings
    limits = dict(train_probe=train, development=dev, reconstruction=restore)
    binding = seal_authorization(dict(run_sha256=pin, phase=phase, interaction_limits=limits,
                                     replay_mode="LARES_POPULATION_V1",
                                     attempted_gradient_update_ceiling=updates))
    return BudgetJournal(folder, limits, sealed_authorization=binding)


@contextmanager
def reservation(phase):
    """Reserve the entire phase before any dispatch. No retry of ambiguous work."""
    if os.environ.get("CARDX_EXECUTION_SCOPE") != "reserved":
        raise PermissionError("Reserved G2 scope required")
    pin = APPROVAL.read_text(encoding="ascii").strip()
    probe = environment()
    grant = load_json_strict(ROOT/"grant.json")
    check_clock(grant, pin, time())
    document = request(probe)
    if (canonical_digest(document) != pin or ROOT.resolve() != ROOT
            or probe["native_human_collisions"] != [1]
            or grant != load_json_strict(APPROVAL.with_name("G2-" + pin + ".consumed"))):
        raise PermissionError("Changed G2 authority")
    if blockers(probe, settled_capacity(probe), active=True):
        raise BudgetExceeded("G2 phase startup capacity or runtime check failed")
    deadline = monotonic() + grant["expires"] - time()

    def guard():
        check_clock(grant, pin, time())
        avail = memory_bytes()[0]
        rss = process_tree_rss_bytes()
        if (monotonic() >= deadline or not avail or not rss or avail < RAM_FLOOR
                or rss + probe["archived_max_tree_rss"] >= RSS_LIMIT
                or shutil.disk_usage(ROOT).free < DISK_FLOOR or _disk_bytes(ROOT) >= DISK_LIMIT
                or APPROVAL.read_text(encoding="ascii").strip() != pin):
            raise BudgetExceeded("G2 runtime guard")

    if phase not in PHASES:
        raise ValueError("Unknown engineering phase")
    with writer_lock(ROOT):
        if (ROOT/"STOP").exists():
            raise BudgetExceeded("G2 stopped before dispatch")
        for earlier in list(PHASES)[:list(PHASES).index(phase)]:
            receipt = ROOT/earlier/"receipt.json"
            state = ledger(ROOT/earlier, earlier, pin).snapshot()
            row = state["settlements"].get(earlier, {})
            if (state["unknown_reserved"] or row.get("status") != "complete"
                    or row.get("receipt_sha256") != file_sha256(receipt)
                    or load_json_strict(receipt).get("passed") is not True):
                raise PermissionError("Unqualified earlier phase")
        folder = ROOT/phase
        folder.mkdir(exist_ok=False)
        journal = ledger(folder, phase, pin)
        with journal.reserve(phase, maxima=journal.limits, metadata=dict(purpose=phase, pin=pin),
                             runtime_guard=guard, durable_progress=True,
                             update_limit=PHASES[phase][-1] or None) as attempt:
            from cardx.g2_channel import _ACTIVE
            token = _ACTIVE.set((attempt, phase, document, probe))
            try:
                yield attempt
            finally:
                _ACTIVE.reset(token)
            guard()
            receipt = folder/"receipt.json"
            if (not receipt.is_file() or load_json_strict(receipt).get("passed") is not True
                    or attempt.update_iterations_started != attempt.update_iterations_completed
                    or attempt.update_iterations_started > PHASES[phase][-1]):
                raise BudgetExceeded("Missing G2 phase acceptance or incomplete update")
            attempt.receipt_sha256 = file_sha256(receipt)
