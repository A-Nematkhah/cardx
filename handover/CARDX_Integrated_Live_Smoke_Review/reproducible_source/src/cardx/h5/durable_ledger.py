"""Durable H5 refinement transaction ledger — cross-process duplicate prevention."""
from __future__ import annotations

import json
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping

from cardx.h5.contracts import H5Error
from cardx.transitions import read_json, write_json, writer_lock


class DurableRefinementLedger:
    """Persists completed/in-flight refinement transactions under the execution owner root."""

    def __init__(self, root: Path | str):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.path = self.root / "h5_refinement_transactions.jsonl"
        self.index_path = self.root / "h5_refinement_index.json"

    def _load_index(self) -> dict[str, Any]:
        if not self.index_path.is_file():
            return {"reviews": {}, "evidence_bindings": {}}
        return read_json(self.index_path)

    def _save_index(self, index: Mapping[str, Any]) -> None:
        write_json(self.index_path, dict(index))

    def get(self, review_id: str) -> dict[str, Any] | None:
        with writer_lock(self.root):
            return dict(self._load_index().get("reviews", {}).get(review_id) or {}) or None

    def begin(
        self,
        *,
        review_id: str,
        review_boundary_id: str,
        evidence_digest_a: str,
        evidence_digest_b: str,
        generation_id: str,
        candidate_slot: str,
        parent_spec_sha256: str,
    ) -> dict[str, Any]:
        """Claim a review boundary. Rejects duplicates, evidence reuse, and review-id swaps."""
        if not review_id:
            raise H5Error("review_id required")
        if review_id != review_boundary_id:
            raise H5Error("review_id must equal verified review_boundary_id")
        evidence_key = f"{evidence_digest_a}:{evidence_digest_b}"
        with writer_lock(self.root):
            index = self._load_index()
            reviews = dict(index.get("reviews") or {})
            bindings = dict(index.get("evidence_bindings") or {})
            existing = reviews.get(review_id)
            if existing is not None:
                if existing.get("status") == "completed":
                    raise H5Error("at most one successful refinement transaction per review boundary")
                if existing.get("status") == "in_flight":
                    # Idempotent resume of the same claim.
                    if (
                        existing.get("evidence_digest_a") == evidence_digest_a
                        and existing.get("evidence_digest_b") == evidence_digest_b
                        and existing.get("generation_id") == generation_id
                        and existing.get("candidate_slot") == candidate_slot
                        and existing.get("parent_spec_sha256") == parent_spec_sha256
                    ):
                        return dict(existing)
                    raise H5Error("interrupted refinement claim inconsistent with resume request")
                raise H5Error(f"unexpected refinement ledger status: {existing.get('status')}")
            bound = bindings.get(evidence_key)
            if bound is not None and bound != review_id:
                raise H5Error("evidence pair already bound to a different review_id")
            # Reject changing review_id to reuse the same evidence under a new id.
            for prior_id, prior in reviews.items():
                if prior_id == review_id:
                    continue
                if (
                    prior.get("evidence_digest_a") == evidence_digest_a
                    and prior.get("evidence_digest_b") == evidence_digest_b
                ):
                    raise H5Error("cannot change review_id to reuse the same evidence")
            claim = {
                "review_id": review_id,
                "review_boundary_id": review_boundary_id,
                "evidence_digest_a": evidence_digest_a,
                "evidence_digest_b": evidence_digest_b,
                "generation_id": generation_id,
                "candidate_slot": candidate_slot,
                "parent_spec_sha256": parent_spec_sha256,
                "status": "in_flight",
                "transaction_digest": None,
            }
            reviews[review_id] = claim
            bindings[evidence_key] = review_id
            index["reviews"] = reviews
            index["evidence_bindings"] = bindings
            self._save_index(index)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"event": "begin", **claim}, sort_keys=True) + "\n")
            return dict(claim)

    def complete(self, *, review_id: str, transaction_digest: str, payload: Mapping[str, Any]) -> None:
        with writer_lock(self.root):
            index = self._load_index()
            reviews = dict(index.get("reviews") or {})
            row = reviews.get(review_id)
            if row is None:
                raise H5Error("cannot complete unknown refinement claim")
            if row.get("status") == "completed":
                if row.get("transaction_digest") == transaction_digest:
                    return  # idempotent
                raise H5Error("review already completed with different transaction")
            if row.get("status") != "in_flight":
                raise H5Error("refinement claim not in_flight")
            row = dict(row)
            row["status"] = "completed"
            row["transaction_digest"] = transaction_digest
            row["payload_digest"] = sha256(
                json.dumps(dict(payload), sort_keys=True, separators=(",", ":")).encode("utf-8")
            ).hexdigest()
            reviews[review_id] = row
            index["reviews"] = reviews
            self._save_index(index)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(
                    json.dumps({"event": "complete", "review_id": review_id, **row}, sort_keys=True) + "\n"
                )

    def abort_in_flight(self, review_id: str, *, reason: str) -> None:
        with writer_lock(self.root):
            index = self._load_index()
            reviews = dict(index.get("reviews") or {})
            row = reviews.get(review_id)
            if row is None or row.get("status") != "in_flight":
                return
            row = dict(row)
            row["status"] = "aborted"
            row["abort_reason"] = reason
            reviews[review_id] = row
            # Keep evidence binding to prevent reuse after abort of a started claim.
            index["reviews"] = reviews
            self._save_index(index)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"event": "abort", **row}, sort_keys=True) + "\n")
