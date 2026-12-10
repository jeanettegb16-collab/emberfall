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

from data import ARENA_START, ENCOUNTERS, UPGRADES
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
    jumps += [(4870, 33), (5230, 31), (6060, 27), (6300, 28), (6520, 28),
              (6730, 25), (8640, 24), (8840, 27), (9040, 29), (9490, 32)]
    end = 0
    hunt = not upper and fight_lower
    visited_basin = False
    shrine_sparks = None
    stuck = 0
    for frame in range(6300):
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
        encounter = next((key for key, gate, _ in ENCOUNTERS
                          if gate - 950 < p.x < gate and not game.level.bulkheads[key]['cleared']), None)
        if encounter:
            targets = [e for e in game.enemies if getattr(e, 'gate_room', None) == encounter and e.state != 'dying']
            if targets:
                e = min(targets, key=lambda e: abs(e.x - p.x))
                dx = e.x - p.x
                keys = set()
                if abs(dx) > 71 or p.facing * dx < 0:
                    keys.add('right' if dx >= 0 else 'left')
                if abs(dx) < 98 and frame % 5 == 0 and p.on_ground:
                    keys.add('heavy')
                if p.wkey != 'hammer':
                    keys.add('w1')
        if ('right' in keys or 'left' in keys) and p.on_ground and abs(p.vx) < 1 and not p.atk:
            stuck += 1
            if stuck > 5 and 'jump' not in game.inp.held:
                end = frame + 28
                stuck = 0
        else:
            stuck = 0
        if frame < end and (not encounter or abs(p.vx) < 1 and p.on_ground):
            keys.add('jump')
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
        self.assertEqual(self.game.level.checkpoints[self.game.checkpoint_idx]["id"], "furnace")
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
        self.assertGreater(self.game.damage_dealt, 0)  # mandatory rooms, not the optional cache

    def test_bulkhead_requires_every_enemy_and_survives_save_and_retry(self):
        self.game.new_game()
        key, x, roster = ENCOUNTERS[0]
        gate = self.game.level.bulkheads[key]
        p = self.game.player
        p.x = x - 80
        for _ in range(30):
            step(self.game, {'right'})
        self.assertLess(p.x, x - 13)
        self.assertEqual(gate['open'], 0)
        targets = [e for e in self.game.enemies if getattr(e, 'gate_room', None) == key]
        targets[0].y = 770
        self.game.update_bulkheads(1 / 60)
        self.assertEqual(targets[0].x, roster[0][1])
        self.assertEqual(targets[0].y, 640)
        for e in targets[:-1]:
            e.state = 'dying'
        self.game.update_bulkheads(1 / 60)
        self.assertFalse(gate['cleared'])
        self.game.respawn()
        self.assertEqual(sum(getattr(e, 'gate_room', None) == key for e in self.game.enemies), len(roster))
        for e in self.game.enemies:
            if getattr(e, 'gate_room', None) == key:
                e.state = 'dying'
        self.game.update_bulkheads(1.0)
        self.assertEqual(gate['open'], 1)
        self.assertTrue(self.game.save_now())
        self.game.load_game(savegame.load())
        self.assertEqual(self.game.level.bulkheads[key]['open'], 1)
        self.assertFalse(any(getattr(e, 'gate_room', None) == key for e in self.game.enemies))
        self.assertEqual(self.game.level.bulkheads[ENCOUNTERS[1][0]]['open'], 0)

    def test_context_instructions_persist_until_completed_or_left(self):
        self.game.new_game()
        for _ in range(240):
            step(self.game, set())
        self.assertIn('A / D', self.game.objective[0])
        for _ in range(8):
            step(self.game, {'right'})
        self.assertIn('move', self.game.tutorial_done)
        self.assertIsNone(self.game.objective)
        self.game.player.x = 400
        step(self.game, set())
        self.assertIn('Left click', self.game.objective[0])
        self.game.player.x = 560
        step(self.game, set())
        self.assertIn('right click', self.game.objective[0])

    def test_combat_objective_updates_counts_and_announces_open_exit(self):
        self.game.new_game()
        key, x, roster = ENCOUNTERS[0]
        self.game.player.x = x - 250
        step(self.game, set())
        self.assertIn('0/3', self.game.objective[0])
        targets = [e for e in self.game.enemies if getattr(e, 'gate_room', None) == key]
        targets[0].state = 'dying'
        step(self.game, set())
        self.assertIn('1/3', self.game.objective[0])
        for e in targets[1:]:
            e.state = 'dying'
        for _ in range(45):
            step(self.game, set())
        self.assertEqual(self.game.objective, ('Exit unlocked', 'Proceed through the bulkhead', x))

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
