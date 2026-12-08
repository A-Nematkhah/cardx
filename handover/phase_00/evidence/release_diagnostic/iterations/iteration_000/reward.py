def compute_dense_reward(self, action, obs):
    return np.linalg.norm(self.pre_obs[0:2] - self.pre_obs[4:6]) - np.linalg.norm(obs[0:2] - obs[4:6])
