"""Strict namespace and budgets for the H15 physical qualification."""
from pathlib import Path
from time import time

from cardx.auth_seal import verify_authorization_digest
from cardx.environment_profile import H15
from cardx.h5.contracts import H5Error

SCOPE = "H15_SELF_CONTAINED_QUALIFICATION_ONLY"
NAME = "h15-self-contained-qualification"
TOTAL_LIMITS = {"committed_training": 10_000, "charged_training": 12_000,
                "development": 2_000, "reconstruction": 1_000}
INTEGRATION_LIMITS = {**TOTAL_LIMITS, "development": 3_000}


def verify_smoke_authorization(grant, root):
    root = Path(root).resolve()
    digest = verify_authorization_digest(grant)
    integration = grant.get("integration_smoke") is True
    expected = INTEGRATION_LIMITS if integration else TOTAL_LIMITS
    if (
        grant.get("scope") != SCOPE or not root.name.startswith(NAME)
        or grant.get("run_root") != str(root) or grant.get("environment_profile") != H15
        or grant.get("limits") != expected or grant.get("researcher_approved") is not True
        or grant.get("provider_calls") != 0 or grant.get("api_cost_usd") != 0
        or not grant["issued_epoch_seconds"] <= time() < grant["expires_epoch_seconds"]
        or grant["expires_epoch_seconds"] - grant["issued_epoch_seconds"] > (60 if integration else 45) * 60
    ):
        raise H5Error("H15 qualification authorization, limits or namespace mismatch")
    return digest


def development_episodes_for_child(authorization, default):
    if "h15_qualification_parent" not in authorization:
        return default
    from cardx.transitions import read_json

    root = Path(authorization["run_root"]).resolve().parent
    grant = read_json(root / "SMOKE_GRANT.json")
    digest = verify_smoke_authorization(grant, root)
    if (
        authorization["h15_qualification_parent"] != digest
        or authorization.get("execution_mode") != "LIVE_SMOKE"
        or authorization.get("policy") != "SHARED_THIN_3_SMOKE_V1"
        or authorization.get("independent_verification_authorized") is not False
        or authorization.get("donor", {}).get("smoke_authorization_sha256") != digest
    ):
        raise H5Error("H15 qualification child cannot use the smoke panel")
    return 1
