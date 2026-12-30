"""Raw replay rings with one SAC view per recipient."""

import numpy as np
from stable_baselines3.common.buffers import BaseBuffer, ReplayBuffer
from stable_baselines3.common.type_aliases import ReplayBufferSamples

from cardx.event_reward import events_from_archive_row

EVENTS = (
    "success",
    "native_collision",
    "geometric_overlap",
    "timeout",
    "terminated",
    "truncated",
    "minimum_clearance",
)


class PopulationReplay:
    def __init__(self, specs, *, capacity, contract, campaign, transform_mode="RAW", owner=None):
        if transform_mode != "RAW" or (owner is not None and owner not in specs):
            raise ValueError("Invalid transform or owner")
        self.transform_mode, self.owner = transform_mode, owner
        if type(capacity) is not int or capacity <= 0 or not campaign or not contract:
            raise ValueError("Missing replay identity or capacity")
        self.capacity, self.contract, self.campaign = capacity, contract, campaign
        self.total = self.warmup = 0
        self.rows = None
        if len(specs) != 3:
            raise ValueError("Expected three admitted H4 rewards")
        self.hashes = {k: v.identity["composer_sha256"] for k, v in specs.items()}
        self.evaluators = dict(specs)
        self.training = {k: np.empty(capacity, dtype=np.float32) for k in specs}
        self.raw = {k: np.empty(capacity, dtype=np.float32) for k in specs}
        self.generation = 1

    def __len__(self):
        return min(self.capacity, self.total)

    def __getstate__(self):
        # Re-admit executable H4 specifications at restore. Only store occupied slots.
        state = vars(self).copy()
        state.pop("evaluators")
        if self.rows is not None:
            state["rows"] = self.rows[: len(self)]
        state["training"] = {k: v[: len(self)] for k, v in self.training.items()}
        state["raw"] = {k: v[: len(self)] for k, v in self.raw.items()}
        return state

    def __setstate__(self, state):
        vars(self).update(state)
        if self.rows is not None:
            self.rows = self._expand(self.rows)
        self.raw = {k: self._expand(v) for k, v in self.raw.items()}
        self.training = {k: self._expand(v) for k, v in self.training.items()}

    def _expand(self, values):
        if len(values) != len(self):
            raise ValueError("Replay column length mismatch")
        if len(values) == self.capacity:
            return values
        out = np.empty(self.capacity, dtype=values.dtype)
        out[: len(self)] = values
        return out

    def validate_columns(self):
        if self.transform_mode != "RAW":
            raise ValueError("Unknown replay transform")
        if len(self):
            occupied = self.rows[: len(self)]
            if self.owner is not None:
                slot = list(self.hashes).index(self.owner)
                if not np.isin(occupied["source"], [-1, slot]).all():
                    raise ValueError("Foreign row in isolated replay")
            ids = occupied["id"]
            if (
                not 0 <= self.warmup <= self.total
                or (ids < self.total - len(self)).any()
                or (ids >= self.total).any()
                or not np.array_equal(ids % self.capacity, np.arange(len(self)))
                or not np.array_equal(occupied["source"] == -1, ids < self.warmup)
                or not np.isin(occupied["source"], [-1, 0, 1, 2]).all()
            ):
                raise ValueError("Invalid RAW replay provenance")
        if self.training.keys() != self.hashes.keys() or any(
            col.shape != (self.capacity,) or not np.isfinite(col[: len(self)]).all()
            for col in self.training.values()
        ):
            raise ValueError("Invalid RAW reward columns")
        if self.raw.keys() != self.hashes.keys() or any(
            not np.array_equal(self.raw[k][: len(self)], v[: len(self)]) for k, v in self.training.items()
        ):
            raise ValueError("Stale RAW replay labels")

    def bind(self, specs, *, contract, campaign):
        if (
            self.contract != contract
            or self.campaign != campaign
            or self.hashes != {k: v.identity["composer_sha256"] for k, v in specs.items()}
        ):
            raise ValueError("Population binding mismatch")
        self.evaluators = dict(specs)

    def append(self, source, obs, action, replay_action, next_obs, events):
        if self.owner is not None and source not in ("warmup", self.owner):
            raise ValueError("Foreign source for isolated replay")
        if source not in self.hashes and not (
            source == "warmup" and self.total == self.warmup and self.generation == 1
        ):
            raise ValueError("Unknown training source")
        if self.rows is None:
            self.rows = np.empty(
                self.capacity,
                dtype=[
                    ("id", "i8"),
                    ("generation", "i4"),
                    ("source", "i1"),
                    ("obs", "f8", np.shape(obs)),
                    ("action", "f8", np.shape(action)),
                    ("replay_action", "f4", np.shape(replay_action)),
                    ("next_obs", "f8", np.shape(obs)),
                    *((k, "?" if k != "minimum_clearance" else "f8") for k in EVENTS),
                ],
            )
        row = np.empty((), dtype=self.rows.dtype)
        row["id"] = self.total
        row["generation"] = self.generation
        row["source"] = -1 if source == "warmup" else list(self.hashes).index(source)
        for name, value in (
            ("obs", obs),
            ("action", action),
            ("replay_action", replay_action),
            ("next_obs", next_obs),
            *((k, events[k]) for k in EVENTS),
        ):
            if np.shape(value) != row[name].shape or not np.isfinite(value).all():
                raise ValueError(f"Invalid factual field {name}")
            row[name] = value
        canonical = events_from_archive_row(**{k: row[k].item() for k in EVENTS})
        values = {
            k: np.float32(ev.evaluate_scalar(row["obs"], row["action"], row["next_obs"], canonical))
            for k, ev in self.evaluators.items()
        }
        if not all(np.isfinite(v) for v in values.values()):
            raise ValueError("Nonfinite population reward")
        i = self.total % self.capacity
        self.rows[i] = row
        for k in values:
            self.raw[k][i] = self.training[k][i] = values[k]
        self.total += 1
        self.warmup += int(source == "warmup")

    def draw(self, rng, count):
        if not len(self):
            raise ValueError("Empty population replay")
        return rng.randint(0, len(self), size=count)


