"""Pinned effective SB3 SAC settings and the fixed-horizon learner constructor."""
from importlib.metadata import version

import torch
from stable_baselines3 import SAC

SAC_PROFILES = ("legacy", "explicit-sb3-2.9")


def explicit_sac_kwargs():
    return {
        "learning_rate": 3e-4, "buffer_size": 1_000_000, "learning_starts": 100,
        "batch_size": 256, "tau": 0.005, "gamma": 0.99, "train_freq": (1, "step"), "gradient_steps": 1,
        "action_noise": None, "replay_buffer_class": None,
        "replay_buffer_kwargs": {"handle_timeout_termination": True},
        "optimize_memory_usage": False, "n_steps": 1, "ent_coef": "auto", "target_update_interval": 1,
        "target_entropy": "auto", "use_sde": False, "sde_sample_freq": -1, "use_sde_at_warmup": False,
        "stats_window_size": 100, "tensorboard_log": None, "verbose": 0,
        "policy_kwargs": {"net_arch": [256, 256], "activation_fn": torch.nn.ReLU,
                          "optimizer_class": torch.optim.Adam, "n_critics": 2,
                          "share_features_extractor": False, "normalize_images": True},
    }


def make_sac(env, config, *, replay_buffer_class=None, replay_buffer_kwargs=None):
    """Construct pinned SAC. Optional replay overrides are Phase 3B Shared Experience hooks."""
    explicit = config.sac_profile == "explicit-sb3-2.9"
    if explicit and version("stable-baselines3") != "2.9.0":
        raise ValueError("Explicit Native SAC profile requires Stable-Baselines3 2.9.0")
    kwargs = explicit_sac_kwargs() if explicit else {}
    if replay_buffer_class is not None:
        kwargs = {**kwargs, "replay_buffer_class": replay_buffer_class}
        base = dict(kwargs.get("replay_buffer_kwargs") or {})
        if replay_buffer_kwargs:
            base.update(replay_buffer_kwargs)
        kwargs["replay_buffer_kwargs"] = base
    return SAC("MlpPolicy", env, seed=config.seed, device="cpu", **kwargs)


def population_sac(config, active):
    if type(active) is not int or active not in (1, 2, 3):
        raise ValueError("Invalid active population size")
    result = resolved_sac(config)
    result["replay_buffer_resolved"] = "PopulationView"
    result["update_to_data_after_warmup"] = active
    result["kwargs"].update(learning_starts=0, gradient_steps=active, replay_buffer_class="PopulationView")
    result["reward_scale"] = "per-recipient transform"
    return result


def resolved_sac(config):
    kwargs = explicit_sac_kwargs()
    kwargs["policy_kwargs"]["activation_fn"] = "torch.nn.ReLU"
    kwargs["policy_kwargs"]["optimizer_class"] = "torch.optim.Adam"
    return {
        "profile": config.sac_profile, "stable_baselines3": version("stable-baselines3"), "torch": torch.__version__,
        "device": "cpu", "threads": config.threads, "deterministic_algorithms": True,
        "policy": "MlpPolicy", "seed": config.seed, "fixed_horizon": config.steps, "environment_count": 1,
        "update_to_data_after_warmup": 1, "target_entropy_resolved": -2.0, "entropy_temperature_initial": 1.0,
        "replay_buffer_resolved": "ReplayBuffer", "feature_extractor": "FlattenExtractor",
        "actor_distribution": "squashed diagonal Gaussian", "actor_log_std_bounds": [-20, 2],
        "optimizer_defaults": {"betas": [0.9, 0.999], "eps": 1e-8, "weight_decay": 0, "amsgrad": False,
                               "maximize": False, "foreach": None, "capturable": False, "differentiable": False,
                               "fused": None, "decoupled_weight_decay": False},
        "normalization": None, "reward_scale": 1, "kwargs": kwargs,
    }
