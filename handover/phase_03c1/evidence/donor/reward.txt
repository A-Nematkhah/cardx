def compute_dense_reward(self, action, obs):
    prev = getattr(self, "pre_obs", None)
    if prev is None:
        return 0.0
    return np.linalg.norm(prev[0:2] - prev[4:6]) - np.linalg.norm(obs[0:2] - obs[4:6])
