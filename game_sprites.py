"""Authored pixel poses for the production renderer. Feet are at (48, 76).

Pose selection observes existing simulation state; no animation drives motion,
attack windows, or collision. Surfaces are built once per pose/facing.
"""
from functools import lru_cache
import math

import pygame as pg

import extra_art
import scene_art
from study_sprites import INK, DARK, STEEL, EDGE, RUST, FIRE, sprite

ANCHOR = (48, 76)
SIZE = (96, 78)

# Pelvis, head, front shoulder, weapon hand, front heel, rear heel, cape tip,
# and a weapon direction (eighth turns). Values are relative to the foot anchor.
KNIGHT = {
    'idle': ((0,-12),(1,-28),(3,-21),(8,-14),(5,0),(-5,0),(-10,-4),7),
    'breath': ((0,-12),(1,-27),(3,-20),(8,-14),(5,0),(-5,0),(-12,-5),7),
    'stride': ((1,-12),(4,-27),(5,-21),(9,-16),(11,0),(-10,-1),(-19,-9),7),
    'plant': ((1,-10),(4,-25),(5,-19),(6,-15),(8,0),(-8,0),(-17,-5),7),
    'pass': ((2,-13),(4,-29),(5,-22),(11,-16),(1,0),(-7,-5),(-19,-11),7),
    'lift': ((2,-14),(5,-30),(5,-23),(10,-17),(-4,0),(9,-5),(-20,-13),7),
    'jump': ((2,-13),(4,-29),(6,-22),(11,-22),(12,-7),(-4,-2),(-17,-4),6),
    'fall': ((0,-12),(2,-29),(5,-21),(12,-16),(9,0),(-9,-3),(-18,-20),0),
    'land': ((0,-8),(6,-19),(8,-14),(15,-9),(11,0),(-8,0),(-16,-4),1),
    'guard': ((-2,-11),(1,-26),(2,-19),(12,-17),(9,0),(-9,0),(-13,-5),6),
    'crouch': ((-1,-6),(3,-19),(5,-12),(10,-9),(10,0),(-7,0),(-14,-3),7),
    'dodge': ((-3,-8),(12,-17),(7,-13),(18,-11),(14,-3),(-13,0),(-24,-12),0),
    'hurt': ((0,-11),(-5,-24),(-4,-17),(-8,-11),(8,0),(-9,0),(-19,-16),3),
    'collapse': ((-1,-6),(-9,-15),(-6,-11),(-13,-8),(8,0),(-8,0),(-18,-5),3),
    'dead': ((1,-2),(-12,-4),(-7,-4),(-17,-1),(8,0),(0,0),(-11,-1),4),
    'blade_draw': ((-2,-10),(-1,-26),(-2,-20),(-12,-22),(6,0),(-8,0),(-15,-7),5),
    'blade_cut': ((3,-10),(8,-23),(9,-18),(19,-18),(12,0),(-8,0),(-20,-13),0),
    'blade_rise': ((0,-11),(7,-26),(8,-19),(16,-23),(11,0),(-7,-2),(-19,-8),7),
    'blade_finish': ((3,-8),(10,-20),(11,-15),(18,-11),(13,0),(-9,-1),(-21,-16),1),
    'blade_follow': ((2,-9),(7,-22),(8,-16),(13,-8),(11,0),(-8,0),(-17,-4),1),
    'hammer_draw': ((-2,-10),(0,-26),(2,-21),(-5,-27),(8,0),(-10,0),(-14,-7),5),
    'hammer_high': ((0,-12),(3,-27),(4,-21),(10,-32),(8,0),(-10,0),(-15,-7),6),
    'hammer_hit': ((3,-8),(10,-20),(11,-16),(21,-9),(14,0),(-9,0),(-21,-15),1),
    'hammer_follow': ((1,-8),(8,-19),(9,-14),(12,-10),(12,0),(-8,0),(-13,-4),1),
    'arc_draw': ((-1,-11),(3,-26),(5,-21),(12,-17),(10,0),(-9,0),(-15,-5),0),
    'arc_charge': ((-2,-9),(0,-24),(2,-19),(9,-17),(10,0),(-12,0),(-16,-5),0),
    'arc_hit': ((-4,-11),(-2,-27),(1,-22),(9,-19),(10,0),(-12,0),(-21,-7),0),
    'arc_follow': ((-2,-11),(1,-25),(4,-20),(9,-14),(8,0),(-9,0),(-12,-5),1),
    'lance_draw': ((-3,-10),(0,-24),(1,-18),(-8,-15),(8,0),(-11,0),(-16,-6),0),
    'lance_hit': ((4,-8),(12,-18),(11,-14),(20,-15),(16,0),(-12,-1),(-24,-12),0),
    'lance_follow': ((2,-10),(5,-23),(7,-18),(11,-14),(11,0),(-8,0),(-17,-5),0),
}


