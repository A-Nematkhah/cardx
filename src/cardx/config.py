"""Configuration for fixed-horizon H10 SAC and separate development validation."""
from dataclasses import asdict, dataclass
import json

from cardx.scenarios import CASE_SIZES, Reservation, check_isolation
from cardx.learner import SAC_PROFILES
from cardx.environment_profile import H10, environment_contract


@dataclass(frozen=True)
class Config:
    seed: int
    steps: int
    checkpoint_every: int
    shard_size: int
    threads: int
    validation_seed: int
    validation_episodes: int
    validation_start_case: int = 0
    sac_profile: str = "legacy"
    environment_profile: str = H10

    def __post_init__(self):
        environment_contract(self.environment_profile)
        values = (value for key, value in vars(self).items()
                  if key not in ("sac_profile", "environment_profile"))
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Configuration values must be nonnegative integers")
        if min(self.steps, self.checkpoint_every, self.shard_size, self.threads, self.validation_episodes) < 1:
            raise ValueError("Steps, checkpoint interval, shard size, threads and episode count must be positive")
        if self.sac_profile not in SAC_PROFILES:
            raise ValueError("Unknown fixed SAC profile")
        if self.steps + 1 > CASE_SIZES["train"]:
            raise ValueError("Training reservation would wrap")
        if self.validation_start_case + self.validation_episodes > CASE_SIZES["val"]:
            raise ValueError("Validation reservation would wrap")
        check_isolation({
            "train": [Reservation("train", self.seed, 0, self.steps + 1, CASE_SIZES["train"])],
            "validation": [Reservation("val", self.validation_seed, self.validation_start_case,
                                       self.validation_episodes, CASE_SIZES["val"])],
        })

    @classmethod
    def load(cls, path):
        return cls(**json.loads(path.read_text(encoding="utf-8")))

    def fields(self):
        data = asdict(self)
        if self.environment_profile == H10:
            del data["environment_profile"]
        return data
