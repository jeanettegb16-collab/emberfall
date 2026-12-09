"""Software lighting study for one Foundry camera; not used by the game at startup."""
from dataclasses import dataclass
from functools import lru_cache
import math
import random
from time import perf_counter

import pygame as pg

from data import VIEW_W as W, VIEW_H as H
from materials import generate

SIZE = W, H
ADD, MUL = pg.BLEND_RGB_ADD, pg.BLEND_RGB_MULT


@dataclass(frozen=True)
class Light:
    x: int
    y: int
    radius: int
    color: tuple[int, int, int]


FURNACE = Light(859, 457, 335, (238, 146, 76))
CRUCIBLE = Light(904, 612, 184, (156, 76, 28))
WINDOW = Light(329, 232, 333, (70, 102, 141))


def surface(size=SIZE):
    return pg.Surface(size).convert()


@lru_cache(maxsize=48)
def response(name, seed, direction, size=64):
    """Baked directional response; normal, roughness, height and emission all contribute."""
    tile = generate(name, seed, size)
    angle = direction * math.tau / 12
    lx, ly, lz = .68 * math.cos(angle), .68 * math.sin(angle), .73
    # Blinn half-vector for a camera looking straight at the surface.
    n = math.sqrt(lx * lx + ly * ly + (lz + 1) ** 2)
    hx, hy, hz = lx / n, ly / n, (lz + 1) / n
    output = bytearray(len(tile.albedo))
    for i, height in enumerate(tile.height):
        j = i * 3
        nx, ny, nz = (v / 127.5 - 1 for v in tile.normal[j:j + 3])
        gloss = 1 - tile.roughness[i] / 255
        recess = .59 + .41 * min(1, height / 153)
        diffuse = max(0, nx * lx + ny * ly + nz * lz)
        spec = max(0, nx * hx + ny * hy + nz * hz) ** (7 + 33 * gloss) * (6 + 83 * gloss ** 2)
        for ch in range(3):
            output[j + ch] = min(255, round(tile.albedo[j + ch] * recess * (.42 + .58 * diffuse)
                                              + spec + tile.emissive[j + ch] * .42))
    return pg.image.frombytes(bytes(output), (size, size), 'RGB').convert()


def fill_tiles(target, rect, tile):
    old = target.get_clip()
    target.set_clip(rect.clip(old))
    w, h = tile.get_size()
    for y in range(rect.top, rect.bottom, h):
        for x in range(rect.left, rect.right, w):
            target.blit(tile, (x, y))
    target.set_clip(old)


def pointed(cx, spring, sill, half, crown):
    # Two straight lower jambs with a curved, pointed arch above.
    return [(cx-half, sill), (cx-half, spring), (cx-half, spring-27),
            (cx-half*.83, spring-crown*.52), (cx-half*.46, spring-crown*.79),
            (cx, spring-crown), (cx+half*.46, spring-crown*.79),
            (cx+half*.83, spring-crown*.52), (cx+half, spring-27), (cx+half, spring), (cx+half, sill)]


@lru_cache(maxsize=18)
def radial(radius, color):
    # Small maps are generated at setup. Smooth falloff, zero at the border.
    d = radius * 2 + 1
    raw = bytearray(d*d*3)
    for y in range(d):
        for x in range(d):
            t = max(0, 1 - ((x-radius)**2+(y-radius)**2) / (radius*radius)) ** 2
            pos = (y*d+x)*3
            for ch in range(3):
                raw[pos+ch] = round(t*color[ch])
    return pg.image.frombytes(bytes(raw), (d, d), 'RGB').convert()


