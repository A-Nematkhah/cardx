"""One final pytest run with a separate cap at the parent-process H10 step boundary."""
from pathlib import Path
import json
from functools import wraps
import os
import pytest
from cardx.auth_seal import verify_authorization_digest
from cardx.resources import BudgetExceeded
from cardx.transitions import write_json

root = Path(__file__).resolve().parent
scope = json.loads((root / 'SCOPE_B_GRANT.json').read_bytes())
verify_authorization_digest(scope)
assert scope['authorized'] and scope['suite_runs'] == 1
assert not Path(scope['scratch']).exists()
with (root / 'SCOPE_B_STARTED.json').open('x', encoding='utf-8') as stream:
    json.dump({'authorization_sha256': scope['authorization_sha256'], 'source_commit': scope['source_commit'], 'pid': os.getpid()}, stream)

# The subprocess-only hard-kill test has five verified 40-step reservations.
# Retain a separate 48-step upper bound across its four reconstruction reservations.
subprocess_upper = {'train_probe': 200, 'development': 0, 'reconstruction': 48}
parent_cap = {key: value - subprocess_upper[key] for key, value in scope['interaction_limits'].items()}
counts = dict.fromkeys(parent_cap, 0)

class Meter:
    def pytest_sessionstart(self, session):
        from cardx.crowdnav import CrowdSimVarNum, MeteredCrowdSim
        original = MeteredCrowdSim.step
        simulator_step = CrowdSimVarNum.step

        @wraps(original)
        def metered(env, action, update=True, *, budget_role=None):
            if CrowdSimVarNum.step is simulator_step:
                role = budget_role or {'train': 'train_probe', 'val': 'development'}.get(env.phase)
                if role not in counts or counts[role] >= parent_cap[role]:
                    raise BudgetExceeded(f'Scope B guard stopped before a physical {role} interaction')
                counts[role] += 1
            return original(env, action, update=update, budget_role=budget_role)

        MeteredCrowdSim.step = metered

    def pytest_sessionfinish(self, session, exitstatus):
        write_json(root / 'SCOPE_B_PARENT_METER.json', {'steps': counts, 'cap': parent_cap,
                    'subprocess_reserved_upper': subprocess_upper, 'pytest_exit': exitstatus,
                    'tests_collected': session.testscollected, 'tests_failed': session.testsfailed})

raise SystemExit(pytest.main(['-ra', '-q', '--basetemp', scope['scratch'], '-p', 'no:cacheprovider', '--tb=short', 'tests'], plugins=[Meter()]))
