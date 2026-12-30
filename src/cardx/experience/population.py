"""LaRes (NeurIPS 2025, §4.3, Eq. 3). One physical ring, one SAC view per arm."""
from dataclasses import dataclass

import numpy as np
from stable_baselines3.common.buffers import BaseBuffer, ReplayBuffer
from stable_baselines3.common.type_aliases import ReplayBufferSamples

from cardx.experience.relabel import RelabelCache

MODE = "LARES_POPULATION_V1"
EVENTS = ("success", "native_collision", "geometric_overlap", "timeout",
          "terminated", "truncated", "minimum_clearance")


@dataclass(frozen=True)
class Alignment:
    center: float = 0.
    gain: float = 1.
    offset: float = 0.
    reference: str | None = None

    def apply(self, x):
        with np.errstate(over="raise", invalid="raise"):
            result = np.float32((np.asarray(x, dtype=np.float64) - self.center) * self.gain + self.offset)
        if not np.isfinite(result).all():
            raise ValueError("Nonfinite population reward")
        return result

    @classmethod
    def fit(cls, raw, best, reference):
        new, old = (np.asarray(x, dtype=np.float64) for x in (raw, best))
        if not new.size or new.shape != old.shape or not all(np.isfinite(x).all() for x in (new, old)):
            raise ValueError("Invalid replacement support")
        # Numerical guard, not a fitted performance threshold. Never silently clip.
        eps = np.finfo(np.float32).eps
        new_std, old_std = new.std(), old.std()
        if (new_std <= eps * max(1., abs(new.mean())) or old_std <= eps * max(1., abs(old.mean()))):
            raise ValueError("Insufficient variance for LaRes alignment")
        gain = old_std / new_std
        if not np.sqrt(eps) <= gain <= 1 / np.sqrt(eps):
            raise ValueError("Ill-conditioned LaRes gain")
        return cls(float(new.mean()), float(gain), float(old.mean()), reference)


class PopulationReplay:
    # Defaults also describe legacy snapshots that predate these fields.
    transform_mode = "EQ3"
    owner = None

    def __init__(self, specs, *, capacity, contract, campaign, transform_mode="EQ3", owner=None):
        if transform_mode not in ("RAW", "EQ3") or (owner is not None and owner not in specs):
            raise ValueError("Invalid transform or owner")
        self.transform_mode, self.owner = transform_mode, owner
        if type(capacity) is not int or capacity <= 0 or not campaign or not contract:
            raise ValueError("Missing replay identity or capacity")
        self.capacity, self.contract, self.campaign = capacity, contract, campaign
        self.total = self.generation = self.warmup = 0
        self.rows = None
        self.hashes = {}
        self.replace(specs, reference=None)

    def __len__(self):
        return min(self.capacity, self.total)

    def __getstate__(self):
        # Re-admit executable H4 specifications at restore. Only store occupied slots.
        state = vars(self).copy()
        state.pop("evaluators")
        if self.rows is not None:
            state["rows"] = self.rows[:len(self)]
        for field in ("raw", "training"):
            state[field] = {k: v[:len(self)] for k, v in state[field].items()}
        return state

    def __setstate__(self, state):
        vars(self).update(state)
        if self.rows is not None:
            self.rows = self._expand(self.rows)
        for field in (self.raw, self.training):
            for cid in field:
                field[cid] = self._expand(field[cid])

    def _expand(self, values):
        if len(values) != len(self):
            raise ValueError("Replay column length mismatch")
        if len(values) == self.capacity:
            return values
        out = np.empty(self.capacity, dtype=values.dtype)
        out[:len(self)] = values
        return out

    def validate_columns(self):
        if self.transform_mode not in ("RAW", "EQ3"):
            raise ValueError("Unknown replay transform")
        if len(self):
            occupied = self.rows[:len(self)]
            if self.owner is not None:
                slot = list(self.hashes).index(self.owner)
                if not np.isin(occupied["source"], [-1, slot]).all():
                    raise ValueError("Foreign row in isolated replay")
            if self.transform_mode == "RAW":
                ids = occupied["id"]
                if (not 0 <= self.warmup <= self.total or (ids < self.total-len(self)).any()
                        or (ids >= self.total).any()
                        or not np.array_equal(ids % self.capacity, np.arange(len(self)))
                        or not np.array_equal(occupied["source"] == -1, ids < self.warmup)
                        or not np.isin(occupied["source"], [-1, 0, 1, 2]).all()):
                    raise ValueError("Invalid RAW replay provenance")
        for columns in (self.raw, self.training, self.transforms):
            if columns.keys() != self.hashes.keys():
                raise ValueError("Replay label identity mismatch")
        for cid, transform in self.transforms.items():
            if self.transform_mode == "RAW" and transform != Alignment():
                raise ValueError("Nonidentity RAW transform")
            raw, labels = self.raw[cid], self.training[cid]
            if raw.shape != (self.capacity,) or labels.shape != (self.capacity,):
                raise ValueError("Replay column shape mismatch")
            for start in range(0, len(self), 65536):
                span = slice(start, min(start + 65536, len(self)))
                if not np.array_equal(transform.apply(raw[span]), labels[span]):
                    raise ValueError("Stale transformed replay labels")

    def bind(self, specs, *, contract, campaign):
        if (self.contract != contract or self.campaign != campaign or
                self.hashes != {k: v.source_sha256 for k, v in specs.items()}):
            raise ValueError("Population binding mismatch")
        self.evaluators = {k: RelabelCache(v) for k, v in specs.items()}

    @staticmethod
    def _label(evaluator, row):
        try:
            return evaluator.label(transition_id=str(row["id"]), pre_obs=row["obs"],
                                   action=row["action"], next_obs=row["next_obs"],
                                   events={k: row[k].item() for k in EVENTS})
        finally:
            # The dense column is the cache. Avoid a second dictionary per million rows.
            evaluator.invalidate()

    def replace(self, specs, *, reference, guard=None):
        """Install a complete new generation only after all replacement columns succeed."""
        if len(specs) != 3:
            raise ValueError("Expected three admitted H4 rewards")
        if self.owner is not None and self.generation and tuple(specs) != tuple(self.hashes):
            raise ValueError("Isolated replay requires stable slot identities")
        if self.transform_mode == "RAW" and reference is not None:
            raise ValueError("RAW has no alignment reference")
        if self.transform_mode == "EQ3" and self.generation and (not len(self) or reference not in self.hashes):
            raise ValueError("No eligible development reference for replacement")
        evaluators = {k: RelabelCache(v) for k, v in specs.items()}
        hashes = {k: v.source_sha256 for k, v in specs.items()}
        raw, training, transforms = {}, {}, {}
        for cid, digest in hashes.items():
            prior = next((k for k, h in self.hashes.items() if h == digest), None)
            if prior is not None:
                raw[cid], training[cid], transforms[cid] = self.raw[prior], self.training[prior], self.transforms[prior]
                continue
            values = np.empty(len(self), dtype=np.float32)
            for i in range(len(self)):
                if guard and i % 4096 == 0:
                    guard()
                values[i] = self._label(evaluators[cid], self.rows[i])
            transform = (Alignment.fit(values, self.training[reference][:len(self)], self.hashes[reference])
                         if self.generation and self.transform_mode == "EQ3" else Alignment())
            raw[cid], training[cid] = self._expand(values), self._expand(transform.apply(values))
            transforms[cid] = transform
        self.raw, self.training, self.transforms = raw, training, transforms
        self.hashes, self.evaluators = hashes, evaluators
        self.generation += 1

    def append(self, source, obs, action, replay_action, next_obs, events):
        if self.owner is not None and source not in ("warmup", self.owner):
            raise ValueError("Foreign source for isolated replay")
        if source not in self.hashes and not (source == "warmup" and self.total == self.warmup and self.generation == 1):
            raise ValueError("Unknown training source")
        if self.rows is None:
            self.rows = np.empty(self.capacity, dtype=[
                ("id", "i8"), ("generation", "i4"), ("source", "i1"), ("obs", "f8", np.shape(obs)),
                ("action", "f8", np.shape(action)), ("replay_action", "f4", np.shape(replay_action)),
                ("next_obs", "f8", np.shape(obs)),
                *((k, "?" if k != "minimum_clearance" else "f8") for k in EVENTS)])
        row = np.empty((), dtype=self.rows.dtype)
        row["id"] = self.total
        row["generation"] = self.generation
        row["source"] = -1 if source == "warmup" else list(self.hashes).index(source)
        for name, value in (("obs", obs), ("action", action), ("replay_action", replay_action),
                            ("next_obs", next_obs), *((k, events[k]) for k in EVENTS)):
            if np.shape(value) != row[name].shape or not np.isfinite(value).all():
                raise ValueError(f"Invalid factual field {name}")
            row[name] = value
        values = {k: self._label(ev, row) for k, ev in self.evaluators.items()}
        aligned = {k: self.transforms[k].apply(v) for k, v in values.items()}
        i = self.total % self.capacity
        self.rows[i] = row
        for k in values:
            self.raw[k][i], self.training[k][i] = values[k], aligned[k]
        self.total += 1
        self.warmup += int(source == "warmup")

    def draw(self, rng, count):
        if not len(self):
            raise ValueError("Empty population replay")
        return rng.randint(0, len(self), size=count)