def knight_pose(p, time):
    if p.hp <= 0:
        return 'collapse' if p.g.die_t > 1.24 else 'dead'
    if p.hurt_t > .09:
        return 'hurt'
    if p.dash_t > 0:
        return 'dodge'
    if p.atk:
        a = p.atk
        w = a['weapon']
        phase = a['phase']
        progress = a['t'] / max(.001, a['data'][phase])
        if phase == 'startup':
            if w == 'arc' and a['kind'] == 'heavy':
                return 'arc_charge'
            return 'hammer_high' if w == 'hammer' and progress >= .52 else w+'_draw'
        if phase == 'recovery':
            return w+'_follow' if progress < .78 else 'plant'
        if w == 'blade':
            return 'blade_finish' if a.get('kind') == 'heavy' or a['stage'] == 2 else 'blade_rise' if a['stage'] == 1 else 'blade_cut'
        return w+'_hit'
    if not p.on_ground:
        return 'jump' if p.vy < -45 else 'fall'
    if getattr(p, "guarding", False):
        return "guard"
    if getattr(p, "crouching", False):
        return "crouch"
    if p.land_pose_t > 0:
        return 'land'
    if abs(p.vx) > 42:
        return ('stride','plant','pass','lift')[int(p.walk_phase*4)%4]
    return 'breath' if int(time*2.2)%5 == 3 else 'idle'


def canvas():
    image = pg.Surface(SIZE, pg.SRCALPHA)

    def poly(points, color, border=INK):
        ps = [(x+ANCHOR[0],y+ANCHOR[1]) for x,y in points]
        pg.draw.polygon(image,color,ps)
        if border is not None:
            pg.draw.polygon(image,border,ps,1)

    def line(points,color,width=1):
        pg.draw.lines(image,color,False,[(x+ANCHOR[0],y+ANCHOR[1]) for x,y in points],width)

    return image,poly,line


def finish(image, facing):
    if facing < 0:
        image=pg.transform.flip(image,True,False)
        # Flip about the integer foot anchor rather than the half-pixel center.
        shifted=pg.Surface(SIZE,pg.SRCALPHA)
        shifted.blit(image,(1,0))
        image=shifted
    return pg.transform.scale_by(image,2)


def _knight_body(poly, line, pose, weapon):
    (px,py),(hx,hy),(sx,sy),(wx,wy),(fx,fy),(rx,ry),(cx,cy),angle=KNIGHT[pose]
    # Cape and greaves create broad silhouette changes, independent of the weapon.
    poly([(sx-6,sy-3),(sx-3,sy+7),(px-6,py+5),(cx+4,cy-2),(cx,cy),
          (cx-2,cy-4),(cx+1,cy-12),(sx-7,sy+2)],RUST)
    line([(sx-6,sy),(cx+3,cy-8),(cx+2,cy-3)],(158,77,54))
    for (x,y),tone in (((rx,ry),DARK),((fx,fy),STEEL)):
        kx=(px+x)//2+(3 if x>=px else -2)
        ky=(py+y)//2
        poly([(px-4,py-1),(px+4,py-2),(kx+3,ky),(x+2,y-4),(x+5,y-2),
              (x+5,y),(x-3,y),(x-4,y-4),(kx-3,ky+1)],tone)
        if tone==STEEL:
            line([(kx+1,ky),(x,y-4),(x+3,y-2)],EDGE)
    poly([(sx-8,sy-1),(sx-2,sy-5),(sx+4,sy-3),(sx+6,sy+2),(px+4,py+2),
          (px-4,py+2),(sx-6,sy+5)],DARK)
    poly([(sx-5,sy-2),(sx+1,sy-3),(sx+4,sy+1),(sx,sy+6),(px-3,py-1)],STEEL)
    line([(sx-3,sy),(sx,sy+2),(sx+2,sy+1)],EDGE)
    line([(px-3,py),(px+3,py-1)],(142,80,57))
    poly([(hx-6,hy),(hx-3,hy-5),(hx+3,hy-5),(hx+5,hy-2),(hx+8,hy),
          (hx+6,hy+3),(hx+2,hy+5),(hx-4,hy+4)],STEEL)
    line([(hx-5,hy-1),(hx-2,hy-4),(hx+2,hy-4)],EDGE)
    line([(hx+1,hy),(hx+6,hy)],INK)
    line([(hx+4,hy),(hx+5,hy)],FIRE)
    poly([(sx-2,sy-4),(sx+3,sy-4),(sx+6,sy+1),(wx+2,wy-2),
          (wx+3,wy+2),(wx,wy+3),(sx,sy+4),(sx-4,sy+1)],STEEL)
