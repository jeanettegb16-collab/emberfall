"""World-anchored, cached pixel atmosphere. Noise is baked, not evaluated per frame."""
from functools import lru_cache
from math import floor
from random import Random

import pygame as pg

import scene_art


class Noise:
    """Periodic cubic value noise; wrapping the lattice also wraps its derivatives."""
    def __init__(self, seed, size=32):
        self.size = size
        rng = Random(seed)
        self.values = [rng.random() for _ in range(size * size)]

    def sample(self, x, y):
        i, j = floor(x), floor(y)
        u, v = x-i, y-j
        u, v = u*u*(3-2*u), v*v*(3-2*v)
        n, a = self.size, self.values
        top, bottom = (j % n)*n, ((j+1) % n)*n
        l, r = i % n, (i+1) % n
        return ((a[top+l]*(1-u)+a[top+r]*u)*(1-v) +
                (a[bottom+l]*(1-u)+a[bottom+r]*u)*v)

    def fbm(self, x, y):
        return .64*self.sample(x,y)+.25*self.sample(2*x+9,2*y+3)+.11*self.sample(4*x,4*y+11)


def clamp(x):
    return max(0., min(1., x))


def ramp(value, stops):
    value = clamp(value) * (len(stops)-1)
    i = min(int(value), len(stops)-2)
    f = value-i
    return tuple(round(a+(b-a)*f) for a,b in zip(stops[i], stops[i+1]))


@lru_cache(maxsize=1)
def plumes():
    """24 periodic frames, advected upward through a warped temperature field."""
    frames = []
    n, warp = Noise(127), Noise(291)
    fire_ramp = ((22,3,0),(120,24,4),(235,80,13),(255,163,49),(255,245,177))
    for frame in range(24):
        time = frame * n.size / 24
        flame, smoke = bytearray(), bytearray()
        for y in range(44):
            h = (43-y)/43
            for x in range(28):
                u = (x-13.5)/13.5
                bend = (warp.sample(h*5, time)-.5)*h*.70
                column = abs(u-bend)
                f = n.fbm((u-bend)*4+12, time-h*12)
                hot = clamp(max(0,1-h/.54)*max(0,1-column*1.95) + (f-.40)*.84 - max(0,h-.38)*2.1)
                flame.extend((*ramp(hot, fire_ramp), round(255*clamp(hot*3.8))))
                p = n.fbm((u-bend)*3+19,time-h*8+7)
                cloud = clamp((p-.35)*2) * clamp(1-column/(.28+.63*h))
                cloud *= clamp(h*6)*clamp((1-h)*2.6)
                smoke.extend((103,105,112,round(143*cloud)))
        frames.append(tuple(pg.transform.scale(pg.image.frombytes(bytes(raw),(28,44),'RGBA'),(56,88)).convert_alpha()
                            for raw in (flame, smoke)))
    return tuple(frames)


@lru_cache(maxsize=4)
def mist_tile(index):
    n = Noise(448 + index)
    w, h = 128, 64
    raw = bytearray()
    for y in range(h):
        edge = max(0.,1-abs(y*2/(h-1)-1)**1.65)
        for x in range(w):
            a = n.fbm(x*n.size/w, y/7)
            strength = round(20*clamp((a-.25)*1.4)*edge)
            raw.extend((strength//2, strength*3//4, strength))
    return pg.transform.scale(pg.image.frombytes(bytes(raw),(w,h),'RGB'),(w*4,h*2)).convert()


def drifting_mist(scene, ox, oy, t):
    for i, y, speed in ((0,93,3.1),(1,220,-6.0)):
        tile = scene_art.frame(f"fog/{i}", time=t) or mist_tile(i)
        width = tile.get_width()
        x = -round(ox*(.37+i*.22)+t*speed) % width - width
        while x < scene.get_width():
            scene.blit(tile,(x,y-oy),special_flags=pg.BLEND_RGB_ADD)
            x += width


def plume(scene, x, y, t):
    fire = scene_art.frame("fire", time=t)
    smoke = scene_art.frame("smoke", time=t)
    if fire is None or smoke is None:
        frames = plumes()
        fallback = frames[int(t*15) % len(frames)]
        fire = fire or fallback[0]
        smoke = smoke or fallback[1]
    for name, image in (("smoke",smoke), ("fire",fire)):
        if scene_art.slot(name) is None:
            scene.blit(image, image.get_rect(midbottom=(x,y+1)))
        else:
            scene_art.place(scene,name,x,y,image=image)
