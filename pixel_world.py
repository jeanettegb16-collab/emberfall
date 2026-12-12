"""The scrolling 2:1 pixel world. All authored anchors are in world space.

Backgrounds are prepared once per display/game; only visible slices and source
lights are composited each frame. They never participate in collision.
"""
from dataclasses import dataclass
from functools import lru_cache
import math

import pygame as pg

from data import AREAS, ARENA_START, VIEW_H, VIEW_W, WORLD_W
from foundry_lighting import radial, response
from presentation import AMBIENT, Tungsten
import scene_art
from atmosphere import mist_tile, plume, plumes
from environment_art import BUILDERS, PASSAGES, cloud_tile, passage

SIZE = VIEW_W // 2, VIEW_H // 2
ADD, MUL = pg.BLEND_RGB_ADD, pg.BLEND_RGB_MULT
DIRECT_GAIN = {'torch': .53, 'window': .62, 'hearth': .86}


@dataclass(frozen=True)
class Region:
    sky: tuple
    haze: tuple
    wall: tuple
    rim: tuple
    material: str


REGIONS = (
    Region((32, 42, 52), (66, 80, 86), (65, 76, 79), (154, 165, 156), 'weathered_masonry'),
    Region((33, 36, 36), (68, 71, 61), (76, 72, 58), (175, 153, 105), 'corroded_iron'),
    Region((26, 29, 52), (60, 62, 97), (61, 63, 91), (151, 153, 190), 'fractured_stone'),
    Region((34, 24, 33), (77, 46, 48), (70, 58, 65), (187, 137, 111), 'obsidian'),
)


def shade(color, f):
    return tuple(min(255, round(c * f)) for c in color)


def _source(row):
    """Rebuild a light-source tuple from its captured metadata row."""
    x, y, r, color, bounds, kind = row
    return (x, y, r, tuple(color), tuple(bounds) if bounds else None, kind)


def _machine(row):
    """Rebuild a machinery tuple from its captured metadata row."""
    x, y, size, wall, kind = row
    return (x, y, size, tuple(wall), kind)


class _Rig:
    """Collects the light rig a fallback build discovers, without drawing it."""

    def __init__(self, starts):
        self.sources = []
        self.mechanisms = []
        self.region_starts = starts


