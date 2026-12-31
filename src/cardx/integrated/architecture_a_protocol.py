import random

from cardx.h4.contracts import (
    ARCHIVE_ONLY,
    MAX_COMPONENTS,
    PARAM_BOUNDS,
    SCHEMA_VERSION,
    WEIGHT_MAX,
    parse_modular_spec,
)
from cardx.h4.semantic_validation import semantic_key
from cardx.h4.trajectory_screen import screen
from cardx.integrated.architecture_a import SLOTS


def _draw(rng, names):
    terms = []
    for name in rng.sample(names, rng.randint(1, MAX_COMPONENTS)):
        params = {}
        for key, (lo, hi) in PARAM_BOUNDS.get(name, {}).items():
            if key == "clip_m":
                hi = 0.25
            params[key] = 0.0 if key == "floor_m" else lo + (hi - lo) * rng.random()
        terms.append(dict(component=name, params=params, weight=WEIGHT_MAX[name] * (1 - rng.random())))
    return dict(schema_version=SCHEMA_VERSION, components=terms)


def random_batch(seed, generation=1):
    if type(seed) is not int or seed < 0 or type(generation) is not int or generation < 1:
        raise ValueError("Invalid proposal stream")
    names = sorted(set(WEIGHT_MAX) - ARCHIVE_ONLY)
    batch, seen = {}, set()
    for cid in SLOTS:
        rng = random.Random(f"cardx-random-v2/{seed}/{generation}/{cid}")
        for _ in range(256):
            proposal = _draw(rng, names)
            identity = semantic_key(parse_modular_spec(proposal))
            if identity not in seen and not screen(proposal)["veto"]:
                seen.add(identity)
                batch[cid] = proposal
                break
        else:
            raise ValueError(f"No admissible random reward for {cid}")
    return batch
