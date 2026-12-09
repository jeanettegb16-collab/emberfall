"""Normal-input route regression; the run ends at the Warden threshold."""
import os
from pathlib import Path
import random
import tempfile
import unittest
from unittest.mock import Mock, patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame

from data import ARENA_START, UPGRADES
from hud import Fonts
from main import Game
import savegame


def step(game, keys):
    for key in sorted(game.inp.held - keys):
        game.handle_key(key, False)
    for key in sorted(keys - game.inp.held):
        game.handle_key(key, True)
    game.update(1 / 60)
    game.inp.end_frame()


def run_route(game, upper, observe=lambda g: None, fight_lower=True):
    game.handle_key('confirm', True)
    p = game.player
    jumps = [(1010, 30)] if upper else [(1235, 27)]
    jumps += ([(1430, 27), (1637, 28), (1840, 29), (2518, 10),
               (3040, 28), (3200, 28), (3420, 27), (3720, 10)] if upper else
              [(1785, 26), (3170, 24), (3380, 33)])
    end = 0
    hunt = not upper and fight_lower
    visited_basin = False
    shrine_sparks = None
    for frame in range(2400):
        keys = {'right'}
        if jumps and p.x >= jumps[0][0]:
            _, duration = jumps.pop(0)
            end = frame + duration
        if frame < end:
            keys.add('jump')
        if hunt and p.x > 1990:
            b = next((e for e in game.enemies if e.kind == 'bulwark' and e.state != 'dying'), None)
            if b is None:
                hunt = False
            else:
                dx = b.x - p.x
                keys = {'right' if dx > 0 else 'left'} if abs(dx) > 86 or p.facing * dx < 0 else set()
                if abs(dx) <= 110 and frame % 6 < 2:
                    keys.add('heavy')
                if p.wkey != 'hammer':
                    keys.add('w1')
        if p.on_ground and any(abs(p.x - c['x']) < 34 for c in game.level.checkpoints):
            keys.add('interact')
        step(game, keys)
        visited_basin |= 1050 < p.x < 1260 and p.y >= 690
        if shrine_sparks is None and p.x >= 2910:
            shrine_sparks = p.sparks
        observe(game)
        if game.state != 'play' or game.boss_active:
            return visited_basin, shrine_sparks
    return visited_basin, shrine_sparks


class LevelProgression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pygame.init()
        pygame.display.set_mode((1280, 720))

    def setUp(self):
        random.seed(15)
        self.game = Game(Mock(vol_music=.6, vol_sfx=.8), Fonts())
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(savegame, 'SAVE_PATH', Path(temp) / 'save.json'))

    def assert_route(self, upper):
        basin, sparks = run_route(self.game, upper)
        self.assertEqual(self.game.state, 'play')
        self.assertGreater(self.game.player.x, ARENA_START)
        self.assertEqual(self.game.checkpoint_idx, 2)
        self.assertGreaterEqual(sparks, min(u['cost'][0] for u in UPGRADES))
        self.assertEqual(basin, not upper)
        self.assertEqual('swift' in self.game.relics, upper)
        self.assertEqual('lower_cache' in self.game.claimed_rewards, not upper)
        self.assertEqual(savegame.load()['checkpoint_id'], 'furnace')

    def test_upper_route_through_spire_and_into_furnace(self):
        self.assert_route(True)

    def test_lower_route_recovers_from_missed_jump_and_earns_cache(self):
        self.assert_route(False)

    def test_lower_route_can_bypass_the_cache_without_a_clear_gate(self):
        run_route(self.game, False, fight_lower=False)
        self.assertTrue(self.game.boss_active)
        self.assertFalse(self.game.claimed_rewards)
        self.assertEqual(self.game.damage_dealt, 0)

    def test_legacy_save_checkpoints_restore_on_safe_ground(self):
        expected = ('gate', 'gate', 'shrine', 'shrine', 'furnace', 'furnace')
        for index, checkpoint_id in enumerate(expected):
            with self.subTest(index=index):
                self.game.load_game({'checkpoint': index, 'sparks': 71, 'taken': ['rw', 'c1']})
                p = self.game.player
                self.assertEqual(p.sparks, 71)
                self.assertIn('swift', self.game.relics)
                self.assertEqual(self.game.collect_save()['checkpoint_id'], checkpoint_id)
                step(self.game, set())
                self.assertTrue(p.on_ground)
                self.assertIsNone(self.game.level.hazard_hit(p.rect()))
                self.assertFalse(self.game.boss_active)

    def test_saved_checkpoint_id_and_claimed_reward_survive_retry_and_continue(self):
        self.game.load_game({'checkpoint': 0, 'checkpoint_id': 'furnace',
                             'encounter_rewards': ['lower_cache']})
        self.game.respawn()
        self.game.save_now()
        self.game.load_game(savegame.load())
        self.assertEqual(self.game.collect_save()['checkpoint_id'], 'furnace')
        self.assertEqual(self.game.claimed_rewards, {'lower_cache'})
        step(self.game, set())
        self.assertTrue(self.game.player.on_ground)
        self.assertFalse(self.game.boss_active)


if __name__ == '__main__':
    unittest.main()
