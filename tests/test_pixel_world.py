import os
import unittest
from unittest.mock import Mock, patch

import pygame as pg

from hud import Fonts
from main import Game
from pixel_world import SIZE


class PixelWorldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.font.init()
        pg.display.set_mode((1280, 720))

    def setUp(self):
        self.game = Game(Mock(vol_music=.6, vol_sfx=.8), Fonts())
        self.game.new_game()
        self.screen = pg.display.get_surface()

    def test_world_is_nearest_and_does_not_replace_collision(self):
        g = self.game
        snapshot = (g.player.rect(), tuple(map(tuple,g.level.solids)), tuple(map(tuple,g.level.oneways)))
        with patch.dict(os.environ, EMBERFALL_RENDERER='pixel'), patch('hud.draw_hud'):
            g.render(self.screen, crt='off')
            doubled = pg.transform.scale(pg.transform.scale(self.screen, SIZE), self.screen.get_size())
            self.assertEqual(pg.image.tobytes(doubled,'RGB'),pg.image.tobytes(self.screen,'RGB'))
        self.assertEqual(snapshot, (g.player.rect(), tuple(map(tuple,g.level.solids)), tuple(map(tuple,g.level.oneways))))

    def test_matching_presentation_presets_keep_hud_and_game_state(self):
        g = self.game
        g.cam.x = 1715
        before = g.player.rect(), g.clock, g.player.hp
        variants = set()
        hud_crops = set()
        with patch.dict(os.environ, EMBERFALL_RENDERER='pixel'):
            for light, crt in (('original','off'), ('directional','off'), ('atmospheric','off'),
                               ('atmospheric','subtle'), ('atmospheric','strong')):
                g.render(self.screen, lighting=light, crt=crt, scene_time=1.25)
                variants.add(pg.image.tobytes(self.screen, 'RGB'))
                hud_crops.add(pg.image.tobytes(self.screen.subsurface((25,21,256,35)), 'RGB'))
        self.assertEqual(len(variants), 5)
        self.assertEqual(len(hud_crops), 1)
        self.assertEqual((g.player.rect(), g.clock, g.player.hp), before)

    def test_atmosphere_noise_wraps_and_plumes_animate(self):
        from atmosphere import Noise, plumes

        n = Noise(14)
        for x, y in ((.25, .65), (-.38, 2.75), (6.7, -2.5)):
            self.assertAlmostEqual(n.fbm(x, y), n.fbm(x + n.size, y + n.size))
        frames = plumes()
        self.assertIs(frames, plumes())
        self.assertEqual(len(frames), 24)
        for layer in (0, 1):
            self.assertNotEqual(pg.image.tobytes(frames[0][layer], 'RGBA'),
                                pg.image.tobytes(frames[10][layer], 'RGBA'))

    def test_passages_overlap_each_macro_boundary(self):
        from data import AREAS

        self.game.prepare_pixel()
        strips = self.game._pixel_world.transitions
        self.assertEqual(len(strips), len(AREAS) - 1)
        for (left, strip), (boundary, _) in zip(strips, AREAS[1:]):
            self.assertEqual(left + strip.get_width() // 2, boundary // 2)

    def test_gatehouse_masks_far_room_until_the_exit(self):
        from environment_art import PASSAGES
        from pixel_world import SIZE

        g = self.game
        g.prepare_pixel()
        world = g._pixel_world
        screen = pg.Surface(SIZE)
        marker = (220, 30, 120)
        for (x, half, _), lintel in zip(PASSAGES, g.level.passage_lintels):
            g.cam.x = 2 * (x - SIZE[0] // 2)
            center = SIZE[0] // 2
            self.assertEqual(lintel.centerx, 2 * x)
            for side in (-1, 1):
                outside = (center + side * (half + 60), 270)
                for distance, visible in ((half - 1, False), (half + 21, True)):
                    screen.fill(marker)
                    world.cover_unseen_exit(screen, g.cam, 2 * (x + side * distance))
                    self.assertEqual(screen.get_at(outside)[:3] == marker, visible)
                self.assertEqual(screen.get_at((center, 270))[:3], marker)

    def test_warden_windup_release_and_recovery_draw_distinct_poses(self):
        from game_sprites import warden

        core = (255, 190, 120)
        poses = [warden('slam', 1, core, 0), warden('slam', 1, core, 3),
                 warden('slam', 1, core, 0, True), warden('recover', 1, core)]
        self.assertEqual(len({pg.image.tobytes(frame, 'RGBA') for frame in poses}), 4)
        for frame in poses:
            self.assertGreater(frame.get_bounding_rect().top, 0)

    def test_regions_and_physical_source_animation(self):
        g = self.game
        with patch.dict(os.environ, EMBERFALL_RENDERER='pixel'):
            g.render(self.screen)
        world = g._pixel_world
        canvases = set()
        for target in (0,1700,3150,4720):
            g.cam.x = target
            canvases.add(pg.image.tobytes(world.draw(g.level,g.cam,0),'RGB'))
        self.assertEqual(len(canvases),4)
        g.cam.x=1700
        first=pg.image.tobytes(world.draw(g.level,g.cam,0),'RGB')
        second=pg.image.tobytes(world.draw(g.level,g.cam,.24),'RGB')
        self.assertNotEqual(first,second)
