"""Versioned environment contracts for the existing CARD-X pipeline."""
from hashlib import sha256
import json

H10 = "H10"
H15 = "H15_RANDOMIZED_V1"
H10_CONTRACT = "crowdnav-h10-obs116-act2"


def h15_configuration():
    return {
        "profile": H15,
        "workspace_bounds_m": [[-6.0, 6.0], [-6.0, 6.0]],
        "boundary": "clip_next_center_motion",
        "human_count": 15,
        "human_spawn_circle_radius_m": 4.0,
        "human_spawn_axis_jitter_m": [0.0, 2.0],
        "human_controller": "ORCA",
        "human_human_reactivity": True,
        "human_robot_reactivity": False,
        "human_randomization": True,
        "human_max_speed_range_m_s": [0.5, 1.5],
        "human_radius_range_m": [0.3, 0.5],
        "human_mid_episode_goal_switching": True,
        "human_goal_switch_interval_s": 5.0,
        "human_goal_switch_probability": 0.5,
        "human_goal_replacement_on_arrival": True,
        "human_goal_replacement_probability_setting": 1.0,
        "robot_count": 1,
        "robot_kinematics": "holonomic",
        "robot_max_speed_m_s": 1.0,
        "robot_radius_m": 0.3,
        "robot_goal_threshold_m": 0.3,
        "robot_start_goal_minimum_distance_m": 8.0,
        "robot_fov_rad": "2*pi",
        "robot_sensing_range_m": 5.0,
        "robot_sensing_distance": "center_to_center",
        "time_step_s": 0.25,
        "time_limit_s": 50.0,
        "adapter_horizon_steps": 200,
        "native_timeout_check_s": 49.0,
        "orca": {"neighbor_distance_m": 10, "safety_space_m": 0.15,
                 "time_horizon_s": 5, "obstacle_time_horizon_s": 5},
        "observation": {"width": 116, "human_slots": 20, "padding": "zero_radius",
                        "human_order": "visible_sorted_by_surface_clearance"},
        "action_width": 2,
    }


def environment_contract(profile):
    if profile == H10:
        return H10_CONTRACT
    if profile != H15:
        raise ValueError(f"Unknown environment profile {profile!r}")
    encoded = json.dumps(h15_configuration(), sort_keys=True, separators=(",", ":")).encode()
    return f"crowdnav-h15-randomized-v1-obs116-act2-{sha256(encoded).hexdigest()}"
