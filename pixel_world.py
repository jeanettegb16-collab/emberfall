"""The scrolling 2:1 pixel world. All authored anchors are in world space.

Backgrounds are prepared once per display/game; only visible slices and source
lights are composited each frame. They never participate in collision.
"""
from dataclasses import dataclass
from functools import lru_cache
import math
import random

import pygame as pg

from data import AREAS, ARENA_START, BOSS_X, VIEW_H, VIEW_W, WORLD_W, ROOMS
from foundry_lighting import pointed, radial, response
from presentation import AMBIENT, Tungsten, smooth
from atmosphere import mist_tile, plume, plumes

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


def arch(s, x, spring, base, w, crown, wall, depth=10):
    for grow, color in ((depth, shade(wall, .62)), (depth-3, wall),
                        (4, shade(wall, .73)), (0, shade(wall, .39)),
                        (-4, shade(wall, .50))):
        pg.draw.polygon(s, color, pointed(x, spring-grow//3, base, w+grow, crown+grow))
    # Stepped jambs and individual radial joints, not a bare outline.
    for side in (-1, 1):
        j = x + side*(w+depth//2)
        pg.draw.rect(s, shade(wall, .54), (j-3, spring, 7, base-spring))
        pg.draw.line(s, shade(wall, 1.07), (j-3, spring+3), (j-3, base-2))
        for y in range(spring+12, base, 13):
            pg.draw.line(s, shade(wall, .51), (j-5, y), (j+5, y))
        for k in (.30, .56, .78):
            y = spring - int(crown*k)
            dx = int(w*(1-k*k))
            pg.draw.line(s, shade(wall, .68), (x+side*dx, y), (x+side*(dx+9), y-4))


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
        self.foreground = pg.Surface((WORLD_W//2, SIZE[1]+24), pg.SRCALPHA).convert_alpha()
        self.zones = []
        self.sources = []
        self.mechanisms = []
        self.region_starts = [x//2 for x, _ in AREAS] + [WORLD_W//2]
        for i, region in enumerate(REGIONS):
            self.zones.append(self.build_zone(i, region))
        self.transitions = self.build_transitions()
        plumes()
        mist_tile(0)
        mist_tile(1)
        for x in (260, 1040, 1440, 2070, 2575):
            pg.draw.rect(self.foreground, (22,22,25), (x,319,24,2))
        self.build_geometry(level)
        self.build_hazards(level)
        light_variants = {(r, c) for _, _, r, c, _, _ in self.sources}
        light_variants.update((r, shade(c, DIRECT_GAIN[kind])) for _, _, r, c, _, kind in self.sources)
        for radius, color in sorted(light_variants):
            radial(radius, color)
            radial(radius, shade(color, .83))
        for color in ((66,32,11), (79,38,13), (23,84,77), (25,88,86)):
            radial(56, color)

    def build_zone(self, i, region):
        left, right = self.region_starts[i:i+2]
        w = right-left
        wall, haze = region.wall, region.haze
        s = pg.Surface((w, SIZE[1]+24)).convert()
        for y in range(0,s.get_height(),4):
            f = min(1, y / 315)
            color = tuple(round(a+(b-a)*f) for a,b in zip(region.sky,haze))
            pg.draw.rect(s,color,(0,y,w,4))
        rng = random.Random(31+i)
        # Distant arcade and vertical voids. Shapes overlap in depth deliberately.
        for x in range(-15,w+90,72 if i == 2 else 116):
            y = rng.randrange(47, 143)
            far = shade(haze, .73)
            pg.draw.polygon(s,far,((x-29,324),(x-29,y+35),(x-23,y+35),
                                   (x,y),(x+19,y+29),(x+29,y+29),(x+29,324)))
            pg.draw.rect(s,shade(haze,.90),(x-4,y+47,7,102))
        if i == 0:
            # Open courtyard: battlements break the skyline, colossal sentinels frame the road.
            for x in range(46,w-22,37):
                y = 96 + rng.randrange(-4,5)
                pg.draw.rect(s,shade(wall,.75),(x,y,23,44))
                pg.draw.rect(s,shade(wall,1.1),(x,y,23,3))
            pg.draw.rect(s,shade(wall,.76),(43,117,w-66,33))
            for x in (158, 430):
                c=shade(wall,.72)
                pg.draw.polygon(s,c,((x-36,307),(x-19,242),(x-18,173),(x-9,163),
                                      (x-9,145),(x,134),(x+11,145),(x+12,163),(x+23,171),
                                      (x+25,241),(x+35,307)))
                pg.draw.line(s,shade(wall,1.35),(x+20,171),(x+25,294),3)
                texture(s,(x-35,300,72,19),region.material,wall)
            for x,y in ((116,176),(292,152),(486,200),(637,188)):
                arch(s,x,y,320,46,91,wall,14)
            for x, y in ((30,68),(221,88),(390,109),(583,72)):
                pg.draw.polygon(s,shade(wall,.77),((x-17,320),(x-16,y+20),(x-8,y+20),
                                (x-8,y),(x+3,y+7),(x+8,y+26),(x+20,y+22),(x+25,320)))
                texture(s,(x-6,y+36,13,320-y-36),region.material,shade(wall,.84))
            for x in (104,483,636):
                self.sources.append((left+x,285,56,(79,38,13),None,'torch'))
        elif i == 1:
            for x,y in ((49,184),(208,162),(488,174),(697,188)):
                arch(s,x,y,322,49,86,shade(wall,.89),15)
            pipe(s,[(-8,119),(118,119),(145,141),(298,141),(328,176),(328,261)],wall)
            pipe(s,[(452,278),(452,170),(476,147),(666,147),(701,112),(w+8,112)],wall)
            self.chamber(s, 393, 212, 320, 55, 96, region, i)
            for x,y in ((158,216),(586,208),(642,252)):
                pg.draw.rect(s,shade(wall,.70),(x-52,88,104,9))
                for yy in range(97,y,8):
                    pg.draw.ellipse(s,shade(wall,1.15),(x-3,yy,7,10),1)
                pg.draw.arc(s,shade(wall,1.36),(x-4,y-1,11,13),3.0,6.2,2)
                gear(s,x,94,12,wall)
            for x in (82, 296, 507, 717):
                texture(s,(x-9,232,19,71),'forged_steel',shade(wall,.97))
                pg.draw.rect(s,shade(wall,1.2),(x-18,223,37,10))
            pg.draw.rect(s,shade(wall,.56),(32,299,w-64,12))
            for x in range(36,w-32,16):
                pg.draw.circle(s,shade(wall,.99),(x,306),4,1)
            # A drive shaft couples the winch's reduction gears and disappears into its housing.
            texture(s,(550,263,132,38),'forged_steel',shade(wall,.7))
            gear(s,586,261,31,wall); gear(s,638,280,23,wall)
            self.mechanisms.extend(((left+586,261,29,wall,'wheel'),
                                    (left+638,280,21,wall,'wheel'),
                                    (left+296,231,16,wall,'piston')))
            pg.draw.rect(s,shade(wall,.72),(641,276,47,8))
        elif i == 2:
            for x in (134, 359, 625):
                gear(s,x,62,39,shade(wall,1.27))
                self.mechanisms.append((left+x,62,36,wall,'wheel'))
                for dx in (-21,21):
                    pg.draw.line(s,shade(wall,.58),(x+dx,70),(x+dx,268),4)
                pg.draw.rect(s,shade(wall,.86),(x-36,239,73,15))
                pg.draw.line(s,shade(wall,1.4),(x-35,240),(x+36,240),2)
            for x,y in ((48,115),(196,103),(348,120),(527,111),(696,102)):
                arch(s,x,y,320,31,86,wall,12)
                pg.draw.rect(s,shade(wall,.73),(x-38,28,9,286))
            for x in (211,452,665):
                pg.draw.polygon(s,(66,69,100),((x-13,30),(x+9,36),(x+112,315),(x+62,315)))
                pg.draw.polygon(s,(74,76,108),((x-3,37),(x+2,42),(x+88,315),(x+72,315)))
                self.sources.append((left+x+31,143,144,(48,49,84),None,'window'))
        else:
            for key, a, b, _ in ROOMS[3:]:
                x0, x1 = a//2-left, b//2-left
                mid = (x0+x1)//2
                tint = {'pumps':(84,84,68),'lift':(58,71,78),'manifold':(83,74,61),
                        'gallery':(61,72,81),'press':(82,67,62),'seal':(78,68,68),
                        'warden':wall}[key]
                for x in (x0+41, x1-37):
                    arch(s,x,177,320,31,92,tint,14)
                    self.sources.append((left+x,276,56,(79,38,13),None,'torch'))
                if key in ('pumps','manifold','press'):
                    for offset in (-104,16,102):
                        x = mid+offset
                        pipe(s,[(x-39,31),(x+8,31),(x+16,57),(x+16,259)],tint)
                        gear(s,x,194-(offset%3)*17,30 if key=='press' else 22,tint)
                    self.chamber(s,mid,206,320,61,118,region,i)
                elif key in ('lift','gallery'):
                    for x in (mid-82, mid+87):
                        pg.draw.rect(s,shade(tint,.62),(x-5,18,10,302))
                        for y in range(23,315,9):
                            pg.draw.ellipse(s,shade(tint,1.30),(x-2,y,5,9),1)
                    arch(s,mid,142,320,78,119,tint,16)
                    self.sources.append((left+mid,124,144,(51,65,85),None,'window'))
                elif key == 'warden':
                    for x in (mid-151, mid+152):
                        pg.draw.ellipse(s,(44,35,39),(x-58,52,116,212))
                        pg.draw.ellipse(s,shade(tint,1.20),(x-57,53,112,209),3)
                        for y in (93,151,206):
                            pg.draw.arc(s,shade(tint,.91),(x-56,y,112,35),math.pi,math.tau,5)
                        pipe(s,[(x,54),(x,22),(x+50,22)],tint)
                    self.chamber(s,BOSS_X//2-left,172,320,98,139,region,i)
                    for x in (mid-89,mid+93):
                        self.mechanisms.append((left+x,291,46,tint,'channel'))
                else:
                    arch(s,mid,201,320,60,84,tint,10)
        # Broken brick and slag collect at the foot of architecture, away from ledge rims.
        for x in range(5,w,49):
            yy=318-rng.randrange(3,10)
            for j in range(rng.randrange(2,5)):
                xx=x+rng.randrange(16)
                pg.draw.polygon(s,shade(wall,.64+j*.10),((xx,318),(xx+2,yy+j),(xx+7,yy+j+1),(xx+9,318)))
        return s

    def build_transitions(self):
        """Blend an authored passage over neighboring plates; cache the crossfade."""
        strips = []
        half = 90
        for i, boundary in enumerate(self.region_starts[1:-1]):
            left, right = self.zones[i:i+2]
            w, h = half*2, left.get_height()
            passage = pg.Surface((w,h)).convert()
            a, b = REGIONS[i:i+2]
            for x in range(w):
                f = smooth(x/(w-1))
                color = tuple(round(k+(m-k)*f) for k,m in zip(a.wall,b.wall))
                pg.draw.line(passage,shade(color,.57),(x,0),(x,h-1))
            for j, x in enumerate((37,66,90,115,143)):
                wall = tuple((k+m)//2 for k,m in zip(a.wall,b.wall))
                arch(passage,x,146+abs(j-2)*7,321,26,78,shade(wall,.9+j*.065),12)
            for y in (104,112,274):
                pg.draw.line(passage,(105,83,65),(0,y),(w-1,y),2)
            # Both original edges fully disappear inside the recessed doorway.
            result = pg.Surface((w,h)).convert()
            result.blit(left,(0,0),(left.get_width()-half,0,half,h))
            result.blit(right,(half,0),(0,0,half,h))
            for x in range(w):
                column = passage.subsurface((x,0,1,h)).copy()
                alpha = round(255*smooth(min(x,w-1-x)/66))
                column.set_alpha(alpha)
                result.blit(column,(x,0))
            strips.append((boundary-half,result))
        return strips

    def chamber(self,s,x,spring,sill,w,crown,region,index):
        material = 'soot_covered' if index == 1 else 'obsidian'
        wall=region.wall
        arch(s,x,spring,sill,w,crown,shade(wall,1.21),19)
        arch(s,x,spring+17,sill,w-13,crown-12,shade(wall,.80),9)
        x0 = x-w+19
        pg.draw.polygon(s,(40,28,26),pointed(x,spring+26,sill-6,w-21,crown-18))
        for y in range(spring+33,sill-14,9):
            pg.draw.line(s,(58,32,28),(x0+4,y),(x+w-23,y),2)
        for j in (-1,1):
            px=x+j*(w+12)
            texture(s,(px-6,spring+4,13,sill-spring-4),material,shade(wall,.90),0 if j<0 else 6)
            for y in range(spring+8,sill-4,21):
                pg.draw.rect(s,shade(wall,1.15),(px-8,y,17,4))
        for xx in range(x-w+22,x+w-18,12 if index == 1 else 19):
            pg.draw.line(s,shade(wall,.53),(xx,spring+26),(xx+2,sill-8),4)
            pg.draw.line(s,shade(wall,1.12),(xx-1,spring+32),(xx+1,sill-9))
        texture(s,(x-w+8,sill-10,2*w-16,8),'forged_steel',shade(wall,1.14))
        a=self.region_starts[index]
        color,r=( (123,65,26),118 ) if index==1 else ((121,51,21),146)
        self.sources.append((a+x,sill-27,r,color,(a+x-w-5,a+x+w+5),'hearth'))

    def build_geometry(self, level):
        s=self.foreground
        for seq,oneway in ((level.solids,False),(level.oneways,True)):
            for world in seq:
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

    def animate_machinery(self, scene, ox, oy, t):
        for x, y, size, wall, kind in self.mechanisms:
            xx, yy = x-ox, y-oy
            if not -64 < xx < SIZE[0]+64:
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
            left,right=self.region_starts[i:i+2]
            a,b=max(ox,left),min(ox+SIZE[0],right)
            if a<b:
                s.blit(image,(a-ox,-oy),(a-left,0,b-a,image.get_height()))
        for x, strip in self.transitions:
            if x < ox+SIZE[0] and x+strip.get_width() > ox:
                s.blit(strip,(x-ox,-oy))
        self.animate_machinery(s, ox, oy, t)
        theatrical = lighting != 'original'
        start=max(0,ox)
        if theatrical:
            self.field.fill(AMBIENT)
            self.tungsten.visible(self.field, self.tungsten.direct, ox, oy)
        else:
            s.blit(self.foreground,(start-ox,-oy),(start,0,SIZE[0]-start+ox,self.foreground.get_height()))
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
            self.lit_geometry.blit(self.foreground,(start-ox,-oy),(start,0,SIZE[0]-start+ox,self.foreground.get_height()))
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
                pg.draw.line(s,(224,128,62),(xx-2,yy+1),(xx+2,yy+1),3)
                pg.draw.line(s,(255,200,106),(xx-1,yy),(xx+1,yy))
        for actor in actors:
            x,y=round(actor.x/2)-ox,round(actor.y/2)-oy
            if -30<x<SIZE[0]+30 and 0<y<SIZE[1] and (actor.on_ground if hasattr(actor,'on_ground') else True):
                light = self.field.get_at((x, min(y-2, SIZE[1]-1))) if 0 <= x < SIZE[0] else AMBIENT
                width = 20 if light[0] >= 170 else 15
                tone = (42,33,29) if light[0] >= 170 else (22,24,30)
                pg.draw.ellipse(s,tone,(x-width//2,y-1,width,3))
                pg.draw.ellipse(s,(17,17,22),(x-4,y-1,9,2))
        return s
