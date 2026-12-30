import random

from cardx.h4.contracts import ARCHIVE_ONLY, MAX_COMPONENTS, PARAM_BOUNDS, WEIGHT_MAX, SCHEMA_VERSION

from cardx.integrated.architecture_a import SLOTS


def random_batch(seed):
    if type(seed) is not int or seed < 0:
        raise ValueError("Invalid proposal seed")
    rng = random.Random(seed)
    names = sorted(set(WEIGHT_MAX) - ARCHIVE_ONLY)
    batch = {}
    for cid in SLOTS:
        terms = []
        for name in rng.sample(names, rng.randint(1, MAX_COMPONENTS)):
            params = {}
            for key, (lo, hi) in PARAM_BOUNDS.get(name, {}).items():
                if key == "clip_m":
                    hi = 0.25
                params[key] = 0.0 if key == "floor_m" else lo + (hi - lo) * rng.random()
            terms.append(dict(component=name, params=params, weight=WEIGHT_MAX[name] * (1 - rng.random())))
        batch[cid] = dict(schema_version=SCHEMA_VERSION, components=terms)
    return batch