def _knight_weapon(poly, line, pose, weapon, direction=None):
    (px,py),(hx,hy),(sx,sy),(wx,wy),(fx,fy),(rx,ry),(cx,cy),angle=KNIGHT[pose]
    a=(angle if direction is None else direction)*math.tau/8
    dx,dy=math.cos(a),math.sin(a)

    def point(lateral,side=0):
        return round(wx+dx*lateral-dy*side),round(wy+dy*lateral+dx*side)

    if weapon == 'arc':
        poly([point(-10,-2),point(-5,-5),point(7,-5),point(10,-3),point(13,3),
              point(6,4),point(1,6),point(-5,3),point(-10,3)], (109,83,60))
        line([point(-7,-3),point(9,-3)], (192,149,92), 2)
        for side in (-3,3):
            line([point(9,side),point(20,side)], STEEL, 2)
            line([point(17,side),point(21,side)], (142,225,203), 2)
        glow = (217,255,244) if pose in ('arc_hit','arc_charge') else (93,183,163)
        line([point(-3,0),point(6,0)], glow, 2)
        if pose == 'arc_hit':
            poly([point(20,-5),point(29,0),point(20,5),point(23,0)], glow, None)
    elif weapon=='hammer':
        line([point(-7),point(16)],(154,117,77),2)
        poly([point(10,-5),point(17,-6),point(20,-3),point(20,4),point(12,5),point(9,2)],STEEL)
        line([point(10,-5),point(17,-6),point(19,-3)],EDGE)
    elif weapon=='lance':
        for shift in (4,0):
            line([point(-7,shift),point(17,shift)],(110,119,111))
            poly([point(13,shift-2),point(23,shift),point(15,shift+2)],(143,210,195),None)
    else:
        poly([point(-5,-1),point(1,-1),point(8,-3),point(21),point(9,3),point(1,1),point(-5,1)],STEEL)
        line([point(5,-1),point(21)],(221,201,156))
        line([point(2,-3),point(2,3)],(184,117,71))


# Authored swing order for the runtime library's normalized progress clips.
WEAPON_CLIPS = {'blade': ('blade_draw','blade_cut','blade_rise','blade_finish','blade_follow'),
                'hammer': ('hammer_draw','hammer_high','hammer_hit','hammer_follow'),
                'lance': ('lance_draw','lance_hit','lance_follow'),
                'arc': ('arc_draw','arc_charge','arc_hit','arc_follow')}


def body_native(pose, weapon='blade'):
    """Native-size body layer, before flip and display scale."""
    image,poly,line=canvas()
    _knight_body(poly,line,pose,weapon)
    return image


def weapon_native(pose, weapon, direction=None):
    """Native-size weapon layer for one pose and eighth-turn aim."""
    image,poly,line=canvas()
    _knight_weapon(poly,line,pose,weapon,direction)
    return image


@lru_cache(maxsize=160)
def knight(pose, weapon, facing, direction=None):
    image=body_native(pose,weapon)
    image.blit(weapon_native(pose,weapon,direction),(0,0))
    return finish(image,facing)


