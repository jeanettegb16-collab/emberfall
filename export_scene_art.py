"""Deterministic exporter for the EMBERFALL world and atmosphere art library.

Bakes every native surface the pixel renderer composites: the per-area
backgrounds, the foreground terrain and hazard strip, the gatehouse strips, the
tungsten fixture and silhouette atlases, the fire and smoke frame sequences and
the fog and cloud tiles. It also records the light-source and machinery
placement the fallback build discovers, so a complete asset set never pays for
that build. Same inputs give the same bytes.

Run:  python export_scene_art.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

import atmosphere
import environment_art
import pixel_world
import presentation
import scene_art
from data import AREAS, WORLD_W
from level import Level

FRAME_RATE = 15.0
DURATION = 1.0 / FRAME_RATE


def _prepare():
    pg.display.init()
    pg.font.init()
    if not pg.display.get_surface():
        pg.display.set_mode((1, 1))


class _Rig:
    """Stands in for PixelWorld while the area builders register their lights."""

    def __init__(self, starts):
        self.sources = []
        self.mechanisms = []
        self.region_starts = starts


class _Terrain:
    """Owns the foreground strip while geometry and hazards are baked into it."""

    def __init__(self, starts):
        self.foreground = pg.Surface((WORLD_W // 2, pixel_world.SIZE[1] + 24), pg.SRCALPHA).convert_alpha()
        self.sources = []
        self.region_starts = starts


def _save(surface, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    pg.image.save(surface, str(path))


def _clip(frames, durations, loop=True, progress=False, anchor=(0, 0), display=None):
    return {"frames": list(frames), "durations": list(durations), "loop": loop,
            "progress": progress, "anchor": list(anchor),
            "display": list(display) if display else None}


def _still(name, surface, root):
    rel = f"{name}.png"
    _save(surface, root / rel)
    return {"canvas": list(surface.get_size()), "clip": _clip([rel], [DURATION])}


def _sequence(name, surfaces, root, loop=True, progress=False):
    frames = []
    for i, surface in enumerate(surfaces):
        rel = f"{name}/{i:02d}.png"
        _save(surface, root / rel)
        frames.append(rel)
    return {"canvas": list(surfaces[0].get_size()),
            "clip": _clip(frames, [DURATION] * len(frames), loop=loop, progress=progress)}


def spec(root=scene_art.ART_DIR):
    _prepare()
    root = Path(root)
    starts = [x // 2 for x, _ in AREAS] + [WORLD_W // 2]
    level = Level()
    slots = {}

    rig = _Rig(starts)
    for i, region in enumerate(pixel_world.REGIONS):
        left, right = starts[i:i + 2]
        scene = pg.Surface((right - left, pixel_world.SIZE[1] + 24)).convert()
        environment_art.BUILDERS[i](scene, rig, left, region)
        slots[f"zone/{i}"] = _still(f"zone/{i}", scene, root)

    terrain = _Terrain(starts)
    pixel_world.PixelWorld.build_geometry(terrain, level)
    pixel_world.PixelWorld.build_hazards(terrain, level)
    slots["foreground/terrain"] = _still("foreground/terrain", terrain.foreground, root)

    for i, (x, half, lintel) in enumerate(environment_art.PASSAGES):
        slots[f"gatehouse/{i}"] = _still(
            f"gatehouse/{i}",
            environment_art.passage(i, half, lintel, pixel_world.SIZE[1] + 24), root)

    for x, y, size, wall, kind in rig.mechanisms:
        rig_one = _Rig(starts)
        rig_one.mechanisms = [(x,y,size,wall,kind)]
        period = {'wheel': 6.283/(.56 if size>24 else .78),
                  'piston': 6.283/2.2, 'lift': 6.283/.54}.get(kind, max(1,(size*2-7)/18))
        frames = []
        for i in range(24):
            frame = pg.Surface((2*max(64,size+4),128),pg.SRCALPHA)
            pixel_world.PixelWorld.animate_machinery(rig_one,frame,x-frame.get_width()//2,y-64,period*i/24,baked=False)
            frames.append(frame)
        name = f'props/machinery/{kind}-{x}'
        slots[name] = _sequence(name,frames,root)
        slots[name]['clip'].update(anchor=[frames[0].get_width()//2,64], durations=[period/24]*24)

    lamps = presentation.Tungsten(level, pixel_world.SIZE)
    slots["tungsten/fixtures"] = _still("tungsten/fixtures", lamps.fixtures, root)
    slots["tungsten/silhouettes"] = _still("tungsten/silhouettes", lamps.silhouettes, root)

    plumes = atmosphere.plumes()
    slots["fire"] = _sequence("fire", [flame for flame, _ in plumes], root)
    slots["smoke"] = _sequence("smoke", [smoke for _, smoke in plumes], root)
    for name in ('fire','smoke'):
        slots[name]['clip'].update(anchor=[28,87],durations=[1/15]*len(plumes))
    for index in (0, 1):
        slots[f"fog/{index}"] = _still(f"fog/{index}", atmosphere.mist_tile(index), root)
    slots["cloud"] = _still("cloud", environment_art.cloud_tile(), root)

    meta = {"size": list(pixel_world.SIZE), "atlas": [WORLD_W // 2, pixel_world.SIZE[1] + 24],
            "frame_rate": FRAME_RATE,
            "placement": {"sources": [list(row) for row in (*terrain.sources, *rig.sources)],
                          "mechanisms": [list(row) for row in rig.mechanisms]}}
    return {"version": scene_art.VERSION, "slots": slots, "meta": meta}


def export(root=scene_art.ART_DIR):
    """Write every scene frame and the manifest; returns the manifest path."""
    root = Path(root)
    path = root / "manifest.json"
    from unittest.mock import patch
    with patch.object(scene_art, 'frame', return_value=None):
        data = spec(root)
    path.write_text(json.dumps(data, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    return path


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists() and any(args.output.iterdir()):
        parser.error('output directory must be empty; artist sources are never overwritten')
    path = export(args.output)
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
