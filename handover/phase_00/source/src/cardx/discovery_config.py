"""Configuration and measured development feedback for the vanilla baseline."""
from dataclasses import dataclass
from statistics import fmean

from cardx.config import Config
from cardx.llm import Provider
from cardx.scenarios import CASE_SIZES, Reservation, check_isolation


@dataclass(frozen=True)
class Experiment:
    method: str
    iterations: int
    steps: int
    seeds: list
    validation_seed: int
    validation_start_case: int
    validation_episodes: int
    checkpoint_every: int
    shard_size: int
    threads: int
    collision_threshold: float
    max_repairs: int
    max_requests: int
    max_tokens: int
    max_train_steps: int
    max_eval_steps: int
    max_wall_seconds: int
    max_disk_bytes: int
    llm: Provider
    scenario_partition: str = "development"
    purpose: str = "smoke"

    def __post_init__(self):
        positive = (self.iterations, self.max_train_steps, self.max_eval_steps,
                    self.max_wall_seconds, self.max_disk_bytes)
        bounded = (self.max_repairs, self.max_requests, self.max_tokens)
        if any(type(v) is not int or v < 1 for v in positive) or any(type(v) is not int or v < 0 for v in bounded):
            raise ValueError("Invalid experiment budget")
        if not isinstance(self.seeds, list) or not self.seeds or any(type(seed) is not int for seed in self.seeds):
            raise ValueError("Expected an explicit list of integer training seeds")
        if len(set(self.seeds)) != len(self.seeds):
            raise ValueError("Training seeds must be unique")
        if self.method not in ("vanilla", "native") or (self.method == "native" and self.iterations != 1):
            raise ValueError("Native uses one candidate; vanilla uses the configured iteration count")
        if not 0 <= self.collision_threshold <= 1 or not 0 <= self.max_repairs <= 3:
            raise ValueError("Invalid selection threshold or repair budget")
        if self.scenario_partition != "development" or self.purpose not in ("smoke", "scientific"):
            raise ValueError("Discovery only accepts development scenarios")
        if self.steps <= 100:
            raise ValueError("SAC requires more than 100 steps to perform gradient updates")
        if self.purpose == "scientific" and self.checkpoint_every < 1000:
            raise ValueError("Choose a scientific checkpoint interval of at least 1000 transitions")
        count = self.iterations * len(self.seeds)
        if count * self.steps > self.max_train_steps or count * self.validation_episodes * 200 > self.max_eval_steps:
            raise ValueError("Planned training or evaluation exceeds its transition budget")
        for seed in self.seeds:
            self.learner(seed)
        for i, left in enumerate(self.seeds):
            for right in self.seeds[i + 1:]:
                check_isolation({
                    "train": [Reservation("train", left, 0, self.steps + 1, CASE_SIZES["train"])],
                    "development": [Reservation("train", right, 0, self.steps + 1, CASE_SIZES["train"])],
                })

    def learner(self, seed):
        return Config(seed, self.steps, self.checkpoint_every, self.shard_size, self.threads,
                      self.validation_seed, self.validation_episodes, self.validation_start_case)

    @classmethod
    def from_dict(cls, data):
        return cls(**{**data, "llm": Provider(**data["llm"])})


def selection(history, threshold):
    eligible = [row for row in history if row["status"] == "complete"
                and row["metrics"]["collision_rate"] <= threshold]
    best = min(eligible, key=lambda row: (-row["metrics"]["success_rate"], row["metrics"]["collision_rate"],
                                          row["metrics"]["timeout_rate"], row["candidate"]), default=None)
    return {"status": "SELECTED" if best else "NO_SELECTION", "candidate": best["candidate"] if best else None,
            "metrics": best["metrics"] if best else None, "collision_threshold": threshold,
            "rule": "development success desc, collision asc, timeout asc, candidate ID asc",
            "scientific_qualification": "not established by this development selection"}


def feedback(source, config, reports, updates):
    episodes = [row for report in reports for row in report["episodes"]]
    if not episodes:
        raise ValueError("Feedback needs recorded development episodes")
    metrics = {f"{field}_rate": fmean(row[field] for row in episodes)
               for field in ("success", "collision", "timeout")}
    fields = ("navigation_seconds", "path_efficiency", "normalized_goal_progress",
              "discomfort_seconds", "geometric_overlap_steps")
    for name in fields:
        values = [row[name] for row in episodes if row[name] is not None]
        metrics[f"mean_{name}"] = fmean(values) if values else None
    metrics["minimum_clearance_m"] = min(row["minimum_clearance_m"] for row in episodes)
    failure = next((row for row in episodes if row["collision"]), None)
    if failure is None:
        failure = next((row for row in episodes if not row["success"]), None)
    failure_case = None if failure is None else {key: failure[key] for key in (
        "effective_seed", "success", "collision", "timeout", "minimum_clearance_m",
        "geometric_overlap_steps", "normalized_goal_progress", "steps",
    )}
    return {"reward": source, "training_steps": config.steps, "training_seeds": len(config.seeds),
            "gradient_updates": updates, "episodes": len(episodes), "metrics": metrics, "failure_case": failure_case,
            "component_statistics": "unavailable"}
