"""Four authored side-on spaces on the production pixel grid."""
import math
import random

import pygame as pg

from atmosphere import Noise, clamp
from data import AREAS, BOSS_X, GROUND_Y, ROOMS
from functools import lru_cache

# Native-pixel passage half-length and opening lintel, shared with collision.
PASSAGES = ((AREAS[1][0]//2, 76, 158), (AREAS[2][0]//2, 72, 166),
            (AREAS[3][0]//2, 82, 151))


def stone(s, box, color, seed, course=16):
    from pixel_world import texture, shade
    x,y,w,h = box
    texture(s, box, 'weathered_masonry', color)
    rng = random.Random(seed)
    for i, yy in enumerate(range(y+course, y+h, course)):
        pg.draw.line(s, shade(color,.52),(x,yy),(x+w-1,yy))
        pg.draw.line(s, shade(color,1.14),(x,yy+1),(x+w-1,yy+1))
        xx = x+8+(i%2)*17
        while xx<x+w-2:
            pg.draw.line(s,shade(color,.54),(xx,yy-course+2),(xx,yy))
            xx += rng.randrange(25,48)


@lru_cache(maxsize=1)
def cloud_tile():
    n = Noise(746)
    raw = bytearray()
    for y in range(72):
        for x in range(256):
            u,v = x/8, y/11
            d = n.fbm(u + .75*n.sample(u,v), v)
            a = clamp((d-.40)*2.7)*clamp(y/12)*clamp((71-y)/20)
            raw.extend((202,209,207,round(164*a)))
    return pg.transform.scale(pg.image.frombytes(bytes(raw),(256,72),'RGBA'),(768,144)).convert_alpha()


def gate(s, world, left, region):
    from pixel_world import shade
    w = s.get_width()
    for y in range(s.get_height()):
        f=min(1,y/290)
        pg.draw.line(s,(round(90+67*f),round(111+58*f),round(132+42*f)),(0,y),(w,y))
    rng = random.Random(72)
    for base,col,amp in ((249,(101,111,120),53),(287,(76,89,96),57)):
        ridge=[(x,base-rng.randrange(10,amp)) for x in range(-18,w+26,21)]
        pg.draw.polygon(s,col,[(-18,320),*ridge,(w+25,320)])
    # The snapped curtain wall is below the open sky; two ruined towers frame it.
    wall=(83,90,91)
    for x,y,ww in ((0,174,112),(201,237,147),(431,211,112),(565,174,140)):
        stone(s,(x,y,ww,320-y),wall,x)
        for i in range(x+5,x+ww-12,26):
            if (i//7)%4!=0:
                stone(s,(i,y-12,15,13),shade(wall,1.08),i)
    for x, y in ((110,143),(523,105)):
        stone(s,(x-22,y,47,320-y),(65,73,77),x,19)
        pg.draw.polygon(s,(72,78,79),((x-25,y+11),(x-24,y-17),(x-9,y-25),(x+6,y-14),(x+15,y-19),(x+24,y+9)))
        pg.draw.rect(s,(39,52,62),(x-3,y+25,5,25))
    for x in range(17,w,39):
        y=308-rng.randrange(0,23)
        pg.draw.polygon(s,(49,56,59),((x-12,319),(x-8,y+4),(x+1,y),(x+11,y+5),(x+16,319)))
        pg.draw.lines(s,(108,119,118),False,((x-8,y+4),(x+1,y),(x+11,y+5)))


def foundry(s, world, left, reg):
    from pixel_world import pipe, gear, shade, texture
    w=s.get_width()
    texture(s,(0,0,w,324),'corroded_iron',(50,50,47))
    # Longitudinal, low roof; perspective is carried by horizontal service runs.
    for y,h in ((0,57),(62,17),(96,13),(299,17)):
        texture(s,(0,y,w,h),'forged_steel',(79,77,65 if y<70 else 71))
        pg.draw.line(s,(128,117,93),(0,y+h-2),(w,y+h-2),2)
    pipe(s,[(-10,73),(135,73),(163,126),(608,126),(660,79),(w+10,79)],(119,94,65))
    pipe(s,[(-8,99),(100,99),(118,144),(480,144),(524,178),(w+8,178)],(92,92,82))
    for x in (111,384,662):
        texture(s,(x-50,96,101,197),'forged_steel',(84,83,71))
        pg.draw.polygon(s,(41,41,36),((x-47,158),(x-31,131),(x+31,131),(x+47,158),(x+36,236),(x-36,236)))
        pg.draw.rect(s,(25,21,19),(x-31,174,63,62))
        pg.draw.rect(s,(143,88,54),(x-34,170,69,70),3)
        for dx in (-26,0,26):
            pg.draw.rect(s,(110,111,94),(x+dx-2,234,4,47))
        world.sources.append((left+x,217,86,(140,78,39),(left+x-51,left+x+51),'hearth'))
    for x in (240,515):
        pg.draw.rect(s,(32,33,33),(x-27,86,54,44))
        pg.draw.rect(s,(136,121,86),(x-25,92,50,7))
        for dx in (-16,16):
            pg.draw.line(s,(118,118,105),(x+dx,112),(x+dx,220),4)
        world.mechanisms.append((left+x,203,22,(126,119,93),'piston'))
        gear(s,x,254,33,(105,103,86))
        world.mechanisms.append((left+x,254,33,(105,103,86),'wheel'))
    for x in range(0,w,17):
        pg.draw.circle(s,(128,121,96),(x,306),5,1)


def spire(s, world, left, reg):
    from pixel_world import gear, texture
    w=s.get_width()
    s.fill((31,38,50))
    for x in (75,330,585):
        # Straight vertical light wells rather than a row of arched rooms.
        pg.draw.rect(s,(134,149,170),(x,-18,134,275))
        for i in range(4):
            y=i*55
            pg.draw.rect(s,(109+i*6,126+i*6,155+i*4),(x+7,y,120,53))
            pg.draw.line(s,(55,67,86),(x,y),(x+134,y),4)
        for dx in (0,41,87,131):
            pg.draw.rect(s,(46,55,69),(x+dx,0,6,257))
        pg.draw.polygon(s,(61,75,91),((x,257),(x+134,257),(x+119,275),(x+15,275)))
    for x in (26,257,521,717):
        texture(s,(x-17,0,34,323),'fractured_stone',(70,77,92))
        pg.draw.line(s,(120,133,148),(x-14,0),(x-14,318),3)
    for x,y,r in ((221,94,76),(331,179,49),(563,80,68)):
        gear(s,x,y,r,(79,90,104))
        world.mechanisms.append((left+x,y,r,(84,97,111),'wheel'))
    for x in (156,452,666):
        for dx in (-24,24):
            pg.draw.line(s,(133,145,152),(x+dx,0),(x+dx,319),2)
        pg.draw.rect(s,(52,65,78),(x-37,264,74,13))
        pg.draw.rect(s,(122,142,153),(x-37,261,74,3))
        world.mechanisms.append((left+x,224,26,(129,143,149),'lift'))


def furnace(s, world, left, reg):
    from pixel_world import texture, pipe, shade
    w=s.get_width()
    s.fill((40,33,37))
    texture(s,(0,0,w,322),'obsidian',(55,45,46))
    for key,a,b,_ in ROOMS[3:]:
        lo,hi=a//2-left,b//2-left
        mid=(lo+hi)//2
        width=hi-lo
        for dx in (22,width-31):
            x=lo+dx
            pg.draw.polygon(s,(32,29,33),((x-12,0),(x+38,0),(x+24,80),(x+19,269),(x+35,321),(x-21,321)))
            pg.draw.lines(s,(98,76,69),False,((x+34,0),(x+20,80),(x+15,269),(x+32,319)),3)
        for y in (40,94,263,317):
            pg.draw.line(s,(69,58,60),(lo+15,y),(hi-12,y),3)
        points = (mid-132,mid+146) if key=='warden' else (mid,)
        for x in points:
            radius=64 if key=='warden' else 67
            # Domed riveted pressure jacket around a dark refractory insert.
            pg.draw.rect(s,(33,27,31),(x-radius,17,radius*2,268),border_radius=38)
            pg.draw.rect(s,(89,64,59),(x-radius+5,21,radius*2-10,257),3,border_radius=33)
            pg.draw.rect(s,(58,45,45),(x-radius+12,30,radius*2-24,241),border_radius=25)
            for y in (84,146,212):
                pg.draw.rect(s,(99,75,65),(x-radius+4,y,2*radius-8,9))
                for xx in range(x-radius+10,x+radius-7,14):
                    pg.draw.circle(s,(139,105,79),(xx,y+4),2)
            pipe(s,[(x-29,47),(x-29,13),(x+58,13)],(106,75,63))
        if key=='warden':
            x=BOSS_X//2-left
            stone(s,(x-75,123,150,139),(67,52,49),324,13)
            pg.draw.polygon(s,(31,22,24),((x-72,257),(x-63,146),(x+63,146),(x+72,257)))
            pg.draw.rect(s,(103,64,49),(x-67,196,135,51),4)
            world.sources.append((left+x,237,114,(160,81,37),(left+x-71,left+x+71),'hearth'))
        for x in (mid-111,mid+123):
            world.mechanisms.append((left+x,296,51,(100,69,61),'channel'))


BUILDERS = (gate, foundry, spire, furnace)


def passage(index, half, lintel, height):
    from pixel_world import texture, shade
    w=2*half
    s=pg.Surface((w,height)).convert()
    color=((77,84,84),(71,77,79),(78,62,63))[index]
    s.fill(shade(color,.41))
    if index==0:
        stone(s,(0,0,w,lintel),color,67)
    else:
        texture(s,(0,0,w,lintel),'forged_steel',color)
        for x in range(11,w,22):
            pg.draw.line(s,shade(color,.57),(x,0),(x-9,lintel-13),3)
    floor=GROUND_Y//2
    # Opaque wall above the tunnel, dark rear wall across its length, and jamb returns.
    pg.draw.rect(s,shade(color,.64),(0,lintel-16,w,16))
    pg.draw.polygon(s,shade(color,.73),((0,lintel),(21,lintel+20),(w-21,lintel+20),(w-1,lintel)))
    for x in (0,w-18):
        pg.draw.rect(s,shade(color,.78),(x,lintel,18,floor-lintel))
        pg.draw.line(s,shade(color,1.33),(x+2,lintel),(x+2,floor-1),3)
    for x in (23,w-24):
        pg.draw.line(s,shade(color,1.1),(x,lintel+26),(x,lintel+44),4)
    pg.draw.rect(s,shade(color,.74),(18,floor-8,w-36,8))
    return s
