# -*- coding: utf-8 -*-
"""运行：python -m unittest（不会弹出窗口）"""

import os
import random
import unittest

os.environ["SDL_VIDEODRIVER"] = "dummy"

import projectile_game as pg_game
from projectile_game import pygame

WALL = (5.0, 0.0, 0.2, 3.0)    # 距左边缘 5 m、宽 0.2 m、高 3 m


class SolverTest(unittest.TestCase):
    def test_wall_blocks_trajectory(self):
        self.assertTrue(pg_game.trajectory_hits_obstacle(20, 30, WALL))
        self.assertFalse(pg_game.trajectory_hits_obstacle(20, 80, WALL))

    def test_landing_before_wall_is_not_a_hit(self):
        self.assertFalse(pg_game.trajectory_hits_obstacle(3, 45, WALL))

    def test_unsolvable_level_has_no_solution(self):
        target = (800.0, float(pg_game.GROUND_Y - pg_game.TARGET_R))
        self.assertEqual(pg_game.find_working_solutions(target, (5.0, 0.0, 0.2, 500.0)), [])


class GameTest(unittest.TestCase):
    def setUp(self):
        random.seed(0)
        self.game = pg_game.Game()

    def fly(self, fps=60):
        self.game.fire()
        while self.game.flying:
            self.game.update_ball(1 / fps)

    def aim_at_target(self):
        self.game.obstacle = (5.0, 0.0, 0.2, 0.1)
        self.game.angle = 45.0
        self.game.speed = pg_game.required_speed(45.0, *pg_game.to_phys(*self.game.target))

    def test_fast_ball_does_not_pass_through_wall(self):
        self.game.obstacle = WALL
        self.game.angle = 10.0
        for fps in (30, 60, 144):
            for speed in range(20, 61):
                self.game.speed = float(speed)
                self.fly(fps)
                self.assertIn("障碍物", self.game.message, (fps, speed))

    def test_cannot_score_twice_on_same_target(self):
        self.aim_at_target()
        self.fly()
        self.game.fire()
        self.assertFalse(self.game.flying)
        self.assertEqual((self.game.attempts, self.game.success), (1, 1))

    def test_new_target_cancels_pending_timer(self):
        self.aim_at_target()
        self.fly()
        self.game.next_level()
        pygame.event.clear()
        pygame.time.wait(1300)
        self.assertEqual(pygame.event.get(pygame.USEREVENT), [])


if __name__ == "__main__":
    unittest.main()
