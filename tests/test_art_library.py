"""Runtime art library: exporter determinism, manifest, cache and F5 reload."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import os
os.environ.setdefault('SDL_VIDEODRIVER', 'dummy')
os.environ.setdefault('SDL_AUDIODRIVER', 'dummy')
import pygame as pg

import art_assets
import scene_art
import export_art
from main import Game, dispatch_input
from hud import Fonts


class ArtLibrary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.font.init()
        pg.display.set_mode((1280, 720))

    def setUp(self):
        self.tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.root = Path(self.tmp) / 'art'
        export_art.export(self.root)
        self.enterContext(patch.object(art_assets, 'ART_DIR', self.root))
        self.enterContext(patch.object(art_assets, 'MANIFEST_PATH', self.root / 'manifest.json'))
        art_assets._LIBRARY = None
        art_assets._CACHE.clear()

    def test_export_is_deterministic(self):
        other = Path(self.tmp) / 'again'
        export_art.export(other)
        first = {p.relative_to(self.root): p.read_bytes()
                 for p in sorted(self.root.rglob('*')) if p.is_file()}
        second = {p.relative_to(other): p.read_bytes()
                  for p in sorted(other.rglob('*')) if p.is_file()}
        self.assertEqual(first, second)

    def test_manifest_ships_native_frames_durations_and_anchors(self):
        spec = json.loads((self.root / 'manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(spec['version'], art_assets.VERSION)
        for name, actor in spec['actors'].items():
            self.assertEqual(tuple(actor['anchor']), art_assets.NATIVE_ANCHOR)
            self.assertEqual(tuple(actor['display']), art_assets.DISPLAY_FRAME)
            for clip in actor['clips'].values():
                self.assertEqual(len(clip['frames']), len(clip['durations']))
                for frame in clip['frames']:
                    self.assertTrue((self.root / frame).is_file(), f'{name}/{frame}')

    def test_frames_load_lazily_and_are_cached_at_display_size(self):
        with patch.object(art_assets, 'MANIFEST_PATH', self.root / 'missing.json'):
            art_assets._LIBRARY = None
            self.assertIsNone(art_assets.frame('knight', 'idle'))
        image = art_assets.frame('knight', 'idle', weapon='blade')
        self.assertIsNotNone(image)
        self.assertEqual(image.get_size(), art_assets.DISPLAY_FRAME)
        self.assertIs(image, art_assets.frame('knight', 'idle', weapon='blade'))

    def test_looping_and_progress_clips_advance_as_declared(self):
        loop = art_assets.library().actors['knight'].clips['idle']
        self.assertTrue(loop.loop)
        self.assertEqual(loop.index(0), loop.index(loop.duration * 3 + .01))
        swing = art_assets.library().actors['knight'].clips['blade']
        self.assertTrue(swing.progress)
        self.assertEqual(swing.index(progress=0.0), 0)
        self.assertEqual(swing.index(progress=1.0), swing.count - 1)

    def test_f5_reload_is_transactional_and_keeps_serving_frames(self):
        art_assets.frame('knight', 'idle', weapon='blade')
        before = art_assets.generation()
        self.assertEqual(art_assets.reload(), before + 1)
        path = self.root / 'manifest.json'
        path.write_text('{not json', encoding='utf-8')
        with self.assertRaises(json.JSONDecodeError):
            art_assets.reload()
        self.assertEqual(art_assets.generation(), before + 1)
        self.assertIsNotNone(art_assets.frame('knight', 'idle', weapon='blade'))

    def _rewrite(self, mutate):
        path = self.root / 'manifest.json'
        spec = json.loads(path.read_text(encoding='utf-8'))
        mutate(spec)
        path.write_text(json.dumps(spec, sort_keys=True), encoding='utf-8')

    def test_frames_honour_facing_and_within_phase_progress(self):
        right = art_assets.frame('knight', 'blade_draw', facing=1, weapon='blade')
        left = art_assets.frame('knight', 'blade_draw', facing=-1, weapon='blade')
        self.assertIsNotNone(right)
        self.assertIsNotNone(left)
        self.assertEqual(right.get_size(), art_assets.DISPLAY_FRAME)
        self.assertNotEqual(pg.image.tobytes(right, 'RGBA'),
                            pg.image.tobytes(left, 'RGBA'))
        swing = art_assets.frame('knight', 'blade', facing=-1, weapon='blade',
                                 progress=1.0)
        self.assertEqual(swing.get_size(), art_assets.DISPLAY_FRAME)

    def test_warden_ships_every_state_core_and_release_variant(self):
        clips = art_assets.library().actors['warden'].clips
        for mood in ('slam', 'sweep', 'charge', 'volley', 'ring'):
            for core in (5, 6, 7, 8, 9):
                clip = clips[f'{mood}_core{core}']
                self.assertEqual(clip.count, 4)
                self.assertTrue(clip.progress)
            for core in (0, 1, 2):
                release = clips[f'{mood}_core{core}_release']
                self.assertEqual(release.count, 4)
                self.assertTrue(release.progress)
        for name in ('intro_core4', 'phase_core4', 'recover_core3'):
            self.assertIn(name, clips)
        for core in (0, 1, 2):
            approach = clips[f'approach_core{core}']
            self.assertEqual(approach.count, 4)
            self.assertFalse(approach.progress)
            self.assertIn(f'dying_core{core}', clips)
        self.assertEqual(art_assets.core_index((255, 178, 99)), 5)
        self.assertEqual(art_assets.core_index((199, 151, 255)), 9)

    def test_bad_durations_sizes_and_escaping_paths_are_rejected(self):
        path = self.root / 'manifest.json'
        good = path.read_text(encoding='utf-8')
        mutations = (
            lambda s: s['actors']['knight']['clips']['idle']['durations'].__setitem__(0, 0.0),
            lambda s: s['actors']['knight']['clips']['idle']['durations'].__setitem__(0, -1.0),
            lambda s: s['actors']['knight']['clips']['idle']['durations'].__setitem__(0, float('nan')),
            lambda s: s['actors']['knight']['clips']['idle']['frames'].__setitem__(0, '../escape.png'),
            lambda s: s['actors']['knight']['canvas'].__setitem__(0, 0),
            lambda s: s['actors']['knight']['display'].__setitem__(1, -4),
        )
        try:
            for mutate in mutations:
                with self.subTest(mutate=mutate):
                    path.write_text(good, encoding='utf-8')
                    self._rewrite(mutate)
                    with self.assertRaises(ValueError):
                        art_assets.reload()
                    self.assertIsNone(art_assets._LIBRARY)
        finally:
            path.write_text(good, encoding='utf-8')

    def test_broken_image_keeps_the_last_good_library(self):
        art_assets.frame('knight', 'idle', weapon='blade')
        before = art_assets.generation()
        path = self.root / 'knight' / 'body' / 'idle_00.png'
        saved = path.read_bytes()
        path.write_bytes(b'not a png')
        try:
            with self.assertRaises(pg.error):
                art_assets.reload()
            self.assertEqual(art_assets.generation(), before)
            self.assertIsNotNone(art_assets.frame('knight', 'idle', weapon='blade'))
        finally:
            path.write_bytes(saved)

    def test_per_clip_display_size_and_anchor_are_honoured(self):
        path = self.root / 'manifest.json'
        good = path.read_text(encoding='utf-8')
        self._rewrite(lambda s: s['actors']['knight']['clips']['idle'].update(
            display=[art_assets.DISPLAY_FRAME[0] * 2, art_assets.DISPLAY_FRAME[1] * 2],
            anchor=[96, 76]))
        try:
            art_assets.reload()
            image = art_assets.frame('knight', 'idle', weapon='blade')
            self.assertEqual(image.get_size(), (384, 312))
            self.assertEqual(art_assets.display_anchor('knight', 'idle'), (384, 304))
        finally:
            path.write_text(good, encoding='utf-8')
            art_assets._LIBRARY = None

    def test_reload_preserves_the_running_game(self):
        game = Game(Mock(vol_music=.6, vol_sfx=.8), Fonts())
        game.new_game()
        for _ in range(20):
            game.handle_key('right', True)
            game.update(1 / 60)
            game.inp.end_frame()
        player = game.player
        snapshot = (player.x, player.y, player.hp, game.state, game.cam.x, game.clock)
        art_assets.reload()
        self.assertEqual((player.x, player.y, player.hp, game.state, game.cam.x, game.clock),
                         snapshot)
        self.assertEqual(art_assets.library().actors.keys() & {'knight', 'warden'},
                         {'knight', 'warden'})

    def test_f5_live_scene_and_warden_swap_with_last_good_on_error(self):
        scene_path = Path(self.tmp) / 'scene.json'
        actors_path = self.root / 'manifest.json'
        edited = json.loads(actors_path.read_text(encoding='utf-8'))
        warden = edited['actors']['warden']['clips']['recover_core3']
        for i, color in enumerate(((24,247,48), (244,12,228))):
            image = pg.Surface((44,60),pg.SRCALPHA); image.fill(color)
            pg.image.save(image, self.root/f'hand-frame-{i}.png')
        warden.update(frames=['hand-frame-0.png','hand-frame-1.png'], durations=[.2,.8],
                      canvas=[44,60], display=[88,120], anchor=[22,60], progress=True)
        actors_path.write_text(json.dumps(edited),encoding='utf-8')
        def scene(version):
            sprite = pg.Surface((312,78),pg.SRCALPHA); sprite.fill((version,10,218))
            pg.image.save(sprite,scene_path.parent/'panel.png')
            sprite = pg.Surface((8,8),pg.SRCALPHA); sprite.fill((255,20,250))
            pg.image.save(sprite,scene_path.parent/'spark.png')
            return {'version': scene_art.VERSION, 'slots': {
                'hud/plate/312x78': {'canvas':[312,78], 'clip':{'frames':['panel.png']}},
                'fx/spark': {'canvas':[8,8], 'clip':{'frames':['spark.png']}},
            }}
        data = scene(22)
        scene_path.write_text(json.dumps(data),encoding='utf-8')
        with patch.object(scene_art,'MANIFEST_PATH',scene_path), patch.object(scene_art,'_LIBRARY',None):
            game = Game(Mock(vol_music=.6,vol_sfx=.8),Fonts()); game.new_game()
            game.player.x = game.boss.x - 170
            game.reset_view()
            game.boss_active = True
            game.boss.state, game.boss.t, game.boss.attack_name = 'recover', .35, 'slam'
            game.prepare_pixel()
            bounds = game.boss.rect().copy()
            run = game.level,game.boss,game.player,game.clock,game.boss.t
            scene(90)
            keys, buttons = set(),{}
            def reload_art():
                for kind in (pg.KEYDOWN, pg.KEYUP):
                    dispatch_input(game,pg.event.Event(kind,key=pg.K_F5),keys,buttons)
            reload_art()
            self.assertIn('reloaded',game._art_notice[0])
            self.assertEqual(game.boss.rect(),bounds)
            self.assertEqual((game.level,game.boss,game.player,game.clock,game.boss.t),run)
            view = pg.display.get_surface()
            game.render(view, lighting='original', crt='off', scene_time=0)
            self.assertEqual(view.get_at((20,35))[:3],(90,10,218))
            frame = art_assets.frame('warden','recover_core3',progress=.9)
            self.assertEqual(frame.get_size(),(88,120))
            self.assertEqual(frame.get_at((12,12))[:3],(244,12,228))
            old_world = game._pixel_world
            (scene_path.parent/'panel.png').write_bytes(b'bad png')
            generation = art_assets.generation()
            reload_art()
            self.assertIn('failed',game._art_notice[0])
            self.assertIs(game._pixel_world,old_world)
            self.assertEqual(art_assets.generation(),generation)
            self.assertEqual(scene_art.frame('hud/plate/312x78').get_at((3,3))[:3],(90,10,218))
        from hud import instrument_plate
        instrument_plate.cache_clear()


if __name__ == '__main__':
    unittest.main()
