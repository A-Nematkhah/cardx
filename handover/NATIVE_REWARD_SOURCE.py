"""Complete extracted production method, CrowdSimVarNum lines 465–561. Use calc_reward(sim, action, danger_zone). This module expects the packaged runtime. """
import numpy as np
from numpy.linalg import norm
from cardx._vendor.crowd_sim.envs.utils.info import Timeout, Collision, ReachGoal, Danger, Nothing

def calc_reward(self, action, danger_zone='circle'):
    # collision detection
    dmin = float('inf')

    danger_dists = []
    collision = False

    # collision check with humans
    for i, human in enumerate(self.humans):
        dx = human.px - self.robot.px
        dy = human.py - self.robot.py
        closest_dist = (dx ** 2 + dy ** 2) ** (1 / 2) - human.radius - self.robot.radius

        if closest_dist < self.discomfort_dist:
            danger_dists.append(closest_dist)
        if closest_dist < 0:
            collision = True
            break
        elif closest_dist < dmin:
            dmin = closest_dist


    # check if reaching the goal
    if self.robot.kinematics == 'unicycle':
        goal_radius = 0.6
    else:
        goal_radius = self.robot.radius
    reaching_goal = norm(
        np.array(self.robot.get_position()) - np.array(self.robot.get_goal_position())) < goal_radius

    # use danger_zone to determine the condition for Danger
    if danger_zone == 'circle' or self.phase == 'train':
        danger_cond = dmin < self.discomfort_dist
        min_danger_dist = 0
    else:
        # if the robot collides with future states, give it a collision penalty
        relative_pos = self.human_future_traj[1:, :, :2] - np.array([self.robot.px, self.robot.py])
        relative_dist = np.linalg.norm(relative_pos, axis=-1)

        collision_idx = relative_dist < self.robot.radius + self.config.humans.radius  # [predict_steps, human_num]

        danger_cond = np.any(collision_idx)
        # if robot is dangerously close to any human, calculate the min distance between robot and its closest human
        if danger_cond:
            min_danger_dist = np.amin(relative_dist[collision_idx])
        else:
            min_danger_dist = 0

    if self.global_time >= self.time_limit - 1:
        reward = 0
        done = True
        episode_info = Timeout()
    elif collision:
        reward = self.collision_penalty
        done = True
        episode_info = Collision()
    elif reaching_goal:
        reward = self.success_reward
        done = True
        episode_info = ReachGoal()

    elif danger_cond:
        # only penalize agent for getting too close if it's visible
        # adjust the reward based on FPS
        # print(dmin)
        reward = (dmin - self.discomfort_dist) * self.discomfort_penalty_factor * self.time_step
        done = False
        episode_info = Danger(min_danger_dist)

    else:
        # potential reward
        if self.robot.kinematics == 'holonomic':
            pot_factor = 2
        else:
            pot_factor = 3
        potential_cur = np.linalg.norm(
            np.array([self.robot.px, self.robot.py]) - np.array(self.robot.get_goal_position()))
        reward = pot_factor * (-abs(potential_cur) - self.potential)
        self.potential = -abs(potential_cur)

        done = False
        episode_info = Nothing()

    # if the robot is near collision/arrival, it should be able to turn a large angle
    if self.robot.kinematics == 'unicycle':
        # add a rotational penalty
        r_spin = -4.5 * action.r ** 2

        # add a penalty for going backwards
        if action.v < 0:
            r_back = -2 * abs(action.v)
        else:
            r_back = 0.

        reward = reward + r_spin + r_back

    return reward, done, episode_info
