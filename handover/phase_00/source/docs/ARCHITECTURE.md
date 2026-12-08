# Foundation boundaries and provenance

| Concern | Implementation |
| --- | --- |
| Simulator | Selected MIT-licensed CrowdNav modules under `src/cardx/_vendor`, with internal imports qualified for independent installation. The native ORCA extension builds from the selected Python-RVO2 sources under `vendor/python-rvo2`. |
| Learner and reward | SB3 SAC MlpPolicy on CPU, the Gymnasium H10 adapter, and the validated numeric reward compiler. Replay is SB3's single-environment replay buffer. |
| Recording | Append-only numeric shards with content and lineage checks. The observer captures the pre-auto-reset successor and separates native reward, learner reward and movement. |
| Checkpoint | SB3 model/optimizer state, replay, monitor, vector state and RNGs. Reconstruct the live ORCA state by replaying the current episode prefix and compare its digest before restoring RNG and resuming. |
| Evaluation | Native validation on fresh seeded environments with learner RNG and training mode restored. Per-case outcomes include observation and initial physical-state hashes. |
| Scenarios and cost | Explicit seed reservations, wrap and overlap checks, and resource receipts per successful invocation. Receipts contain elapsed wall time, process CPU time and actual transitions. |

[PROVENANCE.json](../PROVENANCE.json) lists each reused source, reference commit and byte digest. The CARD++ working tree provided the research source at commit `3dc38509a2ffd752aa7d9ed98cc9193a4825c697`, with audited baseline `7738503cb4f8b2e01c2afb4fc446a00bb8cedf2b`. The original license and notices for CrowdNav and Python-RVO2 are included. The CARD++ root at that revision did not provide a repository-wide license. Its local porting in CARD-X does not confer a new redistribution license. RVO2 transpiler inputs came from the reference's local untracked dependency source. File hashes identify that input snapshot.

The runtime wheel has no source imports from CARD++ and does not run Git to establish checkpoint identity. The optional comparison harness reads the explicitly supplied reference checkout in a separate verification process, with bytecode output disabled. A normal install, train, resume and validation does not use that harness.

Exact continuation is checked for deterministic CPU execution with the installed package and native-extension fingerprints. Compatibility across dependency or compiler changes requires re-verification. Only locally trusted checkpoint bundles should be restored, because the model state includes pickle serialization.
