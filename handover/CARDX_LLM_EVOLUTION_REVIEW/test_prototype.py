from copy import deepcopy
from pathlib import Path
import json

import numpy as np
import pytest

import prototype
from cardx.event_reward import events_from_archive_row
from cardx.integrated.external_llm_interface import parse_json_strict
from prototype import (
    ROLES, WitnessPanel, memory_from_development, prompt_for, validate_proposals,
)

RUN = Path(__file__).resolve().parents[2] / "runs/xai_three_generation_v1"


@pytest.fixture
def memory():
    return memory_from_development(RUN, 1)


def packet(memory):
    out={}
    for slot,role in ROLES.items():
        evidence=memory["parents"][role] or memory["parents"]["repair"]
        parent=memory["observations"][evidence]["spec_digest"] if role!="exploration" else None
        if parent:
            spec=deepcopy(memory["specs"][parent])
            spec["components"][0]["params"]["margin_m"] += .04
        else:
            spec={"schema_version":"h4_modular_v1","components":[
                {"component":"clearance_linear@1","params":{"margin_m":.35,"floor_m":-.2},"weight":1.1}]}
        out[slot]={"role":role,"action":"propose","parent_digest":parent,"evidence_ids":[evidence],
                   "hypothesis":{"metric":"unsafe_episodes","direction":"decrease"},"reward_spec":spec}
    return out


def test_actual_development_only_and_exact_failed_slot(memory):
    repair=memory["observations"][memory["parents"]["repair"]]
    assert repair["candidate_id"]=="gen1_slot_1" and repair["metrics"]["unsafe"]==17
    memory2=memory_from_development(RUN,2)
    assert memory2["observations"][memory2["parents"]["repair"]]["metrics"]["unsafe"]==19
    assert len(memory["observations"])==6 and len(memory2["observations"])==12
    prompt=prompt_for(3,memory2)
    packet_json=parse_json_strict(prompt.rsplit("\n",1)[1])
    assert len(packet_json["curves"])==12 and "gen3_slot_0" not in prompt
    assert not any(term in prompt for term in ("verification_clean","verification_episodes","final_held_out"))
    assert "-verify-" not in prompt and "settled_dispatch_order" not in prompt
    assert packet_json["parents"]["repair"]["focused_development_diagnosis"]["collision"]>0
    assert packet_json["unavailable"]["term_activation"] is None


def test_h4_and_lineage_preserved(memory):
    results=validate_proposals(memory,packet(memory))
    assert {row["status"] for row in results.values()}=={"ACCEPT_PROTOTYPE"}
    assert results["slot_1"]["changes"][0]["component"]=="clearance_quadratic@1"
    assert len(results["slot_1"]["changes"])==1
    assert set(results["slot_0"]["functional_comparisons"].values())=={"UNAVAILABLE_NO_DEVELOPMENT_TRANSITIONS"}


@pytest.mark.parametrize(("mutation","verdict"),[
    ("duplicate","REJECT_EXACT_OR_COSMETIC_DUPLICATE"),
    ("reordered","REJECT_EXACT_OR_COSMETIC_DUPLICATE"),
    ("nonfinite","REJECT_H4"),
    ("overbound","REJECT_H4"),
    ("wrong_parent","REJECT_LINEAGE"),
    ("verification","REJECT_EVIDENCE"),
    ("wrong_hypothesis","REJECT_HYPOTHESIS"),
    ("two_edits","REJECT_REPAIR_NOT_SINGLE_COMPONENT"),
])
def test_fail_closed(memory,mutation,verdict):
    q=packet(memory)
    slot=q["slot_1"]
    if mutation in ("duplicate","reordered"):
        slot["reward_spec"]=deepcopy(memory["specs"][slot["parent_digest"]])
        if mutation=="reordered":
            slot["reward_spec"]["components"].reverse()
    elif mutation in ("nonfinite","overbound"):
        slot["reward_spec"]["components"][0]["weight"]=float("nan") if mutation=="nonfinite" else 500
    elif mutation=="wrong_parent":
        slot["parent_digest"]=q["slot_0"]["parent_digest"]
    elif mutation=="verification":
        slot["evidence_ids"]=["gen1_verification@300000"]
    elif mutation=="wrong_hypothesis":
        slot["hypothesis"]={"metric":"clean_success","direction":"increase"}
    else:
        slot["reward_spec"]["components"][1]["weight"]+=.01
    assert validate_proposals(memory,q)["slot_1"]["status"]==verdict


def test_replication_must_be_named_in_external_permissions(memory):
    q=packet(memory)
    r=q["slot_0"]
    r["action"]="replicate"
    r["reward_spec"]=memory["specs"][r["parent_digest"]]
    assert validate_proposals(memory,q)["slot_0"]["status"]=="REJECT_REPLICATION_NOT_PRESPECIFIED"
    assert validate_proposals(memory,q,replication_permissions={"slot_0":r["parent_digest"]})["slot_0"]["status"]=="ACCEPT_INTENTIONAL_REPLICATION"


def test_abstention_and_invalid_envelope(memory):
    q=packet(memory)
    q["slot_1"]={"role":"repair","action":"abstain","reason":"Missing causal mechanism evidence"}
    assert validate_proposals(memory,q)["slot_1"]["status"]=="ABSTAINED"
    with pytest.raises(ValueError):
        validate_proposals(memory,{**q,"slot_3":{}})
    with pytest.raises(ValueError):
        validate_proposals(memory,'{"slot_0":{},"slot_0":{}}')


def test_functional_alias_detected_on_synthetic_witness(memory):
    q=packet(memory)
    r=q["slot_0"]
    r["reward_spec"]=deepcopy(memory["specs"][r["parent_digest"]])
    r["reward_spec"]["components"][0]["weight"]+=1e-5
    pre=np.zeros(116,dtype=np.float32)
    post=pre.copy()
    pre[4]=post[4]=2
    post[0]=.08
    action=np.zeros(2,dtype=np.float32)
    rows=[]
    for i in range(25):
        events=events_from_archive_row(success=False,native_collision=False,geometric_overlap=False,timeout=False,
                                        terminated=False,truncated=False,minimum_clearance=.05+i*.02)
        rows.append((pre,action,post,events))
    panel=WitnessPanel("synthetic_fixture","fixture",tuple(rows))
    assert validate_proposals(memory,q,panel=panel)["slot_0"]["status"]=="REJECT_FUNCTIONAL_NEAR_DUPLICATE"
    with pytest.raises(ValueError,match="development"):
        validate_proposals(memory,q,panel=WitnessPanel("verification","forbidden",tuple(rows)))


def test_future_or_invalid_cutoffs(memory):
    with pytest.raises(ValueError):
        prompt_for(3,memory)
    with pytest.raises(ValueError):
        memory_from_development(RUN,4)


def test_reject_tampered_development_receipt(monkeypatch):
    real_read=prototype.read
    def tampered(path):
        body=real_read(path)
        if path.name.startswith("g1-eval-1-"):
            body["executable_sha256"]="0"*64
        return body
    monkeypatch.setattr(prototype,"read",tampered)
    with pytest.raises(ValueError,match="bound development"):
        memory_from_development(RUN,1)


def test_exploitation_edit_budget(memory):
    q=packet(memory)
    terms=q["slot_0"]["reward_spec"]["components"]
    for term in terms:
        term["weight"]-=.01
    assert validate_proposals(memory,q)["slot_0"]["status"]=="REJECT_EXPLOITATION_EDIT_BUDGET"