def enemy_native(kind, mood, beat):
    image,poly,line=canvas()
    if kind in ('wick','bulwark') and mood not in ('hurt','collapse'):
        base=sprite(kind,2 if mood=='tell' else 0)
        # Integer shifts on the shared anchor; only the cape edge and stance move.
        image.blit(base,(24+(1 if mood=='tell' else 0),34-(beat if mood=='walk' else 0)))
        if kind=='wick' and beat:
            poly([(-9,-6),(-17,-1),(-10,-2),(-7,-5)],(74,66,56))
        if kind=='bulwark' and mood=='tell':
            poly([(8,-23),(19,-22),(23,-17),(19,-8),(12,-5),(8,-9)],(119,94,65))
            line([(10,-22),(18,-21),(22,-17),(19,-9)],EDGE)
        return image
    if kind=='skitter':
        rise=-3 if mood=='attack' else 1 if mood=='tell' else -beat
        poly([(-12,-7+rise),(-8,-14+rise),(4,-13+rise),(13,-9+rise),(11,-5),(2,-3),(-8,-4)],(111,77,54))
        line([(-9,-10+rise),(-5,-13+rise),(2,-12+rise)],(186,132,83))
        for x in (-9,-3,5):
            line([(x,-7),(x+beat*2-2,-4),(x+4-beat*2,0)],(149,101,62),2)
        line([(8,-9+rise),(10,-8+rise)],FIRE)
    else:
        terminal=mood=='collapse'
        cx=-7 if mood=='hurt' else 5 if mood=='attack' else -4 if mood=='tell' else 0
        h=-9 if terminal else -30 if kind in ('herald','bulwark') else -24
        cloak=(103,62,85) if kind=='herald' else (104,83,65) if kind=='bulwark' else (113,69,51)
        poly([(cx-6,h+3),(cx+6,h+3),(cx+8,h+12),(9,-2),(4,-3),(0,0),(-7,-1),(-10-beat,-5)],cloak)
        poly([(cx-5,h),(cx-2,h-4),(cx+4,h-3),(cx+7,h+1),(cx+3,h+6),(cx-4,h+3)],shade_cloak(cloak))
        line([(cx+2,h+1),(cx+5,h+1)],(245,184,112))
        if kind=='herald':
            poly([(cx-5,h+2),(cx-9,h-8),(cx-3,h-2),(cx+3,h-3),(cx+7,h-8),(cx+6,h+3)],(174,133,143))
        if not terminal:
            line([(cx+3,h+9),(cx+10,h+12-(5 if mood=='tell' else 0)),(cx+14,h+11)],shade_cloak(cloak),2)
    return image


@lru_cache(maxsize=96)
def enemy(kind, mood, beat, facing):
    return finish(enemy_native(kind,mood,beat),facing)


def shade_cloak(c):
    return tuple(min(255,k+42) for k in c)


