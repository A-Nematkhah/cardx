# CARD-X Foundation v0.1 review package

The canonical report is [the Persian baseline audit](CARDX_Foundation_Baseline_Report_v0.1_FA.md).
The observed Native run is a 128-step smoke test. Review it as software evidence. The scientific baseline decision is NO-GO.

1. Follow [system architecture](SYSTEM_ARCHITECTURE.md), [data flow](DATA_FLOW.md) and [the execution walkthrough](EXECUTION_SEQUENCE.md).
2. Read [source inventory](SOURCE_FILE_GUIDE.md) and [provenance](COMPONENT_PROVENANCE.csv). The complete Git-tracked source tree is under [source/](source/README.md), with configuration and tests in their original relative locations.
3. Inspect the active entry points [CLI](source/src/cardx/cli.py#L9), [run](source/src/cardx/run.py#L64), [simulation](source/src/cardx/_vendor/crowd_sim/envs/crowd_sim_var_num.py#L366), [native reward](NATIVE_REWARD_SOURCE.py), [SAC](SAC_IMPLEMENTATION.md), [recording](source/src/cardx/recording.py#L7), [checkpoint](source/src/cardx/checkpoint.py#L174) and [evaluation](source/src/cardx/evaluation.py#L7).
4. Review [machine-readable evidence register](VERIFICATION_EVIDENCE_REGISTER.csv), [the fresh CLI trace](evidence/cli_smoke.json), [prior parity](evidence/parity.json), and [direct provenance comparisons](evidence/provenance_comparison.json). JSON checkpoint and shard manifests cite binary objects kept locally. [Excluded files](EXCLUDED_FILES.csv) identifies them. The package includes real JSONL transition examples.
5. Read [readiness](FUTURE_ARCHITECTURE_READINESS.md), [resource data](RESOURCE_MEASUREMENTS.csv) and [scientific limitations](SCIENTIFIC_BASELINE.md). Git metadata is in [the baseline record](git/BASELINE.txt).

For local reproduction, open `source/` as the project root and follow its installation instructions. Build native RVO2 with a compatible MSVC toolchain and Python 3.10, then install the project and run the test suite with a short temp path. The historical comparison harness additionally expects the original checkout and is optional. The active runtime needs no original checkout. All package links are relative. Manifest hashes describe extracted files, with the manifest itself evidenced by the verified ZIP checksum. The package was kept local.
