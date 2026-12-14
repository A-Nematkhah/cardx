def compute_dense_reward(self, action, obs):
    clear = obs[7]
    if clear < 0.0:
        return -20.0, {"collision": -20.0, "discomfort": 0.0}
    if clear < 0.25:
        discomfort = (clear - 0.25) * 2.5
        return discomfort, {"collision": 0.0, "discomfort": discomfort}
    return 0.0, {"collision": 0.0, "discomfort": 0.0}