def warden_native(mood, core, beat=0, release=False):
    """Armored industrial biped, with a recessed head and articulated tool arm."""
    image, poly, line = canvas()
    soot, iron, armor, bevel = (30,32,39), (69,66,65), (111,103,88), (178,153,112)
    lean = {'charge': 5, 'dying': -6, 'sweep': -2}.get(mood, 0)
    sink = {'charge': 4, 'recover': 8, 'dying': 24}.get(mood, 0)
    if mood == 'approach':
        sink = (0, 1, 3, 1)[beat]
    if release and mood == 'slam':
        sink, lean = 9, 3
    hip, waist = lean, -28+sink
    stride = (0, 5, 0, -5)[beat] if mood in ('approach','charge') else 0
    for side, tone in ((-1,iron),(1,armor)):
        x = 14*side + stride*side
        knee = (x + (2 if side < 0 else 5), -14+sink//4)
        top = (hip+side*9, waist-3)
        line([top,knee,(x,-4)],soot,12)
        line([top,knee,(x,-4)],tone,8)
        line([(knee[0]-2,knee[1]-1),(x-2,-4)],bevel,2)
        poly([(x-7,-1),(x-7,-5),(x+4,-6),(x+10,-3),(x+10,0),(x-7,0)],tone)
        line([(x-4,-4),(x+3,-4),(x+7,-2)],bevel)
    def body(points, color, border=INK):
        poly([(x+lean,y+sink) for x,y in points],color,border)
    def edge(points, color=bevel, width=1):
        line([(x+lean,y+sink) for x,y in points],color,width)

    # Layered rear pressure pack, squat cockpit and separate shoulder armor.
    body([(-27,-48),(-27,-57),(-24,-59),(-24,-65),(-19,-65),(-19,-57),
          (-12,-57),(-11,-38),(-21,-31),(-26,-36)],iron)
    edge([(-24,-64),(-21,-64),(-21,-55),(-26,-52)],armor,2)
    body([(-23,-45),(-19,-53),(-10,-57),(17,-56),(24,-48),(18,-34),
          (11,-29),(-12,-29),(-20,-36)],iron)
    body([(-21,-45),(-16,-51),(-6,-54),(12,-54),(19,-48),(15,-39),
          (7,-34),(-11,-36)],armor)
    edge([(-20,-45),(-16,-50),(-6,-53),(9,-53)])
    body([(-11,-38),(0,-34),(13,-37),(13,-30),(6,-26),(-9,-27)],soot)
    edge([(-11,-33),(0,-31),(10,-33)],armor,2)
    body([(-8,-56),(-7,-61),(-2,-65),(8,-64),(14,-59),(11,-54),(1,-54)],iron)
    edge([(-6,-61),(-2,-64),(8,-63)])
    edge([(3,-59),(11,-58)],core,2)
    spread = 5 if mood == 'recover' else 0
    body([(-9,-47),(-3,-51),(6,-50),(11,-45),(6,-39),(-4,-39)],soot)
    for side in (-1,1):
        body([(side*(2+spread),-50),(side*(10+spread),-47),
              (side*(8+spread),-41),(side*(2+spread),-40)],iron)
    edge([(0,-48),(0,-42)],core,3 if spread else 2)
    if spread:
        edge([(-3,-45),(3,-45)],(255,248,213),2)

    # The reference's long forward tool becomes a braced furnace lance.
    tool = {'slam': (20,-59,-72), 'sweep': (26,-38,0), 'charge': (25,-34,15),
            'volley': (24,-32,14), 'ring': (22,-62,-26), 'recover': (22,-22,33),
            'dying': (20,-23,52)}.get(mood,(24,-36,19))
    if release:
        tool = {'slam': (23,-22,64), 'sweep': (27,-35,14),
                'volley': (20,-32,14), 'ring': (26,-56,-46)}.get(mood, tool)
    elif mood == 'slam':
        tool = (tool[0],tool[1]+(3-beat)*3,tool[2]+(3-beat)*10)
    ex,ey,angle = tool
    ex += lean
    if mood != 'volley':
        ey += sink
    sx, sy = 17+lean, -50+sink
    line([(sx,sy),(ex-4,ey+5),(ex,ey)],soot,13)
    line([(sx,sy),(ex-4,ey+5),(ex,ey)],iron,9)
    line([(sx-2,sy-1),(ex-5,ey+2)],bevel,2)
    body([(10,-52),(16,-57),(24,-55),(28,-50),(25,-43),(15,-42),(11,-46)],armor)
    edge([(12,-51),(16,-56),(23,-54),(27,-50)])
    edge([(18,-47),(23,-47)],soot,2)
    rad=math.radians(angle)
    dx,dy=math.cos(rad),math.sin(rad)
    def tip(a,b):
        return round(ex+dx*a-dy*b),round(ey+dy*a+dx*b)
    length = 20 if mood in ('sweep','volley') else 15
    poly([tip(-6,-5),tip(6,-6),tip(length,-4),tip(length,3),tip(4,5),tip(-6,4)],iron)
    line([tip(-3,-4),tip(6,-5),tip(length-1,-3)],bevel,2)
    line([tip(6,1),tip(length-1,1)],soot,2)
    line([tip(length,-3),tip(length,2)],core,2)
    return image


@lru_cache(maxsize=192)
def warden(mood, facing, core, beat=0, release=False):
    return finish(warden_native(mood,core,beat,release),facing)


def place(surface, image, x, y):
    surface.blit(image,(x-ANCHOR[0]*2,y-ANCHOR[1]*2))


def strike_trail(surface, x, y, facing, attack):
    """Silhouette-led trails rendered only during the existing active window."""
    if attack['phase'] != 'active':
        return
    d=attack['data']
    progress=min(1,attack['t']/d['active'])
    w=attack['weapon']
    slot = scene_art.data(extra_art.TRAIL, w) or extra_art.TRAIL
    image = scene_art.frame(slot, progress=progress)
    if image is not None:
        if facing < 0:
            image = pg.transform.flip(image, True, False)
        surface.blit(image, image.get_rect(midbottom=(x + facing * 12, y - 6)))
        return
    if w=='lance':
        r=round(d['box'][0]*(.53+.36*progress))
        for k in (-7,4):
            pg.draw.polygon(surface,(99,167,163),((x+facing*14,y-30+k),(x+facing*r,y-32+k),(x+facing*23,y-25+k)))
            pg.draw.line(surface,(180,224,204),(x+facing*28,y-30+k),(x+facing*r,y-32+k),2)
        return
    turn=(-.95,1.05) if w=='hammer' else ((.52,-.76) if attack['stage']==1 else (-1.13,.64))
    a,b=turn
    tip=a+(b-a)*progress
    reach=min(80,24+d['box'][0]//2)
    pts=[]
    for i in range(6):
        angle=tip-(b-a)*.36*i/5
        pts.append((x+facing*round(math.cos(angle)*reach),y-31+round(math.sin(angle)*reach*.72)))
    for i in range(5):
        c=(201,167,112) if w=='hammer' else (228,135,70)
        pg.draw.line(surface,c,pts[i],pts[i+1],5-i//2)
    pg.draw.line(surface,(251,214,155),pts[0],pts[1],2)
