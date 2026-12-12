"""Cached world-space tungsten fixtures and an optional display finish."""
from functools import lru_cache
import math
import os
import random

import pygame as pg

from data import AREAS, BOSS_X, VIEW_H, VIEW_W, WORLD_W
from atmosphere import drifting_mist
import scene_art

ADD, MUL = pg.BLEND_RGB_ADD, pg.BLEND_RGB_MULT
AMBIENT = (76, 88, 111)
LIGHTING = ('original', 'directional', 'atmospheric')
CRT = ('off', 'subtle', 'strong')


def preset(variable, override, options, default):
    value = override if override is not None else os.environ.get(variable, default)
    value = value.lower()
    return value if value in options else default


# Native world coordinates: fixture x/y, landing plane, floor half-width, strength.
# Leave the Foundry basin between pools; light the catwalk and its exit separately.
LAMPS = (
    (818, 107, 320, 78, .94), (1005, 69, 238, 67, 1.00),
    (1161, 106, 238, 54, .91), (1307, 141, 272, 52, .85),
    (1375, 109, 320, 68, .96),
    (1642, 99, 278, 56, .78), (1807, 79, 236, 55, .84),
    (2017, 111, 320, 67, .74), (2124, 118, 320, 51, .89),
    (2332, 115, 320, 72, .95), (2478, 81, 320, 89, .94),
    (2755, 106, 320, 65, .84),                      # condenser valves
    (3064, 88, 287, 51, .78), (3274, 65, 208, 69, .96),  # lift catwalks
    (3532, 153, 320, 54, .70),
    (3738, 82, 320, 84, .98), (4048, 112, 320, 75, .95), # manifold firing lanes
    (4373, 149, 320, 56, .75), (4581, 72, 221, 64, 1.),  # inspection cache
    (4820, 115, 277, 66, .87),
    (5108, 104, 320, 83, .91), (5455, 86, 320, 96, 1.),
    (5687, 149, 320, 62, .80), (5950, 117, 320, 76, .86),
    (BOSS_X//2, 62, 320, 128, 1.), (6500, 116, 320, 71, .83),
)


def smooth(v):
    v = max(0., min(1., v))
    return v * v * (3 - 2 * v)


@lru_cache(maxsize=24)
def lamp_maps(height, width, strength):
    """Angle feather, distance falloff, elliptical landing, and near-source halo.

    Compute once at quarter resolution and interpolate the result. Rendering
    always composites at the game's native pixel resolution.
    """
    pad = 16
    w, h = 2 * (width + pad), height + 2 * pad
    low_w, low_h = (w + 3)//4, (h + 3)//4
    direct, air = bytearray(), bytearray()
    for iy in range(low_h):
        y = iy * (h-1) / (low_h-1) - pad
        t = y / height
        spread = 5 + width * max(0., t)
        for ix in range(low_w):
            x = ix * (w-1) / (low_w-1) - w/2
            angle = smooth((1 - abs(x) / spread) / .48)
            inside = 0 <= y <= height
            # The broad impact pool needs a stronger value than the air shaft.
            pool = smooth(1 - math.hypot(x/(width*.94), (y-height)/16))
            bounce = smooth(1 - math.hypot(x/(width*1.19), (y-height)/34))
            glow = smooth(1 - math.hypot(x/16, y/16))
            cone = angle * (.57 + .43*smooth(t)) if inside else 0
            d = strength * min(1., .92*cone + .96*pool + .15*bounce + .76*glow)
            direct.extend(round(d*c) for c in (221, 167, 101))
            # A gently layered shaft, strongest near the fixture, visible in air only.
            mist = strength * angle * smooth(y/13) * smooth((height-y)/22) * (1-.34*t) if inside else 0
            ribs = .86 + .14*math.cos(x/max(5,spread)*15)
            air.extend(round(c*(mist*ribs + .34*glow)) for c in (26, 19, 11))
    def expand(raw):
        return pg.transform.smoothscale(pg.image.frombytes(bytes(raw), (low_w, low_h), 'RGB'), (w, h)).convert()
    return expand(direct), expand(air)


class Tungsten:
    def __init__(self, level, size):
        self.size = size
        atlas = (WORLD_W//2, size[1]+24)
        self.direct = pg.Surface(atlas).convert()
        self.air = pg.Surface(atlas).convert()
        self.fixtures = pg.Surface(atlas, pg.SRCALPHA).convert_alpha()
        self.silhouettes = pg.Surface(atlas, pg.SRCALPHA).convert_alpha()
        # Baked hardware replaces the drawn rig; the light field stays dynamic.
        baked_fixtures = scene_art.frame("tungsten/fixtures")
        baked_silhouettes = scene_art.frame("tungsten/silhouettes")
        if baked_fixtures is not None:
            self.fixtures.blit(baked_fixtures, (0, 0))
        if baked_silhouettes is not None:
            self.silhouettes.blit(baked_silhouettes, (0, 0))
        self.direct.fill(AMBIENT)
        self.air.fill((0, 0, 0))
        self.dust = []
        self.scatter = pg.Surface(size).convert()
        self.density = pg.Surface(size).convert()
        self.fog_profile = pg.Surface((atlas[0], 1)).convert()
        self.fog_view = pg.Surface((size[0], 1)).convert()
        self.fog_gain = pg.Surface(size).convert()
        strengths = (76, 235, 151, 255)
        for x in range(atlas[0]):
            density = strengths[0]
            for i, (boundary, _) in enumerate(AREAS[1:]):
                density += (strengths[i+1]-strengths[i]) * smooth((x-boundary/2+90)/180)
            value = round(density)
            self.fog_profile.set_at((x,0),(value,value,value))
        geometry = [pg.Rect(r.x//2, r.y//2, r.w//2, r.h//2) for r in (*level.solids, *level.oneways)]
        rng = random.Random(294)
        for x, y, floor, width, strength in LAMPS:
            direct, air = lamp_maps(floor-y, width, strength)
            left, top = x-direct.get_width()//2, y-16
            # Column masks follow actual ledges/floors, including floating catwalks.
            # Keep a few pixels of the lit top face; don't spill through the deck.
            shadow = {}
            for xx in range(max(0,left), min(atlas[0],left+direct.get_width())):
                blockers = [r.top for r in geometry if r.left <= xx < r.right and y < r.top <= floor+15]
                cutoff = min(blockers, default=floor+13)
                shadow[xx] = cutoff
                self.direct.blit(direct, (xx,top), (xx-left,0,1,cutoff-top+4), special_flags=ADD)
                self.air.blit(air, (xx,top), (xx-left,0,1,cutoff-top), special_flags=ADD)
            if baked_fixtures is None:
                self.fixture(x, y, width > 75)
            for _ in range(8):
                self.dust.append((x, y, floor, width, rng.uniform(.2,.92), rng.uniform(-.63,.63),
                                  rng.random()*math.tau, shadow))
        # Low-value near-field framing; no overlay over traversal surfaces or HUD.
        if baked_silhouettes is None:
            self._near_field()
        # Open-air sky keeps directional daylight, without a ceiling rig.
        self.direct.fill((207, 214, 221), (0, 0, AREAS[1][0]//2-76, atlas[1]))
        if baked_silhouettes is None:
            self.landmarks()

    def _near_field(self):
        s = self.silhouettes
        for x, height, facing in ((719,136,1), (1471,176,-1),
                                  (2262,167,1), (2965,193,-1),
                                  (3011,159,1), (3578,155,-1), (4199,193,1), (4982,164,-1),
                                  (5650,173,1), (6030,188,-1), (6550,211,-1)):
            p = [(x,0),(x+34*facing,0),(x+31*facing,height-35),(x+19*facing,height-26),
                 (x+21*facing,height-12),(x+8*facing,height),(x,height+7)]
            pg.draw.polygon(s,(17,17,25,216),p)
            pg.draw.lines(s,(61,53,56,135),False,p[1:5],2)

    def landmarks(self):
        s = self.silhouettes
        # Remains of a portcullis at the Gate; the exposed torn teeth differ
        # from the Foundry hoists and the Furnace's heavy suspension ribs.
        for strip in (((72,102),(88,70),(166,58),(210,81),(230,123)),
                      ((73,116),(93,85),(167,73),(200,95),(216,134))):
            pg.draw.lines(s,(34,36,44,200),False,strip,7)
            pg.draw.lines(s,(83,78,74,129),False,strip,1)
        for x, bottom in ((96,127),(105,135),(117,116),(124,102),(188,106),(198,120)):
            pg.draw.polygon(s,(32,35,43,220),((x-2,87),(x+2,87),(x+2,bottom-4),(x-1,bottom)))
        # The arena is framed as a pressure vessel, with diagonals that point
        # toward the Warden rather than another procession of masonry arches.
        for side in (-1,1):
            x = BOSS_X//2 + side*140
            rib = ((x+side*34,8),(x,62),(x+side*14,86),(x+side*62,114),(x+side*70,152))
            pg.draw.lines(s,(24,21,28,231),False,rib,13)
            pg.draw.lines(s,(111,76,57,160),False,rib,2)
            for x, y in rib[1:-1]:
                pg.draw.rect(s,(40,31,32,240),(x-8,y-5,16,10),2)
                pg.draw.rect(s,(116,81,63,172),(x-4,y-2,2,2))

    def fixture(self, x, y, broad):
        s = self.fixtures
        span = 17 if broad else 11
        pg.draw.line(s, (25,25,30), (x,0), (x,y-8), 3)
        for yy in range(y-13, 9, -12):
            pg.draw.rect(s, (65,61,59), (x-2,yy,4,5), 1)
        pg.draw.polygon(s, (33,30,29), ((x-4,y-11),(x+4,y-11),(x+span,y-1),(x-span,y-1)))
        pg.draw.line(s, (104,84,61), (x-span+2,y-3),(x+span-2,y-3), 2)
        pg.draw.line(s, (219,138,67), (x-span+1,y),(x+span-1,y), 3)
        pg.draw.line(s, (255,223,156), (x-span+4,y),(x+span-4,y))
        pg.draw.line(s, (255,248,221), (x-span//2,y),(x+span//2,y))

    @staticmethod
    def visible(surf, atlas, ox, oy, flags=0):
        clip = pg.Rect(ox, oy, *surf.get_size()).clip(atlas.get_rect())
        surf.blit(atlas, (clip.x-ox,clip.y-oy), clip, special_flags=flags)

    def atmosphere(self, scene, ox, oy, t):
        self.density.fill((0, 0, 0))
        drifting_mist(self.density, ox, oy, t)
        self.fog_view.fill((202, 202, 202))
        self.visible(self.fog_view, self.fog_profile, ox, 0)
        pg.transform.scale(self.fog_view, self.size, self.fog_gain)
        self.density.blit(self.fog_gain, (0, 0), special_flags=MUL)
        scene.blit(self.density, (0, 0), special_flags=ADD)
        self.density.fill((187, 180, 167), special_flags=ADD)
        self.scatter.fill((0, 0, 0))
        self.visible(self.scatter, self.air, ox, oy)
        self.scatter.blit(self.density, (0, 0), special_flags=MUL)
        scene.blit(self.scatter, (0, 0), special_flags=ADD)
        for x, y, floor, width, f, slope, phase, shadow in self.dust:
            if x + width < ox or x - width >= ox+self.size[0]:
                continue
            h = (f + t*.026) % .78 + .10
            xx = round(x + h*width*slope + math.sin(phase+t*.70)*5) - ox
            yy = round(y + h*(floor-y)) - oy
            a = smooth(min(h,.88-h)*17)
            if 0 <= xx < self.size[0] and 0 <= yy < self.size[1] and a > .25 and yy+oy < shadow.get(xx+ox, floor):
                # Dim drifting motes, never random screen noise.
                scene.fill((round(21*a),round(14*a),round(7*a)), (xx,yy,1,1), special_flags=ADD)


@lru_cache(maxsize=2)
def crt_mask(style):
    """One cached native-display mask. HUD/text are composited after it."""
    strong = style == 'strong'
    mask = pg.Surface((VIEW_W, VIEW_H)).convert()
    # Smooth edge rolloff/full raster sampled at small grid then interpolated.
    vignette = pg.Surface((80,45)).convert()
    for y in range(45):
        for x in range(80):
            r = ((x-39.5)/40)**2 + ((y-22)/22.5)**2
            v = round((29 if strong else 14)*smooth((r-.45)/1.47))
            vignette.set_at((x,y), (255-v,254-v,252-v))
    pg.transform.smoothscale(vignette, mask.get_size(), mask)
    scan = pg.Surface(mask.get_size()).convert()
    scan.fill((255,255,255))
    tint = (239,241,243) if strong else (248,249,250)
    for y in range(1,VIEW_H,2):
        pg.draw.line(scan,tint,(0,y),(VIEW_W-1,y))
    mask.blit(scan,(0,0),special_flags=MUL)
    return mask


@lru_cache(maxsize=2)
def halation_buffers(size):
    return (pg.Surface((VIEW_W//8, VIEW_H//8)).convert(), pg.Surface(size).convert())


def finish(screen, style, native):
    if style == 'off':
        return
    low, bloom = halation_buffers(screen.get_size())
    # Extract hot pixels before softening; only the halo is blurred.
    pg.transform.smoothscale(native, low.get_size(), low)
    low.fill((138, 141, 150), special_flags=pg.BLEND_RGB_SUB)
    low.fill((145, 104, 87) if style == 'strong' else (79, 62, 57), special_flags=MUL)
    pg.transform.smoothscale(low, screen.get_size(), bloom)
    screen.blit(bloom, (0,0), special_flags=ADD)
    screen.blit(crt_mask(style), (0,0), special_flags=MUL)
