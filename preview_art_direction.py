"""Opt-in Foundry art-direction plate. No changes to simulation or default renderer."""
import argparse
from functools import lru_cache
import math
from pathlib import Path
import random

import pygame as pg

from foundry_lighting import pointed, response, fill_tiles
from preview_foundry import fixture
from study_sprites import sprite, hud


SIZE = (640, 360)
MODES = {'pixel': (1, 0), 'procedural': (2, 2), 'hybrid': (2, 1)}
FURNACE = (359, 287)
STONE = ('weathered_masonry', (83, 77, 70))
IRON = ('corroded_iron', (64, 67, 63))
STEEL = ('forged_steel', (80, 81, 76))


class Plate:
    def __init__(self, mode):
        self.scale, self.detail = MODES[mode]
        self.image = pg.Surface(tuple(n*self.scale for n in SIZE)).convert()

    def coords(self, points):
        return [(round(x*self.scale), round(y*self.scale)) for x, y in points]

    def poly(self, points, col, material=None, face=1, shadow=1):
        pts = self.coords(points)
        if material:
            x = sum(p[0] for p in points)/len(points)
            y = sum(p[1] for p in points)/len(points)
            vx, vy = FURNACE[0]-x, FURNACE[1]-y
            fall = max(0, 1-math.hypot(vx, vy)/165)**1.7
            # The furnace left pier screens the lower wall behind it.
            if x < 315 and y > 247:
                fall *= .24
            warm = 1.3*fall*max(.13, face)*shadow
            col = tuple(min(230, round(k*(.77+warm*a))) for k,a in zip(col,(1.55,.70,.23)))
            if self.detail:
                mask = pg.draw.polygon(self.image, col, pts)
                if not mask.width or not mask.height:
                    return
                tex = self.tile(material, round(math.atan2(vy, vx)*12/math.tau)%12, col)
                patch = pg.Surface(mask.size, pg.SRCALPHA)
                pg.draw.polygon(patch, (255,255,255,255), [(x-mask.x,y-mask.y) for x,y in pts])
                fill_tiles(patch, patch.get_rect(), tex)
                # Keep the texture in the authored silhouette, including beveled corners.
                clip = pg.Surface(mask.size, pg.SRCALPHA)
                pg.draw.polygon(clip, (255,255,255,255), [(x-mask.x,y-mask.y) for x,y in pts])
                patch.blit(clip, (0,0), special_flags=pg.BLEND_RGBA_MULT)
                self.image.blit(patch, mask)
                return
        pg.draw.polygon(self.image, col, pts)

    @lru_cache(maxsize=192)
    def tile(self, name, direction, color):
        size = 64 if self.detail == 2 else 32
        raw = response(name, 19, direction, size).copy()
        raw.fill((175,166,153), special_flags=pg.BLEND_RGB_MULT)
        base = pg.Surface((size,size)).convert()
        base.fill(color)
        raw.set_alpha(107 if self.detail==2 else 57)
        base.blit(raw,(0,0))
        return pg.transform.scale(base,(64,64)) if size == 32 else base

    def line(self, points, color, width=1):
        pg.draw.lines(self.image,color,False,self.coords(points),width*self.scale)

    def box(self, x,y,w,h, color, material=None, **kw):
        if w > 0 and h > 0:
            self.poly([(x,y),(x+w-1,y),(x+w-1,y+h-1),(x,y+h-1)],color,material,**kw)

    def block(self, x,y,w,h, material=STONE, tone=0, shadow=1):
        name, rgb = material
        col = tuple(k+tone for k in rgb)
        self.poly([(x+2,y),(x+w-3,y),(x+w-1,y+2),(x+w-1,y+h-2),
                   (x+w-3,y+h-1),(x,y+h-1),(x,y+2)],col,name,shadow=shadow)
        self.line([(x+2,y),(x+w-3,y)],tuple(round(c*1.19) for c in col))
        self.line([(x,y+h-1),(x+w-1,y+h-1)],(29,29,29))

    def arch(self, x, spring, base, width, crown, thickness, ruined=False):
        inner = pointed(x,spring,base,width,crown)
        outer = pointed(x,spring-3,base,width+thickness,crown+thickness)
        self.poly(outer,(22,22,24))
        # Lay individual tapered voussoirs around the opening, leaving mortar gaps.
        for i in range(1,len(inner)-2):
            cuts = 2
            for j in range(cuts):
                if ruined and (i,j) in ((2,1),(3,0)):
                    continue
                a,b = (j+.027)/cuts,(j+.96)/cuts
                def lerp(p,q,t): return tuple(u+(v-u)*t for u,v in zip(p,q))
                p,q=lerp(inner[i],inner[i+1],a),lerp(inner[i],inner[i+1],b)
                r,s=lerp(outer[i],outer[i+1],a),lerp(outer[i],outer[i+1],b)
                value = 7 if i<5 else -3
                self.poly([p,q,s,r],(77+value,72+value,65+value),STONE[0],face=1 if i<5 else .4)
                self.line([r,s],(105+value,96+value,80+value))
        apex = spring-crown
        self.poly([(x-6,apex-thickness-5),(x+6,apex-thickness-5),(x+4,apex+3),(x-4,apex+3)],(102,89,72),STONE[0])
        for side in (-1,1):
            left=x+side*width-(thickness if side<0 else 0)
            for y in range(spring+2,base-6,14):
                self.block(left,y,thickness,min(13,base-y),tone=(y%5)-4)
            self.block(left-4,spring-2,thickness+8,6,tone=12)
            self.block(left-5,base-7,thickness+10,7,tone=5)

    def pipe(self, points):
        self.line(points,(19,22,22),10)
        self.line(points,(57,54,44),7)
        self.line([(x,y-2) for x,y in points],(87,76,55),2)
        for x,y in points[1:-1]:
            self.block(x-7,y-6,14,12,IRON,tone=5)

    def background(self):
        for y in range(self.image.get_height()):
            t=y/self.image.get_height()
            pg.draw.line(self.image,(round(39+24*t),round(44+20*t),round(45+13*t)),(0,y),(self.image.get_width(),y))
        for x,y,w in ((40,122,19),(99,89,26),(160,112,15),(246,94,22),(424,107,16),(476,80,25),(574,105,18)):
            self.poly([(x-w,316),(x-w,y+31),(x,y),(x+w,y+31),(x+w,316)],(48,53,51))
            self.line([(x-3,y+22),(x-3,259)],(64,65,58),2)
        for x,w,p in ((66,49,181),(208,58,166),(496,65,164),(628,48,184)):
            outline=pointed(x,p,321,w,95)
            self.line(outline,(71,72,64),5)
            self.line(outline,(59,62,56),2)
            self.line([(x,p-75),(x,312)],(55,59,54),2)
        self.line([(0,209),(640,209)],(53,56,51),3)
        self.pipe([(-8,118),(106,118),(122,137),(309,137),(331,157),(331,232)])
        self.pipe([(395,270),(395,174),(414,155),(583,155),(609,128),(648,128)])
        for x in (15,557,614):
            self.block(x-11,62,23,258,tone=-17,shadow=.2)
            for y in range(74,312,20):
                self.line([(x-9,y),(x+9,y)],(43,42,40))
            self.block(x-15,119,31,9,tone=-10)

    def furnace(self):
        self.arch(359,225,315,42,76,15,True)
        self.arch(359,243,315,27,51,10)
        self.poly(pointed(359,250,312,24,42),(37,26,23))
        for i,(w,c) in enumerate(((16,(104,47,33)),(12,(156,58,26)),(9,(210,91,37)),(5,(249,149,62)))):
            self.poly([(359-w,310),(351-w,296),(355-w,273+i*4),(356,257+i*6),
                       (365+w,286),(363+w,303),(370+w//2,310)],c)
        self.poly([(350,309),(357,291),(363,300),(365,277),(371,306),(370,310)],(255,203,115))
        for x in (338,350,362,374):
            self.line([(x,254),(x+3,304)],(51,38,31),2)
            self.line([(x+1,282),(x+3,302)],(121,59,37))
        self.block(330,311,59,9,STEEL,tone=12)
        # Slag broken into channels beneath the lip, not a full-width strip.
        self.poly([(345,317),(363,317),(369,320),(387,321),(374,324),(350,323),(341,320)],(124,48,27))
        self.line([(354,318),(363,319),(369,322),(379,322)],(230,101,44))

    def geometry(self,g):
        origin=g.cam.x
        for rect in g.level.solids:
            if rect.right < origin or rect.left > origin+1280: continue
            l,r=max(0,int((rect.left-origin)/2)),min(640,int((rect.right-origin)/2))
            y=rect.top/2
            self.box(l,y,r-l,min(360,rect.bottom/2)-y,(35,33,30))
            for row in range(3):
                for x in range(l-(row%2)*13,r,27):
                    left=max(x,l)
                    width=min(x+26,r)-left
                    if width>3 and y+row*12+11 < rect.bottom/2:
                        self.block(left,y+2+row*12,width,11,tone=((x+row*3)%7)-6)
            self.line([(l,y),(r-1,y)],(142,126,98),2)
        for rect in g.level.oneways:
            if rect.right < origin or rect.left > origin+1280: continue
            l,r=max(0,int((rect.left-origin)/2)),min(640,int((rect.right-origin)/2))
            y=rect.top/2
            for x in range(l+16,r-9,78):
                self.box(x-4,y+6,13,320-y-6,(32,34,31))
                self.box(x-2,y+6,6,320-y-6,(68,63,49),IRON[0],face=.4)
                self.line([(x-23,y+6),(x,y+35),(x+24,y+6)],(31,33,30),5)
                self.line([(x-23,y+6),(x,y+35),(x+24,y+6)],(88,77,57),2)
                self.block(x-7,311,18,9,IRON,tone=4)
            self.box(l,y+1,r-l,8,(51,53,46),STEEL[0])
            for x in range(l+3,r-2,6): self.box(x,y+4,2,2,(22,24,23))
            self.line([(l,y),(r-1,y)],(150,132,98))


def render(game, mode, pose=0):
    p=Plate(mode)
    p.background(); p.furnace(); p.geometry(game)
    p.tile.cache_clear()
    for item in game.level.coins:
        if item['taken']: continue
        x=(item['x']-game.cam.x)/2; y=item['y']/2
        if 0<x<640:
            p.poly([(x-2,y),(x,y-3),(x+2,y),(x,y+3)],(208,159,88))
    for item in game.level.relics:
        if item['taken']: continue
        x=(item['x']-game.cam.x)/2; y=item['y']/2
        if 0<x<640:
            p.poly([(x-5,y+1),(x,y-5),(x+5,y-3),(x+4,y+3),(x,y+5)],(37,42,40))
            p.line([(x-4,y),(x+3,y-3),(x+1,y+2)],(179,201,179))
    rng=random.Random(71)
    for _ in range(17):
        x,y=359+rng.randrange(-33,39),rng.randrange(202,275)
        p.box(x,y,1,1,rng.choice([(148,69,37),(197,109,54),(108,65,43)]))
    for e in [game.player,*game.enemies]:
        x=(e.x-game.cam.x)/2; y=e.y/2
        kind=getattr(e,'kind','knight')
        p.line([(x-9,y),(x+9,y)],(29,24,23),2)
        s=sprite(kind, pose if kind=='knight' else 2 if kind=='wick' else 0, getattr(e,'facing',1),p.scale)
        p.image.blit(s,(round(x*p.scale)-s.get_width()//2,round(y*p.scale)-s.get_height()+p.scale))
    hud(p.image,p.scale)
    return pg.transform.scale(p.image,(1280,720)) if p.scale==1 else p.image


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('art-review'))
    parser.add_argument('--window',action='store_true')
    args=parser.parse_args()
    pg.display.init(); pg.font.init()
    view=pg.display.set_mode((1280,720),0 if args.window else pg.HIDDEN)
    game=fixture(); args.output.mkdir(exist_ok=True,parents=True)
    frames=[render(game,mode) for mode in MODES]
    for mode,frame in zip(MODES,frames):
        pg.image.save(frame,args.output/f'{mode}.png')
    pose_strip=pg.Surface((480,200)); pose_strip.fill((40,40,38))
    for i,(kind,pose) in enumerate([('knight',0),('knight',1),('knight',2),('wick',2),('bulwark',0)]):
        s=sprite(kind,pose,1,1)
        pose_strip.blit(pg.transform.scale_by(s,2),(i*96+5,36))
    pg.image.save(pose_strip,args.output/'poses.png')
    if args.window:
        pg.display.set_caption('EMBERFALL - Foundry art studies | 1 Pixel  2 Procedural  3 Hybrid')
        idx=0; clock=pg.time.Clock(); alive=True
        while alive:
            for event in pg.event.get():
                if event.type==pg.QUIT or (event.type==pg.KEYDOWN and event.key==pg.K_ESCAPE): alive=False
                if event.type==pg.KEYDOWN and pg.K_1<=event.key<=pg.K_3: idx=event.key-pg.K_1
            view.blit(frames[idx],(0,0)); pg.display.flip(); clock.tick(60)


if __name__=='__main__':
    main()
