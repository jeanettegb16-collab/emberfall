"""Original Foundry study sprites: layered armor shapes on a shared foot anchor."""
from functools import lru_cache

import pygame as pg


INK=(24,24,26)
DARK=(52,52,53)
STEEL=(112,115,109)
EDGE=(179,168,139)
RUST=(111,55,46)
FIRE=(250,171,81)


@lru_cache(maxsize=32)
def sprite(kind, pose=0, facing=1, scale=1, weapon="blade"):
    art=pg.Surface((48,44),pg.SRCALPHA)

    def layer(points,color,outline=True):
        pg.draw.polygon(art,color,points)
        if outline: pg.draw.polygon(art,INK,points,1)

    def line(points,color): pg.draw.lines(art,color,False,points)

    if kind=='knight':
        stride=(0,5,-1)[pose]
        shoulder=(21+pose,17)
        layer([(17,14),(12,20),(9-stride,32),(10,38),(15,36),(18,32),(22,30),(23,18)],RUST)
        line([(15,21),(13,28),(12-stride//2,34)],(164,82,55))
        layer([(22,25),(26,29),(21-stride,39),(22-stride,42),(15-stride,42),(16-stride,38)],DARK)
        layer([(25,25),(29,27),(29+stride,35),(28+stride,39),(33+stride,40),(33+stride,42),(24+stride,42),(23+stride,39),(25,34)],STEEL)
        line([(27,29),(27+stride,35),(26+stride,39)],EDGE)
        layer([(17,14),(27,13),(30,18),(28,24),(26,29),(20,28),(17,24),(16,18)],DARK)
        layer([(21,15),(27,15),(28,20),(25,24),(21,24),(19,19)],STEEL)
        line([(20,21),(23,22),(26,20)],EDGE)
        line([(20,26),(25,26),(27,25)],RUST)
        layer([(19,7),(23,4),(28,6),(29,9),(32,10),(31,13),(27,15),(22,14),(19,12)],STEEL)
        line([(20,8),(23,6),(27,7)],EDGE)
        line([(25,10),(30,10)],INK)
        art.set_at((29,10),FIRE)
        line([(24,13),(28,13)],DARK)
        layer([shoulder,(25,16),(27,19),(26,22),(22,23),(19,20)],STEEL)
        hand=((29,26),(32,21),(33,14))[pose]
        layer([(23,20),(26,20),(hand[0]+1,hand[1]-1),(hand[0]+2,hand[1]+2),hand,(26,25)],DARK)
        x,y=hand
        if weapon == 'hammer':
            line([(x-6,y+6),(x+9,y-8)],(152,116,76))
            layer([(x+3,y-10),(x+9,y-15),(x+16,y-8),(x+10,y-2)],STEEL)
            line([(x+4,y-10),(x+9,y-14),(x+15,y-8)],EDGE)
        elif weapon == 'lance':
            for j in (0,5):
                layer([(x-3-j,y+2),(x+10-j,y-8),(x+13-j,y-8),(x+1-j,y+3)],(117,184,181))
        else:
            layer([(x-2,y+3),(x+2,y+4),(x+6,y+1),(x+12,y-9),(x+11,y-12),(x+7,y-8),(x+3,y-1)],STEEL)
            line([(x+5,y+1),(x+11,y-9)],(218,197,151))
            line([(x+1,y),(x+5,y+3)],(175,111,65))
    elif kind=='wick':
        layer([(18,13),(23,10),(28,17),(29,24),(27,28),(31,42),(25,39),(23,42),(18,39),(13,42),(16,29),(14,24)],(74,66,56))
        line([(19,23),(18,33),(17,37)],(114,94,71))
        line([(23,28),(24,35),(26,38)],(43,42,38))
        layer([(15,17),(15,12),(20,7),(24,7),(28,11),(28,15),(25,17),(25,20),(20,20)],(112,95,69))
        layer([(20,12),(26,11),(27,13),(25,18),(22,17)],INK,False)
        line([(23,13),(26,12)],(188,189,106))
        layer([(22,21),(26,19),(29,22),(33,18),(36,19),(34,23),(29,26),(24,25)],(107,90,70))
        line([(36,40),(36,13)],(118,105,68))
        layer([(33,13),(32,9),(35,5),(38,5),(40,9),(38,13)],(108,115,75))
        layer([(34,10),(35,7),(38,8),(37,11)],(202,225,141),False)
        if pose==2:
            for x,y in ((31,7),(40,5),(42,11),(35,2)):
                art.set_at((x,y),(221,232,162))
    else:
        layer([(13,31),(23,30),(22,37),(19,42),(10,42),(10,39)],DARK)
        layer([(23,30),(31,30),(34,39),(36,42),(26,42),(26,37)],(93,87,73))
        layer([(12,19),(16,14),(27,13),(35,17),(37,26),(32,34),(17,32),(12,28)],(92,79,62))
        layer([(16,17),(16,11),(21,7),(27,8),(30,11),(29,17),(24,20),(18,19)],(124,110,86))
        line([(21,13),(28,12)],INK)
        line([(24,13),(27,12)],(229,123,66))
        layer([(29,17),(38,16),(43,21),(41,33),(34,39),(29,34),(27,24)],(107,86,63))
        line([(29,22),(35,18),(39,19),(41,22),(39,32),(34,36)],(172,140,95))
        line([(36,22),(34,30),(35,33)],(63,52,43))
        line([(15,22),(20,21),(24,23)],(166,138,94))
    if facing<0: art=pg.transform.flip(art,True,False)
    return pg.transform.scale_by(art,scale) if scale!=1 else art


def hud(target, scale):
    panel=pg.Surface((139,35),pg.SRCALPHA)
    pg.draw.polygon(panel,(31,29,27,240),[(0,5),(5,0),(133,0),(138,5),(138,29),(133,34),(5,34),(0,29)])
    pg.draw.lines(panel,(117,97,67),True,[(0,5),(5,0),(133,0),(138,5),(138,29),(133,34),(5,34),(0,29)])
    pg.draw.polygon(panel,(179,137,79),[(8,16),(15,6),(19,16),(15,24)])
    for y,w,col in ((9,104,(147,63,49)),(19,73,(126,135,92))):
        pg.draw.rect(panel,(58,49,41),(25,y,103,6))
        pg.draw.rect(panel,col,(25,y,w,6))
        pg.draw.line(panel,tuple(t+22 for t in col),(25,y),(24+w,y))
    target.blit(pg.transform.scale_by(panel,scale),(12*scale,12*scale))
    label=pg.font.Font(None,18).render('F O U N D R Y   W O R K S',False,(187,169,135))
    label=pg.transform.scale_by(label,scale)
    target.blit(label,(target.get_width()-label.get_width()-16*scale,16*scale))
