import os
import random
import unittest
from unittest.mock import Mock

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

import combat
from data import BOSS_X, GROUND_Y, WEAPONS
from enemies import Enemy
from main import Game
from hud import Fonts


class CombatFoundations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def setUp(self):
        random.seed(7)
        self.g = Game(Mock(), Fonts())
        self.g.new_game()
        self.g.enemies.clear()
        self.p = self.g.player
        self.p.x = 420

    def tick(self, frames=1):
        for _ in range(frames):
            self.g.update(1 / 60)
            self.g.inp.end_frame()

    def enemy(self, kind, x):
        e = Enemy(kind, x, GROUND_Y)
        self.g.enemies.append(e)
        return e

    def test_wick_winds_up_and_fires_once_per_attack(self):
        e = self.enemy('wick', 720)
        for _ in range(90):
            self.tick()
            if self.g.projectiles:
                break
        self.assertEqual(len(self.g.projectiles), 1)
        self.assertLess(self.g.projectiles[0]['vx'], 0)
        self.tick(6)
        self.assertEqual(len(self.g.projectiles), 1)
        self.g.audio.sfx.assert_any_call('tell_wick')

    def test_melee_roles_stay_in_range_and_lock_facing(self):
        for kind in ('ashling', 'skitter', 'bulwark'):
            with self.subTest(kind=kind):
                self.g.enemies.clear()
                self.p.x, self.p.hp, self.p.invuln = 420, 100, 0
                e = self.enemy(kind, 460)
                for _ in range(100):
                    self.tick()
                    if e.state == 'telegraph':
                        break
                self.assertEqual(e.state, 'telegraph')
                self.assertEqual(e.facing, -1)
                self.p.x = 535
                self.tick(75)
                self.assertEqual(self.p.hp, 100)
                self.g.audio.sfx.assert_any_call('tell_' + kind)

    def test_herald_has_distinct_distance_based_attacks(self):
        for x, mode in ((490, 'burst'), (590, 'dash')):
            with self.subTest(mode=mode):
                e = Enemy('herald', x, GROUND_Y)
                e.think_chase(1 / 60, self.p, self.g)
                self.assertEqual(e.state, 'telegraph')
                self.assertEqual(e._herald_mode, mode)
                self.g.audio.sfx.assert_any_call('tell_' + mode)

    def test_herald_dash_can_reach_at_its_trigger_distance(self):
        self.enemy('herald', 606)
        self.tick(100)
        self.assertLess(self.p.hp, 100)

    def test_attack_can_land_after_miss_but_only_once(self):
        e = self.enemy('bulwark', 500)
        e.facing = 1
        e.think_attack(1 / 60, self.p, self.g)
        self.assertEqual(self.p.hp, 100)
        self.p.x = 550
        e.think_attack(1 / 60, self.p, self.g)
        self.assertEqual(self.p.hp, 84)
        self.p.invuln = 0
        e.think_attack(1 / 60, self.p, self.g)
        self.assertEqual(self.p.hp, 84)

    def test_enemy_body_is_centered_on_world_position(self):
        canvas = pygame.Surface((240, 240), pygame.SRCALPHA)
        for kind in ('ashling', 'skitter', 'bulwark', 'wick', 'herald'):
            canvas.fill((0, 0, 0, 0))
            e = Enemy(kind, 100, 200)
            e.draw(canvas, Mock(offset=Mock(return_value=(0, 0))), 0)
            bounds = canvas.get_bounding_rect()
            self.assertAlmostEqual(bounds.centerx, e.rect().centerx, delta=4)
            self.assertGreater(bounds.width, 24)

    def test_pause_and_respawn_discard_stale_actions(self):
        for k in ('right', 'light', 'dash'):
            self.g.handle_key(k, True)
        self.g.handle_key('esc', True)
        self.g.handle_key('right', False)
        self.g.handle_key('esc', True)
        self.tick(3)
        self.assertEqual(self.p.x, 420)
        self.assertIsNone(self.p.atk)
        self.p.dash_t = .12
        self.g.boss_active = True
        self.g.respawn()
        self.assertFalse(self.g.boss_active)
        self.assertEqual(self.p.dash_t, 0)

    def test_direct_weapon_feedback_and_first_attack_agree(self):
        self.tick()
        self.g.handle_key('w2', True)
        self.g.handle_key('light', True)
        self.tick()
        self.assertEqual(self.p.wkey, 'lance')
        self.assertEqual(self.p.atk['weapon'], 'lance')
        self.assertTrue(any(t[2] == WEAPONS['lance']['name'] for t in self.g.fx.texts))

    def test_dormant_boss_and_phase_protection(self):
        b = self.g.boss
        self.tick(180)
        self.assertEqual(b.state, 'intro')
        self.assertEqual(b.t, 1.4)
        self.p.x = BOSS_X - 490
        self.tick()
        self.assertTrue(self.g.boss_active)
        self.assertLess(b.t, 1.4)
        b.hp = int(b.max_hp * .55)
        self.tick()
        self.assertEqual(b.state, 'phase')
        hp = b.hp
        self.p.atk = dict(data=WEAPONS['hammer']['heavy'], weapon='hammer')
        combat._apply_hit(self.p, b, self.g)
        self.assertEqual(b.hp, hp)

    def test_finished_save_and_fresh_game_do_not_share_boss_state(self):
        self.g.load_game({'boss_dead': True})
        self.assertIsNone(self.g.boss)
        self.g.new_game()
        self.assertIsNotNone(self.g.boss)
        self.assertFalse(self.g.boss_active)
        self.assertFalse(self.g.collect_save()['boss_dead'])


if __name__ == '__main__':
    unittest.main()
