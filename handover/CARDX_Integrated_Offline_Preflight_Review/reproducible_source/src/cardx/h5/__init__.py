"""H5-v0.1 offline evidence-gated selective refinement (no live authority)."""

from cardx.h5.contracts import H5Error, H5_VERSION, DecisionCode
from cardx.h5.decision import DecisionReceipt, decide_refinement
from cardx.h5.feedback import FeedbackEvidence, LookSummary, build_look_summary
from cardx.h5.lineage import LineageReceipt, seal_lineage
from cardx.h5.patch import PatchOp, apply_typed_patch, selective_goal_add_allowed
from cardx.h5.transaction import RefinementTransaction, execute_operational_refinement_transaction

__all__ = [
    "H5Error",
    "H5_VERSION",
    "DecisionCode",
    "DecisionReceipt",
    "FeedbackEvidence",
    "LookSummary",
    "build_look_summary",
    "decide_refinement",
    "PatchOp",
    "apply_typed_patch",
    "selective_goal_add_allowed",
    "LineageReceipt",
    "seal_lineage",
    "RefinementTransaction",
    "execute_operational_refinement_transaction",
]
