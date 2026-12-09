import unittest

import pygame as pg

from preview_art_direction import MODES, fixture, render
from study_sprites import sprite


class ArtDirectionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.font.init()
        pg.display.set_mode((1280, 720))

    def test_character_silhouettes_share_foot_anchor(self):
        masks = []
        for kind, pose in [('knight', 0), ('knight', 1), ('knight', 2), ('wick', 2), ('bulwark', 0)]:
            s = sprite(kind, pose)
            self.assertEqual(s.get_bounding_rect().bottom, 43)
            masks.append(pg.image.tobytes(pg.mask.from_surface(s).to_surface(), 'RGB'))
        self.assertEqual(len(set(masks)), len(masks))

    def test_studies_preserve_geometry_and_are_distinct(self):
        g = fixture()
        def snapshot():
            return (g.player.x, g.player.y, g.cam.x, g.cam.y,
                    tuple((e.kind,e.x,e.y,e.state) for e in g.enemies),
                    tuple(tuple(r) for r in g.level.solids + g.level.oneways))
        original = snapshot()
        frames = []
        for mode in MODES:
            frame = render(g, mode)
            self.assertEqual(frame.get_size(), (1280, 720))
            frames.append(pg.image.tobytes(frame, 'RGB'))
            self.assertEqual(snapshot(), original)
        self.assertEqual(len(set(frames)), len(MODES))
