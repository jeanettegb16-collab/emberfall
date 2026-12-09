import os
import unittest

os.environ.setdefault('SDL_VIDEODRIVER','dummy')
import pygame as pg

from foundry_lighting import Foundry, Light, radial, response
from preview_foundry import fixture, render_at


class FoundryLightingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pg.display.init()
        pg.font.init()
        cls.screen=pg.display.set_mode((1280,720))
        cls.g=fixture()
        cls.scene=Foundry(cls.g.level)

    def test_falloff_and_shadow_projection(self):
        patch=radial(10,(240,170,95))
        self.assertEqual(patch.get_at((10,10))[:3],(240,170,95))
        self.assertEqual(patch.get_at((20,10))[:3],(0,0,0))
        self.scene.low.fill('black')
        light=Light(700,430,180,(255,255,255))
        self.scene._light_field(self.scene.low,(light,))
        self.assertLess(self.scene.low.get_at((620//4,430//4)).r,
                        self.scene.low.get_at((780//4,430//4)).r)

    def test_two_materials_respond_to_direction(self):
        for name in ('fractured_stone','forged_steel'):
            self.assertNotEqual(pg.image.tobytes(response(name,19,0),'RGB'),
                                pg.image.tobytes(response(name,19,6),'RGB'))

    def test_cache_matches_recomputed_static_light(self):
        cam=self.g.cam
        self.scene.stage='lighting'
        self.scene.cached_static=True
        self.scene.draw(self.screen,cam,1.72)
        cached=pg.image.tobytes(self.screen,'RGB')
        self.scene.cached_static=False
        try:
            self.scene.draw(self.screen,cam,1.72)
            self.assertEqual(cached,pg.image.tobytes(self.screen,'RGB'))
        finally:
            self.scene.cached_static=True

    def test_four_stages_leave_fixture_geometry_and_positions_unchanged(self):
        g=self.g
        before=(g.cam.x,g.player.x,g.player.y,tuple(e.x for e in g.enemies),tuple(r.copy() for r in g.level.solids))
        frames=set()
        for mode in self.scene.MODES:
            self.scene.stage=mode
            render_at(g,self.scene,self.screen,1.72)
            frames.add(pg.image.tobytes(self.screen,'RGB'))
        self.assertEqual(len(frames),4)
        self.assertEqual(before,(g.cam.x,g.player.x,g.player.y,tuple(e.x for e in g.enemies),tuple(g.level.solids)))