@lru_cache(maxsize=32)
def tile(name, color, direction):
    texture = response(name, 19, direction, 32)
    src = pg.image.tobytes(texture, 'RGB')
    bands = (.62, .76, .90, 1.04, 1.18)
    pixels = bytearray()
    for i in range(0, len(src), 3):
        # Quantize relief; the art palette, not raw map saturation, sets the hue.
        value = (src[i] + 2 * src[i+1] + src[i+2]) // 4
        pixels.extend(shade(color, bands[min(4, value // 17)]))
    return pg.image.frombytes(bytes(pixels), (32, 32), 'RGB').convert()


def texture(s, rect, name, color, direction=9):
    rect = pg.Rect(rect).clip(s.get_rect())
    t = tile(name, color, direction)
    for y in range(rect.y, rect.bottom, 32):
        for x in range(rect.x, rect.right, 32):
            s.blit(t, (x, y), (0, 0, min(32, rect.right-x), min(32, rect.bottom-y)))


def pipe(s, points, wall):
    pg.draw.lines(s, (24, 27, 26), False, points, 12)
    pg.draw.lines(s, shade(wall, .86), False, points, 8)
    pg.draw.lines(s, shade(wall, 1.24), False, [(x-2,y-2) for x,y in points], 2)
    for x,y in points[1:-1]:
        pg.draw.rect(s, shade(wall, .65), (x-6,y-6,13,13), 2)


def gear(s, x, y, r, wall):
    pg.draw.circle(s, shade(wall, .57), (x,y), r)
    pg.draw.circle(s, shade(wall, 1.02), (x,y), r-2, 3)
    for j in range(12):
        a = math.tau*j/12
        dx, dy = math.cos(a), math.sin(a)
        pg.draw.line(s, wall, (x+dx*(r-5), y+dy*(r-5)), (x+dx*(r+3), y+dy*(r+3)), 4)
        if j % 3 == 0:
            pg.draw.line(s, wall, (x,y), (x+dx*(r-5),y+dy*(r-5)), 3)
    pg.draw.circle(s, shade(wall, 1.38), (x,y), 4)


class PixelWorld:
    def __init__(self, level):
        self.native = pg.Surface(SIZE).convert()
        self.field = pg.Surface(SIZE).convert()
        self.actor_field = pg.Surface(SIZE).convert()
        self.lit_geometry = pg.Surface(SIZE, pg.SRCALPHA).convert_alpha()
        self.tungsten = Tungsten(level, SIZE)
        self.zones = []
        self.sources = []
        self.mechanisms = []
        self.region_starts = [x//2 for x, _ in AREAS] + [WORLD_W//2]
        self.foreground = self.build_foreground(level)
        self.zones = self.build_backdrop()
        self.transitions = self.build_transitions()
        if scene_art.clip('fire') is None or scene_art.clip('smoke') is None:
            plumes()
        for i in (0,1):
            if scene_art.clip(f"fog/{i}") is None:
                mist_tile(i)
        light_variants = {(r, c) for _, _, r, c, _, _ in self.sources}
        light_variants.update((r, shade(c, DIRECT_GAIN[kind])) for _, _, r, c, _, kind in self.sources)
        for radius, color in sorted(light_variants):
            radial(radius, color)
            radial(radius, shade(color, .83))
        for color in ((66,32,11), (79,38,13), (23,84,77), (25,88,86)):
            radial(56, color)

    def build_foreground(self, level):
        """Terrain and hazards: the baked strip when it ships, else the build."""
        baked = scene_art.frame("foreground/terrain")
        if baked is not None:
            return baked
        s = pg.Surface((WORLD_W//2, SIZE[1]+24), pg.SRCALPHA).convert_alpha()
        for x in (260, 1040, 1440, 2070, 2575):
            pg.draw.rect(s, (22,22,25), (x,319,24,2))
        self.foreground = s
        self.build_geometry(level)
        self.build_hazards(level)
        return s

    def build_backdrop(self):
        """Per-area backgrounds plus the light rig they were authored with.

        Placement arrives as metadata captured from the fallback build, so a
        complete asset set never pays for the procedural build. Every slot falls
        back on its own when its PNG is missing; collision is never touched.
        """
        zones = []
        for i, region in enumerate(REGIONS):
            left, right = self.region_starts[i:i+2]
            image = scene_art.frame(f"zone/{i}")
            if image is None:
                image = pg.Surface((right-left, SIZE[1]+24)).convert()
                BUILDERS[i](image, self, left, region)
            zones.append(image)
        placed = scene_art.meta("placement")
        if placed:
            self.sources = [_source(row) for row in placed["sources"]]
            self.mechanisms = [_machine(row) for row in placed["mechanisms"]]
        elif not self.sources:
            # Baked backgrounds without placement metadata: recover the rig from
            # a throwaway build so the scene still lights and animates correctly.
            rig = _Rig(self.region_starts)
            for i, region in enumerate(REGIONS):
                left, right = self.region_starts[i:i+2]
                BUILDERS[i](pg.Surface((right-left, SIZE[1]+24)).convert(), rig, left, region)
            self.sources, self.mechanisms = rig.sources, rig.mechanisms
        return zones

    def build_transitions(self):
        strips = []
        for i, (x, half, lintel) in enumerate(PASSAGES):
            strip = scene_art.frame(f"gatehouse/{i}")
            strips.append((x-half, strip if strip is not None
                           else passage(i, half, lintel, SIZE[1]+24)))
        return strips

    def sky_clouds(self, scene, ox, oy, t):
        # The sky plane ends above the highest distant masonry.
        clip = pg.Rect(-ox, -oy, PASSAGES[0][0]-PASSAGES[0][1], 78)
        scene.set_clip(clip)
        tile = scene_art.frame("cloud", time=t) or cloud_tile()
        w = tile.get_width()
        for y, speed in ((-54, 3.5), (-14, 7)):
            x = -int(ox*.32 + t*speed) % w
            scene.blit(tile,(x-w,y-oy))
            scene.blit(tile,(x,y-oy))
        scene.set_clip(None)

    def cover_unseen_exit(self, scene, cam, player_x):
        """Side-on cutaway: only the occupied side of a recessed shutter is exposed."""
        ox = round(cam.offset()[0]/2)
        for x, half, _ in PASSAGES:
            if not ox-half < x < ox+SIZE[0]+half:
                continue
            delta = player_x/2-x
            # Stay masked through the doorway, then expose the far cutaway at the exit.
            distances = ((delta, 1), (-delta, -1))
            for distance, side in distances:
                if distance >= half+20:
                    continue
                amount = max(0, (distance-half)/20)
                edge = round(x + side*(half+SIZE[0]*amount)) - ox
                rect = (pg.Rect(edge,0,SIZE[0]-edge,SIZE[1]) if side > 0
                        else pg.Rect(0,0,edge,SIZE[1]))
                rect = rect.clip(scene.get_rect())
                if not rect.width:
                    continue
                scene.fill((23,24,29), rect)
                first_seam = rect.left + (-(ox+rect.left)) % 44
                for sx in range(first_seam, rect.right, 44):
                    pg.draw.line(scene,(30,30,34),(sx,0),(sx,scene.get_height()))
                jamb = rect.left if side > 0 else rect.right-1
                pg.draw.line(scene,(53,50,46),(jamb,0),(jamb,scene.get_height()),2)

    def build_geometry(self, level):
        s=self.foreground
        for seq,oneway in ((level.solids,False),(level.oneways,True)):
            for world in seq:
                if world in level.passage_lintels:
                    continue  # the authored bulkhead supplies this face
                rr=pg.Rect(world.x//2,world.y//2,(world.right+1)//2-world.x//2,(world.bottom+1)//2-world.y//2)
                for i,reg in enumerate(REGIONS):
                    a,b=self.region_starts[i:i+2]
                    r=rr.clip(pg.Rect(a,0,b-a,s.get_height()))
                    if not r: continue
                    if oneway:
                        for x in range(rr.x+12,rr.right-7,39):
                            if not a<=x<b: continue
                            floor=345 if x*2<1285 and x*2>=1040 else 320
                            for width,color in ((5,shade(reg.wall,.47)),(2,shade(reg.wall,.77))):
                                pg.draw.lines(s,color,False,((x-10,r.bottom-1),(x,r.bottom+14),(x+11,r.bottom-1)),width)
                                pg.draw.line(s,color,(x,r.bottom),(x,floor),width)
                    texture(s,r,'industrial_grating' if oneway else reg.material,reg.wall)
                    if not oneway:
                        for row,y in enumerate(range(r.y+8,r.bottom-1,10)):
                            pg.draw.line(s,shade(reg.wall,.53),(r.x,y),(r.right-1,y))
                            for x in range(r.x+11+(row%2)*9,r.right,24):
                                pg.draw.line(s,shade(reg.wall,.53),(x,y),(x-2,max(r.y+2,y-7)))
                    pg.draw.line(s,reg.rim,r.topleft,(r.right-1,r.y))
                    pg.draw.line(s,shade(reg.rim,.63),(r.x,r.y+1),(r.right-1,r.y+1))

    def build_hazards(self, level):
        for r in level.spikes:
            for x in range(r.x//2,r.right//2,6):
                pg.draw.polygon(self.foreground,(177,167,189),((x,r.bottom//2),(x+3,r.y//2),(min(x+6,r.right//2),r.bottom//2)))
        for r in level.lava:
            q=pg.Rect(r.x//2,r.y//2,r.w//2,r.h//2)
            texture(self.foreground,q,'molten_metal',(150,55,20))
            pg.draw.line(self.foreground,(243,141,58),q.topleft,(q.right-1,q.y))
        x=ARENA_START//2
        for a in (x-10,x+10):
            pg.draw.rect(self.foreground,(88,61,58),(a-1,284,3,36))
            pg.draw.circle(self.foreground,(251,163,95),(a,283),2)
            self.sources.append((a,284,56,(79,38,13),None,'torch'))
        pg.draw.line(self.foreground,(194,122,90),(x-12,318),(x+12,318))

    def animate_machinery(self, scene, ox, oy, t, *, baked=True):
        for x, y, size, wall, kind in self.mechanisms:
            xx, yy = x-ox, y-oy
            if not -64 < xx < SIZE[0]+64:
                continue
            if baked and scene_art.place(scene, f'props/machinery/{kind}-{x}', xx, yy, time=t) is not None:
                continue
            if kind == 'wheel':
                pg.draw.circle(scene,shade(wall,.55),(xx,yy),size-5)
                angle = t * (.56 if size > 24 else -.78)
                for i in range(6):
                    a = angle + i*math.tau/6
                    end = (xx+round(math.cos(a)*(size-5)), yy+round(math.sin(a)*(size-5)))
                    pg.draw.line(scene,shade(wall,1.17),(xx,yy),end,3)
                pg.draw.circle(scene,shade(wall,1.36),(xx,yy),5,2)
            elif kind == 'piston':
                rise = round((1+math.sin(t*2.2))*8)
                pg.draw.rect(scene,shade(wall,1.17),(xx-4,yy-rise,8,31))
                pg.draw.rect(scene,shade(wall,.72),(xx-size,yy-rise,2*size,7))
            elif kind == 'lift':
                yy += round(30*math.sin(t*.54+x))
                pg.draw.rect(scene,shade(wall,.54),(xx-size,yy,2*size,11))
                pg.draw.line(scene,shade(wall,1.22),(xx-size,yy),(xx+size,yy),2)
                for dx in (-20,0,20):
                    pg.draw.line(scene,shade(wall,.96),(xx+dx,yy-14),(xx+dx,yy))
                pg.draw.line(scene,shade(wall,.96),(xx-20,yy-14),(xx+20,yy-14))
            else:
                pg.draw.rect(scene,(44,29,28),(xx-size,yy-3,size*2,12))
                for i in range(10):
                    u = (i*11+int(t*18)) % (size*2-7)
                    shade_ = (171+i*6,62+i*5,24)
                    pg.draw.line(scene,shade_,(xx-size+u,yy+i%3),(xx-size+u+6,yy+i%3))

    def source(self,x,y,r,color,bounds,ox,oy):
        if not (-r<x-ox<SIZE[0]+r and -r<y-oy<SIZE[1]+r): return
        if bounds:
            a,b=bounds
            self.field.set_clip((a-ox,0,b-a,SIZE[1]))
        self.field.blit(radial(r,color),(x-r-ox,y-r-oy),special_flags=ADD)
        if bounds: self.field.set_clip(None)

    def draw(self, level, cam, t, actors=(), projectiles=(), impacts=(), *, lighting='atmospheric'):
        s=self.native
        ox,oy=(round(n/2) for n in cam.offset())
        s.fill(REGIONS[0].sky)
        for i,image in enumerate(self.zones):
            image = scene_art.frame(f'zone/{i}', time=t) or image
            left,right=self.region_starts[i:i+2]
            a,b=max(ox,left),min(ox+SIZE[0],right)
            if a<b:
                s.blit(image,(a-ox,-oy),(a-left,0,b-a,image.get_height()))
        self.sky_clouds(s, ox, oy, t)
        for i, (x,strip) in enumerate(self.transitions):
            strip = scene_art.frame(f'gatehouse/{i}', time=t) or strip
            if x < ox+SIZE[0] and x+strip.get_width() > ox:
                s.blit(strip,(x-ox,-oy))
        self.animate_machinery(s, ox, oy, t)
        for item in scene_art.meta('decor', ()):
            x,y = item['at']
            if ox-640 <= x <= ox+2*SIZE[0]:
                scene_art.place(s,item['slot'],x-ox,y-oy,time=t)
        theatrical = lighting != 'original'
        start=max(0,ox)
        terrain = scene_art.frame('foreground/terrain', time=t) or self.foreground
        if theatrical:
            self.field.fill(AMBIENT)
            self.tungsten.visible(self.field, self.tungsten.direct, ox, oy)
        else:
            s.blit(terrain,(start-ox,-oy),(start,0,SIZE[0]-start+ox,terrain.get_height()))
            self.field.fill((203,209,218))
        for x,y,r,color,bounds,kind in self.sources:
            flicker = kind != 'window' and math.sin(t*7+x) < -.24
            if theatrical:
                color = shade(color, DIRECT_GAIN[kind])
            self.source(x,y,r,shade(color,.83) if flicker else color,bounds,ox,oy)
        for cp in level.checkpoints:
            if cp['active']:
                self.source(cp['x']//2,cp['y']//2-30,56,(79,38,13),None,ox,oy)
        for p in projectiles:
            tint = (23,84,77) if p.get('style') == 'arc' else (79,38,13)
            self.source(int(p['x']//2),int(p['y']//2),56,tint,None,ox,oy)
        for x,y,color,life,heavy in impacts:
            tint = (25,88,86) if color[1] > color[0] else (79,38,13) if heavy or life>.055 else (66,32,11)
            self.source(int(x//2),int(y//2),56,tint,None,ox,oy)
        if theatrical:
            s.blit(self.field,(0,0),special_flags=MUL)
            if lighting == 'atmospheric':
                self.tungsten.atmosphere(s, ox, oy, t)
            # Material surfaces keep their light response but block background mist.
            self.lit_geometry.fill((0,0,0,0))
            self.lit_geometry.blit(terrain,(start-ox,-oy),(start,0,SIZE[0]-start+ox,terrain.get_height()))
            self.lit_geometry.blit(self.field,(0,0),special_flags=MUL)
            s.blit(self.lit_geometry,(0,0))
            self.tungsten.visible(s, self.tungsten.fixtures, ox, oy)
            self.tungsten.visible(s, self.tungsten.silhouettes, ox, oy)
            self.actor_field.fill((64,55,46))
            self.actor_field.blit(self.field,(0,0),special_flags=ADD)
        else:
            s.blit(self.field,(0,0),special_flags=MUL)
        for x,y,r,color,bounds,kind in self.sources:
            xx,yy=x-ox,y-oy
            if not -95<xx<SIZE[0]+95 or kind=='window': continue
            if kind == 'hearth':
                for j in (-1, 0, 1):
                    plume(s,xx+j*22,yy+19,t+x*.17+j*.45)
            elif kind == 'torch':
                # Small practicals are steady coals; large hearths carry the animated plumes.
                if scene_art.place(s,'props/torch_glow',xx,yy,time=t) is None:
                    pg.draw.line(s,(224,128,62),(xx-2,yy+1),(xx+2,yy+1),3)
                    pg.draw.line(s,(255,200,106),(xx-1,yy),(xx+1,yy))
        for actor in actors:
            x,y=round(actor.x/2)-ox,round(actor.y/2)-oy
            if -30<x<SIZE[0]+30 and 0<y<SIZE[1] and (actor.on_ground if hasattr(actor,'on_ground') else True):
                light = self.field.get_at((x, min(y-2, SIZE[1]-1))) if 0 <= x < SIZE[0] else AMBIENT
                width = 20 if light[0] >= 170 else 15
                tone = (42,33,29) if light[0] >= 170 else (22,24,30)
                name = 'fx/contact_shadow_lit' if width == 20 else 'fx/contact_shadow'
                if scene_art.place(s,name,x,y) is None:
                    pg.draw.ellipse(s,tone,(x-width//2,y-1,width,3))
                    pg.draw.ellipse(s,(17,17,22),(x-4,y-1,9,2))
        return s
