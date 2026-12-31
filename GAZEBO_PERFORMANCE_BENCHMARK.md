# Timing evidence

No new live benchmark or training. The following is a reanalysis of ~/arena_ws/cardx_environment/benchmarks/qualification-full-runs.csv and its underlying steps.csv and summary.json files. Run python3 -B src/cardx/g1_archive.py from the repository under WSL. Each row pools three successful 2,000-step zero-command G1 runs. Mean and inclusive p95 use recorded per-step latency. Throughput uses summed wall times. Three additional startup failures (0/1/15 people) were excluded from rates and reported by name. Fifteen successful summaries lack explicit lidar_required metadata.

| People | Steps/s | RTF | Mean ms | p95 ms |
|---:|---:|---:|---:|---:|
|0|77.869|7.787|12.83|15.90|
|1|36.929|3.693|27.06|34.40|
|5|34.064|3.406|29.34|36.95|
|10|31.718|3.172|31.51|39.43|
|15|29.996|3.000|33.32|41.47|
|20|30.041|3.004|33.27|39.06|

At the archived 15-person rate the simulator-only arithmetic is 0.463, 0.926, 2.778 and 9.260 hours for 50k, 100k, 300k and 1M interactions. One maximally promoted generation takes 450k own interactions (150k + 100k + 200k), plus one 10k prefix. This gives 4.260 hours, or 20.929 hours for five hypothetical generations sharing the prefix. Five exceeds the current one-to-three generation interface. These exclude resets, evaluation, reconstruction, new telemetry, computation, contention and failure. No defensible end-to-end ETA yet.

Actual host i7-11800H, RTX 3050 Laptop 4096 MiB. Windows reported 16,455,148 KiB visible, 7,616,496 KiB free at one sample. D free 221,177,778,176 bytes at a later sample. WSL configured 10 GiB, 8 processors, 4 GiB swap, 9947 MiB visible, 9374 MiB available on initial check. Bare GLX used llvmpipe. Sourcing G1 selected accelerated D3D12 NVIDIA. No host changes.

Next approved matrix must separate one-instance GUI/headless, ground truth and LiDAR conditions at 0/5/10/15/20. Current G1 benchmark wrapper permits LiDAR ablation only at zero. Record simulator-only, adapter and learner timings separately, including reset and ROS delays, idle clock drift, failures, CPU, GPU, peak RAM/VRAM, storage growth and memory slope. All are unmeasured for live CARD-X. Do not start the full G1 benchmark matrix under the proposed 20k cap.
