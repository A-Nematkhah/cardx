"""Multi-generation schedule using the shared population worker."""

from cardx.integrated import providers
from cardx.integrated.architecture_a import PREFIX, SLOTS, admission, incumbent, profile
from cardx.integrated.architecture_a_feedback import message, reflection
from cardx.integrated.architecture_a_physical import engineering_plan
from cardx.integrated.architecture_a_protocol import random_batch
from cardx.integrated.architecture_a_worker import plan as stage_plan
from cardx.integrated.external_llm_interface import parse_json_strict
from cardx.integrated.literature_fixture import fixed_response
from cardx.integrated.population_pipeline import development_spec
from cardx.scenarios import canonical_digest

VERSION = "A7_SEARCH_PIPELINE_V1"
ZERO = dict(train_probe=0, development=0, reconstruction=0)
PREFIX_ROWS = 256


def search_config(
    *, block=5, method="Pm", source="fixed", seed=0, batches=None, schedule="thin3", generations=3
):
    manifest = dict(
        version=VERSION, mode="offline", block=block, method=method, source=source, seed=seed, batches=batches
    )
    manifest.update(schedule=schedule, generations=generations)
    cfg, proposals_ = inputs(manifest)
    counts = [count for _, count in cfg["stages"]]
    slots = len(proposals_) * sum(counts)
    manifest["limits"] = dict(
        train_probe=PREFIX_ROWS + slots,
        development=(slots * cfg["development"] + cfg["verification"]) * 200,
        reconstruction=len(proposals_) * sum(i * count for i, count in enumerate(counts)),
    )
    return manifest


def inputs(manifest):
    allowed = {
        "version",
        "mode",
        "block",
        "method",
        "source",
        "seed",
        "batches",
        "schedule",
        "generations",
        "limits",
        "updates",
        "fixture_backend",
    }
    if set(manifest) - allowed:
        raise ValueError("Unexpected search fields; credentials belong in the environment")
    if "fixture_backend" in manifest:
        from cardx.gazebo_fixture import IDENTITY
        if (manifest["fixture_backend"] != IDENTITY or manifest["mode"] != "offline"
                or manifest["source"] != "fixed" or manifest.get("schedule") != "thin3"
                or manifest.get("generations") not in (1, 2)):
            raise ValueError("Jackal fixture requires offline fixed Thin3 with one or two generations")
    method, source, seed = (manifest[k] for k in ("method", "source", "seed"))
    batches = manifest.get("batches")
    schedule, count = manifest.get("schedule", "thin3"), manifest.get("generations", 3)
    if (
        method not in ("Im", "Pm")
        or source not in ("fixed", "random", "recorded", "manual", "http")
        or type(seed) is not int
        or seed < 0
        or schedule not in ("full", "thin3")
        or type(count) is not int
        or not 1 <= count <= 3
        or (source == "recorded" and (not isinstance(batches, list) or len(batches) != count))
        or (source != "recorded" and batches is not None)
    ):
        raise ValueError("Invalid offline search source or population method")
    if source in ("fixed", "manual", "http"):
        batches = [None] * count  # Resolve only after the preceding selection has settled.
    elif source == "random":
        batches = [random_batch(seed, generation=i + 1) for i in range(count)]
    return profile(method, schedule, manifest["block"]), batches


def proposal_receipt(spec, root=None, key=None, backend=None):
    """Resolve a proposal once, inside the journal reservation."""
    request = spec["request"]
    source = request["source"]
    external = source in ("manual", "http")
    raw = providers.response(root, key, request, backend) if external else None
    try:
        if external:
            batch = parse_json_strict(raw)
        else:
            batch = fixed_response(request["prompt"]) if source == "fixed" else spec["batch"]
        checks = admission(spec["profile"], batch)
        batch_digest = canonical_digest(batch)
    except (ValueError, TypeError, OverflowError, RecursionError):
        if not external:
            raise
        checks = dict(accepted=False, reason="Invalid strict JSON or reward schema")
        batch_digest = None
    return dict(
        **request,
        batch=batch if checks["accepted"] else None,
        batch_sha256=batch_digest,
        prompt_sha256=providers.digest(request["prompt"]),
        response_sha256=providers.digest(raw) if external else batch_digest,
        accepted=checks["accepted"],
        reason=checks.get("reason"),
        api_calls=int(source == "http"),
    )


