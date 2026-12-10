"""Batch I release corrections: input, camera, save contract and SDL lifecycle."""
import os
import random
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame as pg

import combat
import hud
from data import WORLD_W
from hud import Fonts, rank_badges
from level import camera_shake, make_camera
from main import Game, dispatch_input, main as sdl_main
import savegame
from test_level_progression import run_route, step


class ReleaseCorrections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.font.init()
        pg.display.set_mode((1280, 720))

    @classmethod
    def tearDownClass(cls):
        pg.display.init()
        pg.font.init()

    def setUp(self):
        random.seed(15)
        self.game = Game(Mock(vol_music=.6, vol_sfx=.8), Fonts())
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(savegame, 'SAVE_PATH', Path(temp) / 'save.json'))

    # ------------------------------------------------------------- input ---
    def test_new_game_spawns_grounded_with_a_fresh_camera(self):
        self.game.new_game()
        self.assertTrue(self.game.player.on_ground)
        self.assertEqual(self.game.cam.x, 0.0)
        self.assertEqual(camera_shake, [0.0, 0.0])

    def test_jump_pressed_during_a_dash_fires_when_the_dash_ends(self):
        self.game.new_game()
        p = self.game.player
        p.stamina = p.max_stamina
        self.game.handle_key('dash', True)
        self.game.update(1 / 60)
        self.game.inp.end_frame()
        self.assertGreater(p.dash_t, 0.0)
        self.game.handle_key('jump', True)
        self.game.update(1 / 60)
        self.game.inp.end_frame()
        self.assertGreater(p.dash_t, 0.0)              # still dashing
        self.assertEqual(p.vy, 0.0)                    # the dash still owns the launch
        self.assertTrue(p.dash_jump)                   # press retained, not eaten
        self.assertNotIn(('jump',), [c.args for c in self.game.audio.sfx.call_args_list])
        for _ in range(14):
            self.game.update(1 / 60)
            self.game.inp.end_frame()
        self.assertLess(p.vy, -300)                    # the retained press launched
        self.assertEqual(p.jumps, 0)

    def test_dash_without_jump_stays_grounded_on_the_catwalk(self):
        self.game.new_game()
        p = self.game.player
        p.x, p.y = 2000., 476.99
        p.on_ground = True
        self.game.handle_key('dash', True)
        for _ in range(13):
            self.game.update(1 / 60)
            self.game.inp.end_frame()
            self.assertTrue(p.on_ground)
        self.assertFalse(p.dash_jump)
        self.assertAlmostEqual(p.y, 476.99)

    def test_sprint_brakes_and_reverses_within_three_frames(self):
        for keys in (set(), {'left'}):
            with self.subTest(keys=keys):
                self.game.new_game()
                for _ in range(16):
                    step(self.game, {'right'})
                p = self.game.player
                self.assertEqual(p.vx, 340)
                start = p.x
                for _ in range(3):
                    step(self.game, keys)
                self.assertLessEqual(p.x - start, 6)
                if keys:
                    self.assertLess(p.vx, 0)
                    self.assertEqual(p.facing, -1)
                else:
                    self.assertEqual(p.vx, 0)

    def test_air_steering_and_immediate_landing_brake(self):
        self.game.new_game()
        p = self.game.player
        for _ in range(16):
            step(self.game, {'right'})
        for _ in range(10):
            step(self.game, {'left', 'jump'})
        self.assertFalse(p.on_ground)
        self.assertLess(p.vx, 0)
        for _ in range(75):
            step(self.game, {'right', 'jump'})
            if p.on_ground:
                break
        self.assertTrue(p.on_ground)
        self.assertGreater(p.land_pose_t, 0)
        start = p.x
        for _ in range(3):
            step(self.game, set())
        self.assertEqual(p.vx, 0)
        self.assertLessEqual(p.x - start, 6)

    def test_distance_drives_steps_but_committed_attacks_do_not(self):
        self.game.new_game()
        p = self.game.player
        start = p.x
        for _ in range(12):
            step(self.game, {'right'})
        self.assertAlmostEqual(p.walk_phase, (p.x - start) / 46)
        before = self.game.audio.sfx.call_args_list.count(unittest.mock.call('step'))
        self.assertGreater(before, 0)
        step(self.game, {'right', 'w2', 'heavy'})
        self.assertEqual(p.vx, 0)
        top_speed = 0
        recovery = []
        while p.atk:
            step(self.game, set())
            top_speed = max(top_speed, p.vx)
            if p.atk and p.atk['phase'] == 'recovery':
                recovery.append(p.vx)
        self.assertEqual(top_speed, 430)
        self.assertEqual(recovery[-1], 0)
        self.assertEqual(self.game.audio.sfx.call_args_list.count(unittest.mock.call('step')), before)

    def test_mouse_chord_is_exclusive_and_releases_original_action(self):
        self.game.new_game()
        keys, buttons = set(), {}
        def send(kind, **args):
            dispatch_input(self.game, pg.event.Event(kind, args), keys, buttons)

        send(pg.KEYDOWN, key=pg.K_LCTRL)
        send(pg.MOUSEBUTTONDOWN, button=1, pos=(600, 100))
        self.assertNotIn('light', self.game.inp.buf)
        self.game.update(1 / 60)
        self.assertEqual(self.game.player.atk['kind'], 'heavy')
        send(pg.KEYUP, key=pg.K_LCTRL)
        send(pg.MOUSEBUTTONUP, button=1, pos=(600, 100))
        self.assertNotIn('heavy', self.game.inp.held)
        send(pg.MOUSEBUTTONDOWN, button=1, pos=(600, 100))
        self.assertIn('light', self.game.inp.held)
        send(pg.WINDOWFOCUSLOST)
        self.assertFalse(self.game.inp.held or self.game.inp.buf or keys or buttons)

    def test_guard_suppresses_competing_actions_and_covers_only_front(self):
        self.game.new_game()
        p = self.game.player
        keys, buttons = set(), {}
        def send(kind, **args):
            dispatch_input(self.game, pg.event.Event(kind, args), keys, buttons)

        send(pg.MOUSEBUTTONDOWN, button=3, pos=(700, 400))
        send(pg.MOUSEBUTTONDOWN, button=1, pos=(700, 400))
        for key in (pg.K_w, pg.K_LSHIFT, pg.K_e):
            send(pg.KEYDOWN, key=key)
        self.game.update(1 / 60)
        self.assertTrue(p.guarding and p.on_ground)
        self.assertIsNone(p.atk)
        self.assertEqual((p.weapon_idx, p.dash_t > 0), (0, False))
        hit = p.rect()
        self.assertTrue(combat.enemy_hit_player(self.game, Mock(x=p.x + 5), 18, hit))
        self.assertEqual(p.hp, p.max_hp)
        self.assertLess(p.stamina, p.max_stamina)
        p.invuln = 0
        self.assertTrue(combat.enemy_hit_player(self.game, Mock(x=p.x + 5), 18, hit, incoming=-10))
        self.assertLess(p.hp, p.max_hp)
        send(pg.MOUSEBUTTONUP, button=3, pos=(700, 400))
        self.game.update(1 / 60)
        self.assertIsNone(p.atk)

    def test_s_crouches_on_solid_and_drops_oneway_without_recatch(self):
        self.game.new_game()
        p = self.game.player
        step(self.game, {'crouch'})
        self.assertTrue(p.crouching and p.on_ground)
        self.assertLess(p.hurtbox().height, p.rect().height)
        step(self.game, set())
        p.x, p.y = 2000., 476.99
        step(self.game, {'crouch'})
        self.assertFalse(p.on_ground)
        self.assertGreater(p.y, 477)
        for _ in range(40):
            step(self.game, {'crouch'})
        self.assertTrue(p.crouching and p.on_ground)
        self.assertAlmostEqual(p.y, 639.99)

    def test_arc_has_independent_budget_and_delayed_recharge(self):
        self.game.new_game()
        p = self.game.player
        step(self.game, {'w3', 'heavy'})
        self.assertEqual((p.wkey, p.energy, p.stamina), ('arc', 58, 100))
        for _ in range(50):
            step(self.game, set())
        self.assertEqual(p.energy, 58)
        self.assertIsNone(p.atk)
        step(self.game, {'heavy'})
        for _ in range(50):
            step(self.game, set())
        step(self.game, {'light'})
        self.assertIsNone(p.atk)
        self.assertEqual(p.energy, 16)
        self.assertGreater(p.energy_denied, 0)
        for _ in range(65):
            step(self.game, set())
        self.assertGreater(p.energy, 16)
        self.game.respawn()
        self.assertEqual(p.energy, 100)
        self.assertFalse(self.game.projectiles)

    def test_arc_sweep_uses_world_aim_and_walls_precede_targets(self):
        from enemies import Enemy

        self.game.new_game()
        p = self.game.player
        p.x, self.game.cam.x = 1800, 1200
        self.game.inp.pointer = (500, 550)
        self.assertLess(p.arc_aim(self.game.inp.pointer)[0], 0)
        self.assertLess(p.arc_aim(self.game.inp.pointer)[1], 0)
        e = Enemy('ashling', 400, 640)
        self.game.enemies = [e]
        p.x, self.game.cam.x = 120, 0
        self.game.inp.pointer = (400, 606)
        step(self.game, {'w3', 'light'})
        combat.fire_arc(p, self.game, p.atk)
        shot = self.game.projectiles.pop()
        p.atk = None
        p.weapon_idx = 1
        wall = pg.Rect(230, 580, 8, 60)
        self.game.level.solids.append(wall)
        self.assertTrue(combat.advance_arc(self.game, shot.copy(), .45))
        self.assertEqual(e.hp, e.max_hp)
        self.game.level.solids.remove(wall)
        self.assertTrue(combat.advance_arc(self.game, shot, .45))
        self.assertLess(e.hp, e.max_hp)
        self.assertEqual(p.hp, p.max_hp)

    # ------------------------------------------------------------ camera ---
    def test_continue_at_the_furnace_opens_with_the_camera_on_the_player(self):
        self.game.load_game({'checkpoint': 2, 'checkpoint_id': 'furnace',
                             'sparks': 10, 'taken': []})
        p = self.game.player
        self.assertAlmostEqual(p.x, 11870.0)
        self.assertAlmostEqual(self.game.cam.x,
                               max(0.0, min(WORLD_W - 1280, p.x - 640 + p.facing * 70)))
        self.assertGreater(self.game.cam.x, 4000)
        self.assertEqual(camera_shake, [0.0, 0.0])

    def test_shake_is_bounded_to_its_request_and_not_shared_between_cameras(self):
        a, b = make_camera(), make_camera()
        a.shake(8, .6)
        for _ in range(6):
            a.update(0.0, 1 / 60)
        self.assertLessEqual(abs(camera_shake[0]), 8)
        self.assertEqual(a.shake_xy, camera_shake)
        self.assertEqual(b.shake_xy, [0.0, 0.0])       # never touched by a
        a.settle()
        self.assertEqual(a.shake_xy, [0.0, 0.0])

    # --------------------------------------------------- run lifecycle ---
    def test_victory_starts_a_fresh_run_and_gameover_retries(self):
        self.game.new_game()
        self.game.boss_active = True
        self.game._boss_done = True
        self.game.state = 'victory_seq'
        self.game.victory_t = 0.0
        self.game.update(1 / 60)
        self.assertEqual(self.game.state, 'victory')
        self.assertTrue(savegame.load()['boss_dead'])
        self.game.handle_key('confirm', True)
        self.assertEqual(self.game.state, 'play')
        self.assertFalse(self.game._boss_done)
        self.assertIsNotNone(self.game.boss)
        self.assertTrue(savegame.load()['boss_dead'])  # save untouched until a brazier
        self.game.deaths = 3
        self.game.state = 'gameover'
        self.game.handle_key('confirm', True)
        self.assertEqual(self.game.state, 'play')
        self.assertEqual(self.game.deaths, 3)          # retry keeps the run

    def test_prepare_pixel_builds_once_and_render_reuses_it(self):
        self.game.new_game()
        self.assertIsNone(self.game._pixel_world)
        self.assertTrue(self.game.prepare_pixel())
        built = self.game._pixel_world
        self.assertIsNotNone(built)
        self.assertFalse(self.game.prepare_pixel())
        with patch.dict(os.environ, EMBERFALL_RENDERER='pixel'), patch('hud.draw_hud'):
            self.game.render(pg.display.get_surface())
        self.assertIs(self.game._pixel_world, built)

    # -------------------------------------------------------------- save ---
    def test_crt_choice_persists_without_altering_progress(self):
        with patch.dict(os.environ, EMBERFALL_CRT=''):
            game = Game(self.game.audio, self.game.fonts)
            self.assertEqual(game.crt_style, 'subtle')
            game.new_game()
            self.assertTrue(game.save_now())
            snapshot = savegame.SAVE_PATH.read_bytes()
            settings = hud.SettingsScreen(game.audio, game)
            settings.handle('up')
            settings.handle('right')
            self.assertEqual(game.crt_style, 'strong')
            self.assertEqual(Game(game.audio, game.fonts).crt_style, 'strong')
            settings.mouse_down(*settings.crt_row().center)
            self.assertEqual(savegame.load_crt(), 'off')
            self.assertEqual(savegame.SAVE_PATH.read_bytes(), snapshot)

    def test_invalid_saves_are_rejected_and_never_enable_continue(self):
        payloads = ['[]', '7', '"gate"', 'null', '{}', '{"sparks": 5}',
                    '{"sparks": "5", "hp": 1, "upgrades": {}, "relics": [],'
                    ' "sparks_earned": 0, "deaths": 0, "checkpoint_id": "gate",'
                    ' "taken": [], "boss_dead": false}']
        for payload in payloads:
            with self.subTest(payload=payload):
                savegame.SAVE_PATH.write_text(payload)
                self.assertIsNone(savegame.load())
                self.assertFalse(savegame.exists())
        self.game.new_game()
        self.assertTrue(savegame.save(self.game.collect_save()))
        self.assertTrue(savegame.exists())
        self.assertEqual(savegame.load()['checkpoint_id'], 'gate')

    def test_legacy_snapshot_loads_via_title_continue(self):
        self.game.new_game()
        old = self.game.collect_save()
        old.pop('checkpoint_id')
        old.pop('encounter_rewards')
        old.update(checkpoint=5, sparks=71, taken=['rw', 'c1'])
        self.assertTrue(savegame.save(old))
        self.game.handle_key('esc', True)
        for _ in range(5):
            self.game.handle_key('down', True)
        self.game.handle_key('confirm', True)
        # Install the pre-Batch B snapshot after the save-and-quit writes its own.
        self.assertTrue(savegame.save(old))
        self.game.handle_key('down', True)
        self.game.handle_key('confirm', True)
        self.assertEqual(self.game.collect_save()['checkpoint_id'], 'furnace')
        self.assertEqual(self.game.player.sparks, 71)
        self.assertIn('swift', self.game.relics)

    def test_save_is_atomic_and_keeps_the_previous_file_on_failure(self):
        self.game.new_game()
        first = self.game.collect_save()
        self.assertTrue(savegame.save(first))
        before = savegame.SAVE_PATH.read_text(encoding='utf-8')
        with patch.object(savegame.os, 'replace', side_effect=OSError):
            self.assertFalse(savegame.save(dict(first, sparks=999)))
        self.assertEqual(savegame.SAVE_PATH.read_text(encoding='utf-8'), before)
        self.assertEqual(list(savegame.SAVE_PATH.parent.iterdir()), [savegame.SAVE_PATH])
        self.assertEqual(savegame.load()['sparks'], first['sparks'])

    def test_failed_save_stays_visible_and_does_not_quit_to_title(self):
        self.game.new_game()
        self.game.state = 'pause'
        for _ in range(5):
            self.game.handle_key('down', True)
        self.assertEqual(self.game._pause_menu.sel, 5)
        with patch.object(savegame, 'save', return_value=False):
            self.game.handle_key('confirm', True)
        self.assertEqual(self.game.state, 'pause')
        self.assertIn('Save failed', self.game._pause_notice)
        self.game.render(pg.display.get_surface())     # notice draws without error
        with patch.object(savegame, 'save', return_value=True):
            self.game.handle_key('confirm', True)
        self.assertEqual(self.game.state, 'menu')

    def test_earned_sparks_buy_a_forge_upgrade_and_survive_continue(self):
        run_route(self.game, upper=True)
        sparks = self.game.player.sparks
        upgraded_max = self.game.player.max_hp + 20
        self.game.handle_key('esc', True)
        self.game.handle_key('down', True)
        self.game.handle_key('confirm', True)
        self.assertIsInstance(self.game.sub, hud.ForgeScreen)
        self.game.handle_key('confirm', True)
        self.assertEqual((self.game.upgrades['vitality'], self.game.player.max_hp), (1, upgraded_max))
        self.assertEqual(self.game.player.sparks, sparks - 150)
        self.game.handle_key('esc', True)
        for _ in range(4):
            self.game.handle_key('down', True)
        self.game.handle_key('confirm', True)
        self.assertEqual(self.game.state, 'menu')
        self.game.handle_key('down', True)
        self.game.handle_key('confirm', True)
        self.assertEqual((self.game.upgrades['vitality'], self.game.player.max_hp), (1, upgraded_max))
        self.assertEqual(self.game.player.sparks, sparks - 150)

    def test_forge_rank_badges_do_not_overlap(self):
        rects = rank_badges(390, 100, 4)
        self.assertEqual(len(rects), 4)
        for a, b in zip(rects, rects[1:]):
            self.assertFalse(a.colliderect(b))
        self.game.new_game()
        self.game.upgrades = {'vitality': 3, 'edge': 3, 'breath': 2, 'guard': 2}
        self.game.state = 'pause'
        self.game.sub = hud.ForgeScreen(self.game)
        self.game.render(pg.display.get_surface())

    # --------------------------------------------------------- sdl loop ---
    def test_sdl_main_starts_and_shuts_down_through_the_real_event_queue(self):
        pg.event.pump()
        pg.event.post(pg.Event(pg.QUIT))
        self.assertEqual(sdl_main(), 0)
        self.assertFalse(pg.get_init())
        self.assertIsNone(pg.mixer.get_init())
        pg.display.init()
        pg.font.init()
        pg.display.set_mode((1280, 720))


if __name__ == '__main__':
    unittest.main()
