"""Visual effects: particles, weapon trails, damage numbers, screen shake."""
import math
import random
import pygame
import extra_art
import scene_art


class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max", "size", "color", "grav")

    def __init__(self, x, y, vx, vy, life, size, color, grav=0):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.life = self.max = life
        self.size, self.color, self.grav = size, color, grav


class FX:
    def __init__(self, cam):
        self.cam = cam
        self.parts = []
        self.texts = []     # [x, y, str, color, life, big]
        self.impacts = []
        self.trails = []    # list of [ [(x,y)...], color ]

    # ------------------------------------------------------------- spawn ---
    def burst(self, x, y, color, n=10, speed=260, size=4, life=.4, grav=500):
        for _ in range(n):
            a = random.uniform(0, 6.283)
            s = random.uniform(speed * .3, speed)
            self.parts.append(Particle(x, y, math.cos(a) * s, math.sin(a) * s - 60,
                                       random.uniform(life * .5, life), size, color, grav))

    def sparks(self, x, y, color, n=8):
        self.burst(x, y, color, n, 340, 3, .3, 900)

    def damage_number(self, x, y, txt, color=(255, 255, 255), big=False):
        self.texts.append([x, y, str(txt), color, .8, big])

    def trail_start(self, color):
        self.trails.append([[], color])

    def trail_point(self, x, y):
        if self.trails:
            self.trails[-1][0].append((x, y))

    def trail_end(self):
        if len(self.trails) > 6:
            del self.trails[0]

    def impact(self, x, y, color, heavy):
        self.impacts.append((x, y, color, .12 if heavy else .085, heavy))
        self.impacts = self.impacts[-8:]

    def shake(self, mag=5, dur=.2):
        self.cam.shake(mag, dur)

    # ------------------------------------------------------------- update --
    def update(self, dt, view_x, ambient=True):
        for p in self.parts:
            p.life -= dt
            p.vy += p.grav * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
        self.parts = [p for p in self.parts if p.life > 0]
        for t in self.texts:
            t[0] += random.uniform(-6, 6) * dt * 40
            t[1] -= 55 * dt
            t[4] -= dt
        self.texts = [t for t in self.texts if t[4] > 0]
        for tr in self.trails:
            if len(tr[0]) > 10:
                del tr[0][0]
        self.impacts = [(x,y,c,life-dt,heavy) for x,y,c,life,heavy in self.impacts if life>dt]
        # ambient embers rising from below the view
        if ambient and random.random() < .5:
            x = view_x + random.uniform(-60, 1340)
            self.parts.append(Particle(x, 740, random.uniform(-12, 12), -random.uniform(25, 70),
                                       random.uniform(2, 4), random.choice([2, 3]), (255, 130, 40), -8))

    # --------------------------------------------------------------- draw --
    def draw(self, surf, pixel=False):
        ox, oy = self.cam.offset()
        extra_spark = scene_art.frame(extra_art.SPARK) if pixel else None
        for p in self.parts:
            if not ox-8 < p.x < ox+surf.get_width()+8 or not oy-8 < p.y < oy+surf.get_height()+8:
                continue
            f = max(0.0, p.life / p.max)
            s = max(1, int(p.size * f))
            c = tuple(int(v * (0.4 + 0.6 * f)) for v in p.color)
            if extra_spark is not None:
                surf.blit(extra_spark, extra_spark.get_rect(center=(int(p.x - ox), int(p.y - oy))))
            else:
                pygame.draw.rect(surf, c, (int(p.x - ox), int(p.y - oy), s, s))
        if pixel:
            for x,y,c,life,heavy in self.impacts:
                xx,yy=int(x-ox),int(y-oy)
                if not (-32<xx<surf.get_width()+32 and -32<yy<surf.get_height()+32):
                    continue
                f=life/(.12 if heavy else .085)
                ring = scene_art.frame(extra_art.IMPACT, progress=1 - f)
                if ring is not None:
                    surf.blit(ring, ring.get_rect(center=(xx, yy)))
                    continue
                r=int((1-f)*18)+(10 if heavy else 4)
                for dx,dy in ((1,0),(0,1),(.7,.7),(-.7,.7)):
                    pygame.draw.line(surf,c,(xx-dx*r,yy-dy*r),(xx+dx*r,yy+dy*r),2)
                if f>.48:
                    pygame.draw.circle(surf,(255,236,177),(xx,yy),4 if heavy else 2)
        for tr in (() if pixel else self.trails):
            pts = tr[0]
            if len(pts) >= 2:
                sp = [(int(x - ox), int(y - oy)) for x, y in pts[-10:]]
                pygame.draw.lines(surf, tr[1], False, sp, 3)
        for t in self.texts:
            font = self.font_big if t[5] else self.font_small
            img = font.render(t[2], True, t[3])
            surf.blit(img, (int(t[0] - ox - img.get_width() / 2), int(t[1] - oy)))

    def init_fonts(self):
        self.font_small = pygame.font.Font(None, 26)
        self.font_big = pygame.font.Font(None, 38)
