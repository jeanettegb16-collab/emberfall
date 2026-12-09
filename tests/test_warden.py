"""The encounter driver observes tells and uses the normal gameplay input path."""
import random
import unittest

import combat
import savegame
from test_level_progression import LevelProgression, run_route, step
from data import ARENA_START


def duel(game, observe=lambda g: None):
    p = game.player
    seen = set()
    dodged = set()
    for frame in range(4800):
        b = game.boss
        dx = b.x - p.x
        distance = abs(dx)
        toward = 'right' if dx > 0 else 'left'
        away = 'left' if dx > 0 else 'right'
        keys = set()
        if game.state == 'play':
            if p.wkey != 'hammer':
                keys.add('w1')
            if b.state == 'telegraph':
                seen.add((b.phase, b.attack_name))
                tag = (b.phase, b.pattern_idx)
                if b.attack_name in ('slam', 'charge'):
                    if b.t < (.26 if b.attack_name == 'charge' else .18) and tag not in dodged:
                        keys.add('jump')
                        dodged.add(tag)
                    if tag in dodged:
                        keys.add('jump')
                elif b.attack_name in ('ring', 'volley'):
                    if b.t < .19 and tag not in dodged:
                        keys.update((toward, 'dash'))
                        dodged.add(tag)
                elif b.attack_name == 'sweep':
                    if b.t < .13 and tag not in dodged:
                        keys.update((toward, 'dash'))
                        dodged.add(tag)
            elif b.state == 'attack' and b.attack_name in ('slam', 'charge'):
                if (b.phase, b.pattern_idx) in dodged:
                    keys.add('jump')
            elif b.state == 'recover':
                if distance > 90 or p.facing * dx < 0:
                    keys.add(toward)
                if distance < 109 and p.on_ground and p.facing * dx > 0 and b.t > .4 and frame % 5 < 2:
                    keys.add('heavy')
            elif b.state in ('intro', 'phase', 'approach') and distance > 166:
                keys.add(toward)
        step(game, keys)
        observe(game)
        if game.state in ('victory', 'gameover'):
            break
    return seen


class WardenEncounter(unittest.TestCase):
    setUpClass = classmethod(LevelProgression.setUpClass.__func__)
    setUp = LevelProgression.setUp

    def test_warden_defeated_from_new_game_with_normal_inputs(self):
        random.seed(15)
        run_route(self.game, True)
        self.assertTrue(self.game.boss_active)
        seen = duel(self.game)
        self.assertEqual(self.game.state, 'victory', (self.game.player.hp, self.game.boss.hp, seen))
        self.assertEqual({phase for phase, _ in seen}, {1, 2, 3})
        self.assertEqual({attack for _, attack in seen}, {'slam', 'sweep', 'volley', 'charge', 'ring'})
        self.assertTrue(savegame.load()['boss_dead'])

    def test_guarded_hits_do_not_interrupt_and_recovery_rewards_same_swing(self):
        run_route(self.game, True)
        boss = self.game.boss
        p = self.game.player
        p.start_attack('heavy')
        boss.state, boss.attack_name, boss.t, boss.invuln_t = 'telegraph', 'slam', .5, 0
        hp = boss.hp
        combat._apply_hit(p, boss, self.game)
        guarded = hp - boss.hp
        self.assertEqual((boss.state, boss.t, boss.hitstun), ('telegraph', .5, 0))
        boss.state = 'recover'
        hp = boss.hp
        combat._apply_hit(p, boss, self.game)
        self.assertGreater(hp - boss.hp, guarded * 4)

    def test_death_and_confirm_retry_from_final_brazier(self):
        run_route(self.game, False, fight_lower=False)
        for _ in range(2600):
            p, b = self.game.player, self.game.boss
            step(self.game, {'right'} if p.x < b.x - 24 else set())
            if self.game.state == 'gameover':
                break
        self.assertEqual(self.game.state, 'gameover')
        self.assertEqual(self.game.deaths, 1)
        self.game.handle_key('confirm', True)
        self.assertTrue(self.game.player.x < ARENA_START)
        self.assertEqual(self.game.player.hp, self.game.player.max_hp)
        self.assertEqual(self.game.boss.hp, self.game.boss.max_hp)
        self.assertFalse(self.game.boss_active)
        self.assertFalse(self.game.projectiles)

    def test_leaving_sill_resets_encounter_and_shots(self):
        run_route(self.game, True)
        original = self.game.boss
        for _ in range(40):
            step(self.game, {'left'})
            if not self.game.boss_active:
                break
        self.assertFalse(self.game.boss_active)
        self.assertIsNot(self.game.boss, original)
        self.assertEqual(self.game.boss.state, 'intro')
        self.assertFalse(any(shot['src'] is original for shot in self.game.projectiles))


# Import the helper class without rediscovering its tests in this module.
del LevelProgression
