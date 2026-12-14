def compute_dense_reward(self, action, obs):
    dist = np.linalg.norm(obs[0:2] - obs[4:6])
    if dist < obs[6]:
        return 10.0, {"goal": 10.0, "distance": 0.0}
    return -0.1 * dist, {"goal": 0.0, "distance": -0.1 * dist}
