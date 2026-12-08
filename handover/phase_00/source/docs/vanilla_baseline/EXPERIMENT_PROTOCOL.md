# Experiment protocol

`configs/vanilla-smoke.json` runs two reward iterations with 256 transitions each, one training seed, two fixed validation cases, and CPU execution. The two rewards use identical SAC parameters. This run verifies operation only.

`configs/native-baseline.json` and `configs/vanilla-baseline.json` specify 500,000 transitions per seed, three matched learner seeds, 100 common development cases per seed and 50,000-step checkpoint cadence. The former uses the Native reward through the same recorded path. The latter is a proposed research comparison and requires authorized provider access. Neither configuration was executed in this task. The separate bounded `vanilla-real-llm.json` permits at most two requests using a small learner horizon and no repairs.

Freeze comparison criteria and reserve the independent final panel separately before a scientific run. After selection, an operator can call `python -m cardx.final_eval --run <frozen-run> --panel <private-panel.json> --out <separate-result.json>`. The panel supplies integer `seed`, `start_case` and `episodes`; the command checks seed disjointness and never writes into the discovery run. Qualification still requires adequate sample sizes and the matched comparison.
