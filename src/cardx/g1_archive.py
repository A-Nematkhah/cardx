"""Summarize historical G1 CSVs without opening ROS or launching a simulator."""
import csv
import json
from pathlib import Path
from statistics import mean, quantiles


def audit(folder):
    root = folder.resolve()
    groups = {}
    failed = []
    with (root / "qualification-full-runs.csv").open() as stream:
        records = list(csv.DictReader(stream))
    for record in records:
        path = (root / Path(record["run_path"]).name).resolve()
        if path.parent != root:
            raise ValueError("Unexpected archive path")
        if int(record["exit_code"]):
            failed.append(path.name)
            continue
        with (path / "steps.csv").open() as stream:
            rows = [r for r in csv.DictReader(stream) if r["measured"] == "True"]
        summary = json.loads((path / "summary.json").read_text())
        if (len(rows) != 2000 or summary["completed"] != len(rows) or summary["failed_steps"]
                or summary["agents"] != int(record["agent_count"]) or summary.get("lidar_required") is False
                or any(int(r["clock_delta_ns"]) != 100000000 or r["stale_streams"]
                       or abs(float(r["service_advanced_s"]) - .1) > 1e-6 for r in rows)):
            raise ValueError(f"Incomplete or stale archive: {path.name}")
        groups.setdefault(summary["agents"], []).append((summary, rows))
    print("Failed runs:", failed)
    print("Missing LiDAR metadata:", sum("lidar_required" not in s for g in groups.values() for s, _ in g))
    for count, trials in sorted(groups.items()):
        times = [float(r["latency_s"])*1000 for _, rows in trials for r in rows]
        seconds = sum(s["wall_s"] for s, _ in trials)
        rate = len(times) / seconds
        print(count, len(times), f"{rate:.3f} steps/s, RTF {rate*.1:.3f}, mean {mean(times):.2f} ms,"
              f" p95 {quantiles(times, n=100, method='inclusive')[94]:.2f} ms")
        if count == 15:
            print("Simulator-only hours, no learning or resets:",
                  [round(n/rate/3600, 3) for n in (50000, 100000, 300000, 1000000, 460000, 2260000)])


if __name__ == "__main__":
    audit(Path.home() / "arena_ws/cardx_environment/benchmarks")
