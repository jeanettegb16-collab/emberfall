"""Bakes the extra presentation slots and merges them into the scene manifest.

Adds the pickup, checkpoint and bulkhead prop layers, the HUD plates/glyphs/
sockets/ranks/slider/reticle, and the particle, impact and swing-trail frames.
Existing files and slots are never overwritten, so an artist's replacement
survives a re-export.

Run:  python export_extra_art.py
"""
from __future__ import annotations

import json
import os
import math
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

import export_scene_art
import extra_art
import hud
import scene_art
from data import WEAPONS

FRAME_RATE = 15.0
DURATION = 1.0 / FRAME_RATE
PLATE_SIZES = ((312, 78), (312, 43), (242, 28))


def _save(surface, path):
    """Write a frame only when the artist has not replaced it already."""
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    pg.image.save(surface, str(path))
    return True


def _still(name, surface, root, anchor=(0, 0)):
    rel = f"{name}.png"
    _save(surface, root / rel)
    return {"canvas": list(surface.get_size()),
            "clip": export_scene_art._clip([rel], [DURATION], anchor=list(anchor))}


def _sequence(name, surfaces, root, anchor=(0, 0), progress=False):
    frames = []
    for i, surface in enumerate(surfaces):
        rel = f"{name}/{i:02d}.png"
        _save(surface, root / rel)
        frames.append(rel)
    return {"canvas": list(surfaces[0].get_size()),
            "clip": export_scene_art._clip(frames, [DURATION] * len(frames),
                                           loop=not progress, progress=progress,
                                           anchor=list(anchor))}


def _surface(size):
    return pg.Surface(size, pg.SRCALPHA)