def schedule(manifest, inputs_, receipts):
    physical = manifest["mode"] == "physical"
    fixture = manifest.get("fixture_backend")
    warmup = PREFIX if physical else PREFIX_ROWS
    cfg, batches = inputs_
    block, method = cfg["block_id"], cfg["method"]
    prefix = f"b{block}-search-prefix"
    ages = [age for age, _ in cfg["stages"]]
    history, best = [], None
    status = "COMPLETE"
    rejected = []
    for generation, batch in enumerate(batches, 1):
        reason = None
        attempts = 3 if manifest["source"] in ("manual", "http") else 1
        for attempt in range(1, attempts + 1):
            prepare = f"g{generation}-proposal" + (f"-{attempt}" if attempt > 1 else "")
            request = dict(
                generation=generation,
                source=manifest["source"],
                attempt=attempt,
                prompt=message(cfg, history, rejection=reason, jackal_fixture=bool(fixture)),
                parent_selection_sha256=canonical_digest(receipts[f"g{generation - 1}-selection"])
                if history
                else None,
            )
            yield (
                prepare,
                dict(kind="search-proposal", maxima=ZERO, request=request, profile=cfg, batch=batch),
            )
            receipt = receipts[prepare]
            if receipt["accepted"]:
                break
            reason = receipt["reason"]
        if not receipt["accepted"]:
            if cfg["schedule"] != "thin3":
                status = "REJECTED"
                break
            rejected.append(generation)
            feedback = dict(
                generation=generation, slots={}, reason=receipt["reason"], reference_status="rejected"
            )
            decision = dict(action="ABSTAIN", reason="REJECTED", selected=None, active_next=[])
            finish = f"g{generation}-selection"
            yield (
                finish,
                dict(
                    kind="search-record",
                    maxima=ZERO,
                    record=dict(feedback=feedback, incumbent=best, decision=decision),
                ),
            )
            history.append(receipts[finish]["feedback"])
            continue
        batch = receipt["batch"]
        if canonical_digest(batch) != receipt["batch_sha256"]:
            raise ValueError("Proposal batch changed")
        plan = (
            stage_plan(cfg, batch)
            if physical
            else engineering_plan(profile(method, "short", block), batch, [1, len(ages)], PREFIX_ROWS)
        )
        if fixture:
            # Two more float64 columns in both state arrays than the H10 planning template.
            from cardx.integrated.architecture_a_worker import ROW_BYTES
            plan = dict(plan, fixture_backend=fixture,
                        replay_allocation=plan["replay_allocation"] // ROW_BYTES * (ROW_BYTES + 32),
                        payloads=[v // ROW_BYTES * (ROW_BYTES + 32) for v in plan["payloads"]])
        if prefix not in receipts:
            yield (
                prefix,
                dict(
                    artifact="prefix.npy",
                    plan=plan
                    if physical or fixture
                    else engineering_plan(profile("Pm", "short", block), batch, [1, len(ages)], PREFIX_ROWS),
                    maxima=dict(ZERO, train_probe=warmup),
                ),
            )
        parent, active, looks = None, list(SLOTS), []
        for stage, logical_age in enumerate(ages):
            age = logical_age if physical else stage + 1
            prior = (ages[stage - 1] if stage else 0) if physical else stage
            steps = len(active) * (age - prior)
            key = f"g{generation}-{method}-{age}-train"
            yield (
                key,
                dict(
                    artifact="replay.pkl",
                    plan=plan,
                    arm=method,
                    age=age,
                    prior=prior,
                    generation=generation,
                    active=active,
                    parent=parent,
                    prefix=prefix,
                    updates=len(active) * steps,
                    maxima=dict(ZERO, train_probe=steps, reconstruction=len(active) * min(prior, 200)),
                ),
            )
            look = f"g{generation}-{logical_age}-development"
            development = development_spec(key, cfg, logical_age, active, stage=stage)
            if fixture:
                development.update(fixture_backend=fixture, triplet=batch)
                development["panel"] = dict(environment=fixture, development_seed=87000,
                                            episodes=cfg["development"], horizon=2)
                development["maxima"]["development"] = len(active) * cfg["development"] * 2
            yield look, development
            evidence = receipts[look]
            looks.append(evidence)
            active = evidence["decision"]["active_next"]
            parent = key
            if not active:
                break
        decision = evidence["decision"]
        feedback = reflection(generation, batch, looks, ages)
        best = incumbent(best, feedback, decision, evidence["panel_identity"], canonical_digest(evidence))
        if decision["action"] == "LOCK" and best["generation"] == generation:
            best = {**best, "checkpoint": parent, "checkpoint_sha256": receipts[parent]["sha256"]}
            if physical:
                member = receipts[parent]["members"][best["slot"]]
                best.update(
                    checkpoint_sha256=member["checkpoint_digest"],
                    checkpoint_directory=member["checkpoint_directory"],
                    replay_sha256=receipts[parent]["sha256"],
                )
        finish = f"g{generation}-selection"
        yield (
            finish,
            dict(
                kind="search-record",
                maxima=ZERO,
                record=dict(feedback=feedback, incumbent=best, decision=decision),
            ),
        )
        history.append(receipts[finish]["feedback"])
        if decision["action"] == "HARM_STOP":
            status = "HARM_STOP"
            break
    if len(rejected) == len(batches):
        status = "REJECTED"
    selected = best if status == "COMPLETE" else None
    yield (
        "search-lock",
        dict(
            kind="search-record",
            maxima=ZERO,
            record=dict(
                status=status,
                generations=generation,
                rejected_generations=rejected,
                incumbent=best,
                selection=selected,
                outcome=("LOCK" if selected else "ABSTAIN") if status == "COMPLETE" else "INCOMPLETE",
            ),
        ),
    )

    if selected is not None:
        lock = receipts["search-lock"]
        if lock["outcome"] != "LOCK" or lock["selection"] != selected:
            raise ValueError("Finalist differs from settled search lock")
        episodes = cfg["verification"]
        yield (
            "verification",
            dict(
                kind="verification",
                lock_sha256=canonical_digest(lock),
                seed=verification_seed(cfg, selected["generation"]) if physical else None,
                environment=fixture or cfg["environment"],
                episodes=episodes,
                horizon=2 if fixture else 200,
                maxima=dict(ZERO, development=episodes * (2 if fixture else 200)),
            ),
        )


def verification_seed(cfg, generation):
    return cfg["seeds"]["registry"][str(generation)]["verification_seed"]
