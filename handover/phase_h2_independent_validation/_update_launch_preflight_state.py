import json
import shutil
from datetime import datetime
from pathlib import Path

p = Path("research/master_plan/PROJECT_STATE.json")
d = json.loads(p.read_text(encoding="utf-8"))
d["updated_at"] = datetime.now().astimezone().isoformat()
d["phase_status"] = "WAIT_AT_H2_INDEPENDENT_VALIDATION_LAUNCH_AUTHORIZATION"
d["next_action"] = "WAIT_AT_H2_INDEPENDENT_VALIDATION_LAUNCH_AUTHORIZATION"
acc = d.setdefault("acceptance", {})
acc["INDEPENDENT_REWARD_ADAPTERS"] = "PASS"
acc["REWARD_FACTUAL_FEATURE_COMPATIBILITY"] = "PASS"
acc["ONLINE_OFFLINE_REWARD_PARITY"] = "PASS"
acc["ADAPTED_REWARD_DIVERSITY"] = "DIAGNOSTICS_COMPLETE"
acc["H2_RUNTIME_REWARD_ADMISSION"] = "PASS"
acc["AUTHORIZATION_ENFORCEMENT_INTEGRATION"] = "PASS"
acc["RESOURCE_PROPOSAL_COMPLETENESS"] = "COMPLETE"
acc["INDEPENDENT_VALIDATION_PROTOCOL_READINESS"] = "READY_PENDING_RESEARCHER_AUTHORIZATION"
acc["INDEPENDENT_VALIDATION_LAUNCH_READINESS"] = "READY_FOR_RESEARCHER_AUTHORIZATION"
acc["H2_SCIENTIFIC_STATUS"] = "RESEARCH_CANDIDATE_NOT_QUALIFIED"
acc["BLOCKED_EVENT_AWARE_ADAPTER_REQUIRED"] = "CLEARED"
d["report"] = "handover/CARDX_H2_Independent_Validation_Launch_Preflight.zip"
blockers = d.get("blockers") or []
d["blockers"] = [b for b in blockers if "EVENT_AWARE_ADAPTER" not in str(b).upper()]
free_gib = shutil.disk_usage("D:/").free / (1 << 30)
note = (
    "Independent validation launch preflight PASS (40 offline tests); "
    f"free disk now {free_gib:.1f} GiB — seal EXACT_PROPOSED ceilings before train"
)
notes = d.setdefault("notes", [])
if isinstance(notes, list) and note not in notes:
    notes.append(note)
p.write_text(json.dumps(d, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print("state", d["phase_status"], "disk", free_gib)