def _props(root):
    slots = {}
    for kind, name in extra_art.PICKUPS.items():
        s = _surface((16, 16))
        if kind == 'coin':
            pg.draw.ellipse(s, (255, 190, 60), (2, 2, 12, 12))
            pg.draw.ellipse(s, (255, 240, 180), (5, 4, 5, 8))
        elif kind == 'heal':
            pg.draw.circle(s, (255, 80, 90), (8, 9), 6)
            pg.draw.ellipse(s, (120, 200, 90), (7, 1, 6, 4))
        else:
            pg.draw.polygon(s, (200, 170, 255), [(8, 1), (14, 8), (8, 15), (2, 8)])
            pg.draw.polygon(s, (255, 255, 255), [(8, 5), (11, 8), (8, 11), (5, 8)], 1)
        slots[name] = _still(name, s, root, (8, 8))

    for name, lit in ((extra_art.BRAZIER, False), (extra_art.BRAZIER_LIT, True)):
        frames = []
        for beat in range(4):
            s = _surface((34, 82))
            pg.draw.rect(s, (70, 60, 74), (13, 30, 8, 52))
            pg.draw.polygon(s, (90, 78, 94), [(2, 30), (32, 30), (17, 48)])
            if lit:
                fl = 6 * math.sin(beat * 1.7)
                pg.draw.polygon(s, (255, 170, 60), [(9, 30), (25, 30), (17 + fl, 4)])
                pg.draw.polygon(s, (255, 230, 140), [(13, 30), (21, 30), (17 + fl // 2, 16)])
            else:
                pg.draw.rect(s, (60, 50, 60), (11, 24, 12, 6))
            frames.append(s)
        slots[name] = _sequence(name, frames, root, (17, 82))

    jamb = _surface((30, 645))
    pg.draw.rect(jamb, (27, 26, 30), (0, 0, 30, 641))
    pg.draw.rect(jamb, (66, 57, 54), (5, 20, 20, 625))
    pg.draw.line(jamb, (146, 111, 73), (6, 30), (6, 643), 2)
    for y in range(369, 630, 38):
        pg.draw.circle(jamb, (146, 111, 73), (15, y), 3)
    slots[extra_art.BULKHEAD_JAMB] = _still(extra_art.BULKHEAD_JAMB, jamb, root, (15, 645))

    panel = _surface((72, 640))
    for y in range(0, 640, 20):
        pg.draw.rect(panel, (38, 33, 35), (0, y, 72, 20))
        pg.draw.rect(panel, (66, 57, 54), (2, y, 68, 12))
        pg.draw.line(panel, (146, 111, 73), (4, y), (67, y), 2)
    slots[extra_art.BULKHEAD_PANEL] = _still(extra_art.BULKHEAD_PANEL, panel, root, (36, 0))

    for state, colour in (('open', (139, 248, 188)), ('cleared', (255, 198, 112)),
                          ('locked', (245, 95, 60))):
        lamp = _surface((52, 19))
        pg.draw.rect(lamp, (32, 28, 28), (0, 0, 52, 19))
        for dx in (12, 26, 40):
            pg.draw.circle(lamp, colour, (dx, 9), 4)
        slots[extra_art.BULKHEAD_LAMPS[state]] = _still(
            extra_art.BULKHEAD_LAMPS[state], lamp, root, (26, 9))
    torch = _surface((7,5))
    pg.draw.line(torch,(224,128,62),(1,2),(5,2),3)
    pg.draw.line(torch,(255,200,106),(2,1),(4,1))
    slots['props/torch_glow'] = _still('props/torch_glow',torch,root,(3,1))
    for name,w,tone in (('fx/contact_shadow',15,(22,24,30)),('fx/contact_shadow_lit',20,(42,33,29))):
        image = _surface((w,3))
        pg.draw.ellipse(image,tone,image.get_rect())
        pg.draw.ellipse(image,(17,17,22),(w//2-4,0,9,2))
        slots[name] = _still(name,image,root,(w//2,1))
    return slots


def _hud(root):
    slots = {}
    for w, h in PLATE_SIZES:
        slots[extra_art.plate(w, h)] = _still(extra_art.plate(w, h),
                                              hud.instrument_plate(w, h), root)
    for key in WEAPONS:
        name = extra_art.glyph(key)
        s = _surface((28, 28))
        hud.weapon_glyph(s, key, 14, 14, WEAPONS[key]['color'])
        slots[name] = _still(name, s, root, (14, 14))

    socket = _surface((11, 9))
    pg.draw.rect(socket, (17, 18, 21), socket.get_rect())
    pg.draw.rect(socket, (58, 56, 62), socket.get_rect(), 1)
    slots[extra_art.SLOT] = _still(extra_art.SLOT, socket, root)

    for name, colour in ((extra_art.RANK_FILLED, (255, 190, 60)),
                         (extra_art.RANK_EMPTY, (70, 66, 80))):
        pip = _surface((14, 14))
        pg.draw.rect(pip, colour, pip.get_rect(), border_radius=2)
        slots[name] = _still(name, pip, root, (7, 7))

    slider = _surface((hud.SettingsScreen.SLIDER_W, 12))
    pg.draw.rect(slider, (30, 26, 34), slider.get_rect(), border_radius=4)
    pg.draw.rect(slider, (90, 84, 100), slider.get_rect(), 1, border_radius=4)
    slots[extra_art.SLIDER] = _still(extra_art.SLIDER, slider, root)

    reticle = _surface((20, 20))
    for start, end in (((1, 10), (6, 10)), ((14, 10), (19, 10)),
                       ((10, 1), (10, 6)), ((10, 14), (10, 19))):
        pg.draw.line(reticle, (137, 229, 196), start, end)
    slots[extra_art.RETICLE] = _still(extra_art.RETICLE, reticle, root, (10, 10))
    from main import _title_sky, _title_logo
    slots['hud/title_background'] = _still('hud/title_background', _title_sky(), root)
    slots['hud/title_logo'] = _still('hud/title_logo', _title_logo(hud.Fonts()), root)
    ember = _surface((2,2)); ember.fill((255,130,40))
    slots['hud/title_ember'] = _still('hud/title_ember', ember, root)
    menu = _surface((480,300))
    hud.panel(menu, 0, 0, *menu.get_size())
    slots['hud/menu_panel'] = _still('hud/menu_panel', menu, root)
    plate = hud.instrument_plate(312,43)
    slots['hud/plate/default'] = _still('hud/plate/default', plate, root)
    return slots


def _fx(root):
    slots = {}
    spark = _surface((4, 4))
    spark.fill((255, 214, 160))
    slots[extra_art.SPARK] = _still(extra_art.SPARK, spark, root, (2, 2))

    for name,r,color in (('arc',5,(109,246,196)),('arc_heavy',10,(127,212,255)),
                         ('bolt',7,(188,226,173)),('wave',14,(252,151,89))):
        width = 84 if name.startswith('arc') else 2*r+2
        s = _surface((width,2*r+2)); x,y = s.get_rect().center
        if name.startswith('arc'):
            pg.draw.line(s,color,(x-(25 if r==10 else 23),y),(x,y),r)
            pg.draw.line(s,(215,255,244),(x-23,y),(x,y),2)
        if name == 'wave':
            pg.draw.polygon(s,color,((x-r,y+r),(x+r,y+r),(x+5,y-r)))
            pg.draw.line(s,(255,240,198),(x-r,y+r-2),(x+r,y+r-2),2)
        else:
            pg.draw.circle(s,color,(x,y),r)
            pg.draw.circle(s,(236,255,249),(x,y),r//2)
        slot = f'fx/projectile/{name}'
        slots[slot] = _still(slot,s,root,(x,y))

    impacts = []
    for i in range(8):
        f = i / 7
        s = _surface((48, 48))
        r = 4 + 18 * f
        for dx, dy in ((1, 0), (0, 1), (.7, .7), (-.7, .7)):
            pg.draw.line(s, (255, 213, 143), (24 - dx * r, 24 - dy * r),
                         (24 + dx * r, 24 + dy * r), 2)
        if f < .52:
            pg.draw.circle(s, (255, 236, 177), (24, 24), 4)
        impacts.append(s)
    slots[extra_art.IMPACT] = _sequence(extra_art.IMPACT, impacts, root,
                                        (24, 24), progress=True)

    for weapon in ('blade', 'hammer', 'lance'):
        name = f"{extra_art.TRAIL}/{weapon}"
        frames = []
        for i in range(6):
            progress = i / 5
            s = _surface((96, 64))
            turn = (-.95, 1.05) if weapon == 'hammer' else (.52, -.76)
            a, b = turn
            tip = a + (b - a) * progress
            pts = [(48 + round(math.cos(tip - (b - a) * .36 * k / 5) * 46),
                    40 + round(math.sin(tip - (b - a) * .36 * k / 5) * 33))
                   for k in range(6)]
            colour = (201, 167, 112) if weapon == 'hammer' else (228, 135, 70)
            for k in range(5):
                pg.draw.line(s, colour, pts[k], pts[k + 1], 5 - k // 2)
            pg.draw.line(s, (251, 214, 155), pts[0], pts[1], 2)
            frames.append(s)
        slots[name] = _sequence(name, frames, root, (48, 56), progress=True)
    # El slot índice declara el mapa por arma y su propio clip es la secuencia
    # de blade: un slot sin frames hace que scene_art rechace todo el manifest.
    slots[extra_art.TRAIL] = {"canvas": [96, 64],
                              "clip": export_scene_art._clip(
                                  [f"{extra_art.TRAIL}/blade/{i:02d}.png" for i in range(6)],
                                  [DURATION] * 6, progress=True),
                              "data": {w: f"{extra_art.TRAIL}/{w}"
                                       for w in ('blade', 'hammer', 'lance')}}
    return slots


def merge(base, extra):
    """Add only the slots the base manifest does not already declare."""
    slots = dict(base["slots"])
    for name, slot in extra.items():
        slots.setdefault(name, slot)
    return {"version": base["version"], "slots": slots, "meta": base["meta"]}


def spec(root=scene_art.ART_DIR):
    root = Path(root)
    from unittest.mock import patch
    with patch.object(scene_art, 'frame', return_value=None):
        hud.instrument_plate.cache_clear()
        base = export_scene_art.spec(root)
        extra = {}
        extra.update(_props(root))
        extra.update(_hud(root))
        extra.update(_fx(root))
    hud.instrument_plate.cache_clear()
    return merge(base, extra)


def export(root=scene_art.ART_DIR):
    """Write the merged manifest; returns the manifest path."""
    root = Path(root)
    path = root / "manifest.json"
    path.write_text(json.dumps(spec(root), sort_keys=True, indent=1) + "\n",
                    encoding="utf-8")
    return path


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path, help='new or empty scene-export folder')
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        parser.error('output directory must be empty; artist sources are never overwritten')
    path = export(args.output)
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