class PopulationView(ReplayBuffer):
    """SB3 one-step interface. The pool is bound after SAC construction or restore."""
    def __init__(self, buffer_size, observation_space, action_space, device="cpu", n_envs=1,
                 optimize_memory_usage=False, handle_timeout_termination=True):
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
        if seed is None and getattr(self, "binding", (None, "EQ3", pool.contract)) != identity:
            raise ValueError("Replay mode or contract changed")
        if cid not in pool.hashes or (seed is None and (self.cid, self.digest) != (cid, pool.hashes[cid])):
            raise ValueError("Wrong recipient")
        if seed is None and (getattr(self, "campaign", None), getattr(self, "generation", None)) != (
                pool.campaign, pool.generation):
            raise ValueError("Stale or foreign replay view")
        self.binding = identity
        self.campaign, self.generation = pool.campaign, pool.generation
        self.pool, self.cid, self.digest = pool, cid, pool.hashes[cid]
        if seed is not None:
            self.rng = np.random.RandomState(seed)

    def size(self):
        return len(self.pool)

    def _require_bound(self):
        if (self.pool is None or self.binding != (self.pool.owner, self.pool.transform_mode, self.pool.contract)
                or self.generation != self.pool.generation
                or self.campaign != self.pool.campaign or self.digest != self.pool.hashes.get(self.cid)):
            raise ValueError("Stale replay binding")

    def add(self, obs, next_obs, action, reward, done, infos):
        self._require_bound()
        # PilotEnvironment captures the unscaled action before VecEnv terminal reset.
        info = infos[0]
        self.pool.append(self.cid, obs[0], info["population_action"], action[0], next_obs[0],
                         info["cardx_canonical_events_v1"])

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
        return ReplayBufferSamples(*(self.to_torch(np.ascontiguousarray(x, dtype=np.float32)) for x in (
            rows["obs"], rows["replay_action"], rows["next_obs"], rows["terminated"][:, None],
            self.pool.training[self.cid][idx, None])))
