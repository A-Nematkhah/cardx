"""Fixed A7 handwritten comparator shared by planning and the standalone worker."""

from cardx.h4.contracts import SCHEMA_VERSION, parse_modular_spec
from cardx.h4.integration import ModularEventAwareReward


HANDWRITTEN_MODE = "a7_handwritten_v1"


def handwritten_spec():
    return dict(schema_version=SCHEMA_VERSION, components=[
        dict(component="progress_delta@1", weight=1.0, params={}),
    ])


def handwritten_reward():
    return ModularEventAwareReward(parse_modular_spec(handwritten_spec()))
