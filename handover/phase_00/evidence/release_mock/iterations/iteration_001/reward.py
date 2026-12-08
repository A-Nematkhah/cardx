def compute_dense_reward(self, action, obs):
    progress = np.linalg.norm(self.pre_obs[0:2] - self.pre_obs[4:6]) - np.linalg.norm(obs[0:2] - obs[4:6])
    return progress - 0.25 * max(0, 0.25 - obs[7])