class PopulationView(ReplayBuffer):
    """SB3 one-step interface. The pool is bound after SAC construction or restore."""

    def __init__(
        self,
        buffer_size,
        observation_space,
        action_space,
        device="cpu",
        n_envs=1,
        optimize_memory_usage=False,
        handle_timeout_termination=True,
    ):
        if n_envs != 1 or optimize_memory_usage or not handle_timeout_termination:
            raise ValueError("Population replay requires one timeout-aware environment")
        BaseBuffer.__init__(self, buffer_size, observation_space, action_space, device, n_envs)
        self.handle_timeout_termination = True
        self.optimize_memory_usage = False
        self.pool = None

    def __getstate__(self):
        return {**vars(self), "pool": None}

    def bind(self, pool, cid, seed=None):
        if pool.owner is not None and pool.owner != cid:
            raise ValueError("Wrong isolated recipient")
        identity = (pool.owner, pool.transform_mode, pool.contract)
        if seed is None and getattr(self, "binding", None) != identity:
            raise ValueError("Replay mode or contract changed")
        if cid not in pool.hashes or (seed is None and (self.cid, self.digest) != (cid, pool.hashes[cid])):
            raise ValueError("Wrong recipient")
        if seed is None and (getattr(self, "campaign", None), getattr(self, "generation", None)) != (
            pool.campaign,
            pool.generation,
        ):
            raise ValueError("Stale or foreign replay view")
        self.binding = identity
        self.campaign, self.generation = pool.campaign, pool.generation
        self.pool, self.cid, self.digest = pool, cid, pool.hashes[cid]
        if seed is not None:
            self.rng = np.random.RandomState(seed)

    def size(self):
        return len(self.pool)

    def _require_bound(self):
        if (
            self.pool is None
            or self.binding != (self.pool.owner, self.pool.transform_mode, self.pool.contract)
            or self.generation != self.pool.generation
            or self.campaign != self.pool.campaign
            or self.digest != self.pool.hashes.get(self.cid)
        ):
            raise ValueError("Stale replay binding")

    def add(self, obs, next_obs, action, reward, done, infos):
        self._require_bound()
        # PilotEnvironment captures the unscaled action before VecEnv terminal reset.
        info = infos[0]
        self.pool.append(
            self.cid,
            obs[0],
            info["population_action"],
            action[0],
            next_obs[0],
            info["cardx_canonical_events_v1"],
        )

    def sample(self, batch_size, env=None):
        self._require_bound()
        if env is not None:
            raise ValueError("Unexpected normalization or stale reward binding")
        idx = self.pool.draw(self.rng, batch_size)
        rows = self.pool.rows[idx]
        if getattr(self, "trace_samples", False):
            self.last_row_ids = rows["id"].copy()
            self.last_sources = rows["source"].copy()
        if hasattr(self, "sample_counts"):
            self.sample_counts += np.bincount(rows["source"].astype(int) + 1, minlength=4)
        return ReplayBufferSamples(
            *(
                self.to_torch(np.ascontiguousarray(x, dtype=np.float32))
                for x in (
                    rows["obs"],
                    rows["replay_action"],
                    rows["next_obs"],
                    rows["terminated"][:, None],
                    self.pool.training[self.cid][idx, None],
                )
            )
        )