class Foundry:
    MODES = ('original', 'materials', 'lighting', 'atmosphere')
    ORIGIN = 1690

    def __init__(self, level, divisor=4):
        self.original = level.draw
        self.level = level
        self.divisor = divisor
        self.stage = 'atmosphere'
        self.stress = False
        self.cached_static = True
        self.timing = {}
        self.base = surface()
        self.distance = pg.Surface(SIZE, pg.SRCALPHA).convert_alpha()
        self.fog = pg.Surface(SIZE, pg.SRCALPHA).convert_alpha()
        self.emission = surface((208,295))
        self.emission.fill('black')
        self.edges = pg.Surface(SIZE, pg.SRCALPHA).convert_alpha()
        self.big_light = surface()
        self.low = surface((W//divisor, H//divisor))
        self.beam = surface(self.low.get_size())
        self.static = surface(self.low.get_size())
        self.shadow_mask = surface(self.low.get_size())
        self.shadow_cache = {}
        # Occluders on the furnace facade layer, separate from collision geometry.
        self.occluders = [pg.Rect(638, 312, 29, 292), pg.Rect(1005, 306, 31, 296),
                          pg.Rect(755, 498, 24, 124), pg.Rect(929, 491, 24, 133)]
        self._build()
        self._light_field(self.static, (FURNACE, CRUCIBLE, WINDOW), ambient=(113, 128, 153), cache_shadows=True)
        self.stress_lights = tuple(Light(x, y, 158, (91, 69, 109)) for x, y in
                                   ((118,424),(226,563),(380,367),(509,565),(643,206),(928,301),(1060,565),(1170,398)))
        radial(158//divisor, (91,69,109))
        radial(168//divisor, (152,111,77))
        rng = random.Random(1901)
        self.motes = [(rng.randrange(W), rng.randrange(170, H), rng.randrange(6, 24), rng.randrange(2, 4)) for _ in range(110)]

    def tile(self, name, seed=19, direction=10):
        return response(name, seed, direction)

    def _build(self):
        b = self.base
        for y in range(H):
            t = y / H
            pg.draw.line(b, (int(26+24*t), int(33+25*t), int(49+25*t)), (0,y), (W,y))
        # Far nave and rows of narrow lancets, deliberately quieter than the walkways.
        for x, top, width in ((-30,135,205),(110,110,195),(302,87,213),(505,164,172),
                              (1060,105,181),(1208,160,175)):
            pg.draw.polygon(b,(45,54,70),pointed(x+width//2,top+120,632,width//2,119))
            pg.draw.polygon(b,(60,72,89),pointed(x+width//2,top+151,567,width//5,86))
            pg.draw.line(b,(48,58,75),(x+width//2,top+66),(x+width//2,567),7)
            pg.draw.line(b,(49,59,75),(x+width//2-width//5,top+172),(x+width//2+width//5,top+172),4)
        for x in (56,221,440,562,1135):
            pg.draw.polygon(b,(35,42,54), ((x-13,630),(x-9,205),(x+8,178),(x+18,630)))
            pg.draw.polygon(b,(39,46,61), ((x-45,630),(x-33,430),(x-10,377),(x,630)))
        for y in (384,503,570):
            pg.draw.line(b,(41,47,61),(0,y),(W,y),6)
        # Architectural focus: masonry portal, ribbed iron shroud and recessed hearth.
        arch = pointed(853,349,636,241,274)
        mask = surface(); mask.fill((0,0,0)); pg.draw.polygon(mask,(255,255,255),arch)
        facade = surface(); fill_tiles(facade, facade.get_rect(), self.tile('weathered_masonry',71,9))
        facade.blit(mask,(0,0),special_flags=MUL)
        b.blit(facade,(0,0),special_flags=ADD)
        pg.draw.lines(b,(111,103,103),False,arch,3)
        inset = pointed(853,351,636,183,214)
        pg.draw.polygon(b,(29,25,29),inset)
        pg.draw.lines(b,(99,75,66),False,inset,4)
        for cx in (652,1021):
            fill_tiles(b,pg.Rect(cx-14,310,29,326),self.tile('corroded_iron',19,10))
            pg.draw.line(b,(122,102,90),(cx-14,310),(cx-14,635),2)
            for y in (327,465,577):
                pg.draw.rect(b,(45,43,45),(cx-21,y,41,9))
                pg.draw.circle(b,(113,103,95),(cx,y+4),2)
        opening = pointed(851,423,612,92,136)
        pg.draw.polygon(b,(64,32,30),opening)
        pg.draw.lines(b,(156,93,60),False,opening,5)
        clipped = surface((180,268)); fill_tiles(clipped,clipped.get_rect(),self.tile('glowing_fractures',71,8))
        hole_mask = surface(clipped.get_size()); hole_mask.fill('black')
        pg.draw.polygon(hole_mask,(255,255,255),[(x-761,y-336) for x,y in opening])
        clipped.blit(hole_mask,(0,0),special_flags=MUL)
        b.blit(clipped,(761,336),special_flags=ADD)
        fill_tiles(self.emission,pg.Rect(0,0,180,268),generate('glowing_fractures',71,64).surface('emissive'))
        self.emission.blit(hole_mask,(0,0),special_flags=MUL)
        for x in (785,822,879,918):
            fill_tiles(b,pg.Rect(x-4,420,9,190),self.tile('forged_steel',19,8))
            pg.draw.line(b,(142,89,57),(x-4,423),(x-4,610),2)
        fill_tiles(b,pg.Rect(790,600,168,26),self.tile('molten_metal',19,8))
        fill_tiles(self.emission,pg.Rect(29,264,168,26),generate('molten_metal',19,64).surface('emissive'))
        for x in (785,822,879,918):
            pg.draw.line(self.emission,(0,0,0),(x-761,84),(x-761,263),9)
        self.emission.fill((132,108,90),special_flags=MUL)
        pg.draw.line(b,(168,93,57),(784,628),(969,628),3)
        # Hanging hooks and bridging machinery frame the playable lane.
        for x, end in ((120,354),(472,432),(1092,354),(1167,503)):
            for y in range(11,end,15):
                pg.draw.ellipse(b,(70,73,80),(x-5,y,10,18),2)
                pg.draw.line(b,(40,43,52),(x+2,y+3),(x+2,y+15),2)
            pg.draw.arc(b,(108,105,105),(x-7,end-7,21,28),3.2,6.1,3)
        for x,y,r in ((1170,446,74),(1126,505,33),(398,505,43)):
            pg.draw.circle(b,(42,46,56),(x,y),r)
            pg.draw.circle(b,(75,75,78),(x,y),r-5,3)
            for j in range(12):
                a=j*math.tau/12; dx,dy=math.cos(a),math.sin(a)
                pg.draw.line(b,(66,68,75),(x+dx*(r-12),y+dy*(r-12)),(x+dx*(r+3),y+dy*(r+3)),6)
            pg.draw.circle(b,(81,80,84),(x,y),r//6,4)
        # Match the game collision map exactly at the review camera.
        for r in self.level.solids:
            q = r.move(-self.ORIGIN,0).clip(b.get_rect())
            if not q:
                continue
            fill_tiles(b,q,self.tile('weathered_masonry' if q.top>=640 else 'fractured_stone',19,10))
            pg.draw.line(b,(144,142,144),q.topleft,(q.right,q.top),3)
            pg.draw.line(self.edges,(159,150,157,109),q.topleft,(q.right,q.top),2)
            pg.draw.line(b,(67,63,77),(q.left,q.top+4),(q.right,q.top+4),2)
        for r in self.level.oneways:
            q = r.move(-self.ORIGIN,0).clip(b.get_rect())
            if not q:
                continue
            for x in range(q.left+25,q.right-10,74):
                pg.draw.lines(b,(50,48,54),False,((x,q.bottom),(x+15,q.bottom+15),(x+30,q.bottom)),3)
            fill_tiles(b,q,self.tile('industrial_grating',19,9))
            pg.draw.line(b,(171,153,137),q.topleft,(q.right,q.top),2)
            pg.draw.line(self.edges,(221,188,153,118),q.topleft,(q.right,q.top),2)
        # Atmosphere is an independent pass below actor/threat rendering.
        for y in range(145,632):
            alpha = round(27*math.exp(-((y-386)/165)**2))
            pg.draw.line(self.distance,(105,131,158,alpha),(0,y),(W,y))
        haze=pg.Surface(SIZE,pg.SRCALPHA)
        pg.draw.polygon(haze,(130,166,190,22),((303,100),(349,108),(578,535),(450,529)))
        pg.draw.polygon(haze,(166,188,202,12),((334,124),(351,131),(515,528),(482,525)))
        self.distance.blit(haze,(0,0))
        # Precompute the direction sweep for the same material comparison.
        for direction in range(12):
            response('fractured_stone',19,direction)
            response('forged_steel',19,direction)

    def moving(self,t):
        return Light(round(397+265*math.cos(t*1.33)),round(518-168*math.sin(t*1.33)),168,(152,111,77))

    def _shadow(self, layer, light):
        d = self.divisor
        for r in self.occluders:
            if r.collidepoint(light.x,light.y):
                continue
            if not r.colliderect(pg.Rect(light.x-light.radius, light.y-light.radius, light.radius*2, light.radius*2)):
                continue
            # Extrude the extreme angular corners away from the light.
            cx,cy=r.centerx-light.x,r.centery-light.y
            corners=[r.topleft,r.topright,r.bottomright,r.bottomleft]
            def theta(p):
                dx,dy=p[0]-light.x,p[1]-light.y
                return math.atan2(cx*dy-cy*dx,cx*dx+cy*dy)
            a,b=min(corners,key=theta),max(corners,key=theta)
            def far(p):
                dx,dy=p[0]-light.x,p[1]-light.y
                k=light.radius*2/max(1,math.hypot(dx,dy))
                return p[0]+dx*k,p[1]+dy*k
            pg.draw.polygon(layer,(36,36,36),[(round(x/d),round(y/d)) for x,y in (a,b,far(b),far(a))])

    def _light_field(self, out, lights, ambient=None, cache_shadows=False):
        if ambient is not None:
            out.fill(ambient)
        d=self.divisor
        for light in lights:
            if not pg.Rect(0,0,W,H).colliderect(pg.Rect(light.x-light.radius,light.y-light.radius,2*light.radius,2*light.radius)):
                continue
            cached=self.shadow_cache.get(light) if cache_shadows else None
            if cached is not None:
                out.blit(cached,(0,0),special_flags=ADD)
                continue
            patch=radial(light.radius//d,light.color)
            self.beam.fill('black')
            self.beam.blit(patch,(light.x//d-patch.get_width()//2,light.y//d-patch.get_height()//2))
            self.shadow_mask.fill('white')
            self._shadow(self.shadow_mask,light)
            self.beam.blit(self.shadow_mask,(0,0),special_flags=MUL)
            if cache_shadows:
                self.shadow_cache[light]=self.beam.copy()
            out.blit(self.beam,(0,0),special_flags=ADD)

    def draw(self, target, cam, t):
        self.timing.clear()
        if self.stage=='original':
            start=perf_counter(); self.original(target,cam,t); self.timing['original']=perf_counter()-start
            return
        start=perf_counter(); target.blit(self.base,(0,0)); self.timing['base']=perf_counter()-start
        if self.stage=='materials':
            self.level.draw_pickups(target,cam,t)
            return
        start=perf_counter()
        moving=self.moving(t)
        if self.cached_static:
            self.low.blit(self.static,(0,0))
        else:
            self._light_field(self.low,(FURNACE,CRUCIBLE,WINDOW),ambient=(113,128,153))
        self._light_field(self.low,(moving,)+self.stress_lights if self.stress else (moving,))
        self.timing['light field']=perf_counter()-start
        start=perf_counter()
        pg.transform.smoothscale(self.low,SIZE,self.big_light)
        # Inspect dynamic normal/roughness response on a small movable-light relief panel.
        inset=pg.Rect(150,582,92,58)  # same position and silhouette as the cover block
        angle=math.atan2(moving.y-inset.centery,moving.x-inset.centerx)
        bucket=round(angle*12/math.tau)%12
        if self.stress or (moving.x-inset.centerx)**2+(moving.y-inset.centery)**2<270**2:
            fill_tiles(target,inset,self.tile('fractured_stone',19,bucket))
            pg.draw.line(target,(144,142,144),inset.topleft,(inset.right,inset.top),3)
        target.blit(self.big_light,(0,0),special_flags=MUL)
        # Bring self-emission back after illumination; keep spill distinct from bloom.
        target.blit(self.emission,(761,336),special_flags=ADD)
        target.blit(self.edges,(0,0))
        self.timing['resolve']=perf_counter()-start
        if self.stage=='atmosphere':
            start=perf_counter()
            target.blit(self.distance,(0,0))
            glow=radial(31,(55,23,5)); target.blit(glow,(828,543),special_flags=ADD)
            # Local low-contrast smoke bands and drifting ember specks, below actors.
            self.fog.fill((0,0,0,0))
            for i in range(6):
                x=695+round(math.sin(t*.34+i)*79)+i*23
                y=439-i*30+round(math.sin(t*.57+i*2)*11)
                pg.draw.ellipse(self.fog,(87,76,87,14-i),(x,y,210+i*10,46+i*5))
            target.blit(self.fog,(0,0))
            for x,y,s,r in self.motes[:(110 if self.stress else 38)]:
                px=round(x+math.sin(t*.75+x)*11)%W; py=170+round(y-170-t*s)%(H-170)
                color=(146,91,61) if (px-860)**2+(py-510)**2<250**2 else (91,103,125)
                pg.draw.circle(target,color,(px,py),r-1)
            self.timing['atmosphere']=perf_counter()-start
        self.level.draw_pickups(target,cam,t)
