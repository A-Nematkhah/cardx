"""Independent recipient rings or one shared ring, with a common prefix."""

import numpy as np
from gymnasium.spaces import Box

from cardx.experience.population import PopulationReplay, PopulationView
from cardx.h4.contracts import parse_modular_spec
from cardx.h4.integration import ModularEventAwareReward


def reward_specs(triplet):
    return {k: ModularEventAwareReward(parse_modular_spec(triplet[k])) for k in sorted(triplet)}


class PairedReplay:
    def __init__(self, specs, *, method, capacity, contract, campaign, seed):
        if method not in ("Im", "Pm", "I1", "P1"):
            raise ValueError("Invalid replay treatment")
        self.method, self.contract, self.campaign = method, contract, campaign
        self.slots = tuple(specs)
        self.capacity = capacity
        owners = self.slots if method.startswith("I") else (None,)
        self.rings = {
            owner: PopulationReplay(
                specs,
                capacity=capacity,
                contract=contract,
                campaign=campaign,
                owner=owner,
                transform_mode="RAW",
            )
            for owner in owners
        }
        self.views = {}
        width = 118 if contract.startswith("fixture-gazebo-") else 116
        for i, cid in enumerate(self.slots):
            view = PopulationView(capacity, Box(-np.inf, np.inf, (width,)), Box(-1.0, 1.0, (2,)))
            view.bind(self.ring(cid), cid, seed=(seed + i) % 2**32)
            view.trace_samples = True
            view.sample_counts = np.zeros(4, dtype=np.int64)
            self.views[cid] = view

    def ring(self, cid):
        if cid not in self.slots:
            raise ValueError("Foreign recipient")
        return self.rings[cid if self.method.startswith("I") else None]

    @property
    def total(self):
        # A replicated warm-up row represents one physical interaction.
        return sum(p.total - p.warmup for p in self.rings.values()) + next(iter(self.rings.values())).warmup

    def append(self, source, *fact):
        width = self.views[self.slots[0]].observation_space.shape
        if np.shape(fact[0]) != width or np.shape(fact[3]) != width:
            raise ValueError("Observation width differs from replay contract")
        if source == "warmup":
            for pool in self.rings.values():
                pool.append(source, *fact)
        else:
            self.ring(source).append(source, *fact)

    def validate_columns(self):
        expected = set(self.slots) if self.method.startswith("I") else {None}
        if set(self.rings) != expected or set(self.views) != set(self.slots):
            raise ValueError("Incomplete replay group")
        common = next(iter(self.rings.values())).warmup
        for owner, pool in self.rings.items():
            if (
                owner != pool.owner
                or pool.contract != self.contract or pool.campaign != self.campaign
                or (len(pool) and pool.rows["obs"].shape[1:] != self.views[self.slots[0]].observation_space.shape)
                or pool.transform_mode != "RAW"
                or pool.warmup != common
                or self.capacity != pool.capacity
                or tuple(pool.hashes) != self.slots
            ):
                raise ValueError("Replay group changed")
            pool.validate_columns()

    def restore(self, specs, *, method, capacity, contract, campaign):
        if (self.method, self.capacity, self.contract, self.campaign, self.slots) != (
            method,
            capacity,
            contract,
            campaign,
            tuple(specs),
        ):
            raise ValueError("Wrong paired snapshot")
        self.validate_columns()
        for pool in self.rings.values():
            pool.bind(specs, contract=contract, campaign=campaign)
        for cid, view in self.views.items():
            view.bind(self.ring(cid), cid)
        return self
