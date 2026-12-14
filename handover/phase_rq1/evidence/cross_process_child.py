import json
import sys
from pathlib import Path
ROOT = Path(r'D:\Thesis\Implementation\cardx')
sys.path[:0] = [str(ROOT / 'src')]
from cardx.checkpoint import PilotEnvironment, advance
from cardx.config import Config
from cardx.event_reward import REFERENCE_REWARD_ID, make_event_aware_reward
from cardx.experience.bank import ExperienceBank
from cardx.experience.checkpoint_ext import restore_shared_checkpoint
from cardx.experience.relabel import event_aware_reference_spec
from cardx.recording import checkpoint_link
from cardx.transitions import read_json
consumer = Path(r'D:\Thesis\Implementation\cardx\handover\phase_rq1\evidence\shared_consumer')
donor_dir = Path(r'D:\Thesis\Implementation\cardx\handover\phase_rq1\evidence\event_aware_online')
run = read_json(consumer / 'run.json')
config = Config(**run['configuration'])
identity = run['identity']
path, cursor = checkpoint_link(consumer)
reward = make_event_aware_reward(REFERENCE_REWARD_ID)
env = PilotEnvironment('train', config.seed + 1, reward)
bank = ExperienceBank.from_transition_archive(
    donor_dir / 'transitions', bank_id='rq1_donor', replicate_id='seed7',
    capacity=128, env_contract='crowdnav-h10-obs116-act2', ingestion_policy='prefix',
)
model = restore_shared_checkpoint(
    path, env, identity, bank=bank, reward_spec=event_aware_reference_spec(),
)
start = model.num_timesteps
assert start == 128, start
advance(model, 160, horizon=config.steps)
print(json.dumps({'start': start, 'end': model.num_timesteps,
                  'shared_grads': model.replay_buffer.gradient_batches_with_shared}))
env.close()
