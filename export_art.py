"""Deterministic Pygame exporter for the EMBERFALL runtime art library.

Renders every shipped frame with the procedural sprites, writes native-pixel
transparent PNGs plus manifest.json. Same inputs give the same bytes, so the
art and its manifest can be checked in beside the code.

Run:  python export_art.py
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

import pygame as pg

import art_assets
import game_sprites

VERSION = art_assets.VERSION
KNIGHT_POSES = tuple(game_sprites.KNIGHT)
WEAPONS = ("blade", "hammer", "lance", "arc")
ENEMY_KINDS = ("ashling", "skitter", "bulwark", "wick", "herald")
ENEMY_MOODS = ("idle", "walk", "tell", "attack", "hurt", "collapse")
# enemies.py names a clip from the state plus the exact core colour it draws.
ATTACKS = ("slam", "sweep", "charge", "volley", "ring")
WINDUP_BEATS = 4
WARDEN_CORES = art_assets.WARDEN_CORES
# Core indices into WARDEN_CORES: 0-2 phases, 3 exposed, 4 shell, 5-9 tells.
PHASE_CORES = (0, 1, 2)
TELL_CORES = (5, 6, 7, 8, 9)
EXPOSED_CORE = 3
SHELL_CORE = 4
# Distance-driven stride cycle; player.py advances it with footsteps travelled.
LOCOMOTION = ("stride", "plant", "pass", "lift")


def _clip(frames, durations, loop=True, progress=False):
    return {"frames": list(frames), "durations": list(durations),
            "loop": loop, "progress": progress}


def _save(surface, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    pg.image.save(surface, str(path))


def _knight(root):
    clips = {pose: _clip([f"knight/body/{pose}_00.png"], [.1]) for pose in KNIGHT_POSES}
    for weapon in WEAPONS:
        clips[weapon] = _clip([f"knight/body/{pose}_00.png" for pose in
                               game_sprites.WEAPON_CLIPS[weapon]],
                              [.06] * len(game_sprites.WEAPON_CLIPS[weapon]),
                              loop=False, progress=True)
    clips["locomotion"] = _clip([f"knight/body/{pose}_00.png" for pose in LOCOMOTION],
                                [.09] * len(LOCOMOTION), loop=True, progress=True)
    for pose in KNIGHT_POSES:
        _save(game_sprites.body_native(pose, "blade"), root / "knight" / "body" / f"{pose}_00.png")
        for weapon in WEAPONS:
            for direction in range(8 if weapon == "arc" else 1):
                _save(game_sprites.weapon_native(pose, weapon, direction),
                      root / "knight" / "weapon" / weapon / str(direction) / f"{pose}_00.png")
    return {"anchor": list(art_assets.NATIVE_ANCHOR),
            "display": list(art_assets.DISPLAY_FRAME),
            "canvas": list(art_assets.NATIVE_FRAME),
            "layers": ["body", "weapon"],
            "weapon_sets": list(WEAPONS),
            "weapon_path": art_assets.WEAPON_PATH,
            "clips": clips}


def _enemies(root):
    actors = {}
    for kind in ENEMY_KINDS:
        clips = {}
        for mood in ENEMY_MOODS:
            beats = range(2) if mood in ("walk", "attack") else (0,)
            names = [f"enemies/{kind}/{mood}_{beat:02d}.png" for beat in beats]
            for beat in beats:
                _save(game_sprites.enemy_native(kind, mood, beat),
                      root / "enemies" / kind / f"{mood}_{beat:02d}.png")
            clips[mood] = _clip(names, [.12] * len(names))
        actors[kind] = {"anchor": list(art_assets.NATIVE_ANCHOR),
                        "display": list(art_assets.DISPLAY_FRAME),
                        "canvas": list(art_assets.NATIVE_FRAME),
                        "layers": ["body"], "clips": clips}
    return actors


def _warden(root):
    """Every state/core/beat/release combination enemies.py can request."""
    clips = {}

    def add(mood, core, release, beats, progress):
        names, suffix = [], "_release" if release else ""
        for beat in range(beats):
            name = f"{mood}_core{core}_{beat:02d}{suffix}.png"
            _save(game_sprites.warden_native(mood, WARDEN_CORES[core], beat, release),
                  root / "warden" / name)
            names.append(f"warden/{name}")
        clips[f"{mood}_core{core}{suffix}"] = _clip(names, [.12] * beats,
                                                    loop=not progress,
                                                    progress=progress)

    for mood in ATTACKS:
        for core in TELL_CORES:
            add(mood, core, False, WINDUP_BEATS, True)      # telegraph windup
        for core in PHASE_CORES:
            add(mood, core, True, WINDUP_BEATS, True)       # active, released
    for core in PHASE_CORES:
        add("approach", core, False, WINDUP_BEATS, False)   # distance strided
    add("recover", EXPOSED_CORE, False, 1, True)
    add("intro", SHELL_CORE, False, 1, False)
    add("phase", SHELL_CORE, False, 1, False)
    for core in PHASE_CORES:
        add("dying", core, False, 1, False)
    return {"anchor": list(art_assets.NATIVE_ANCHOR),
            "display": list(art_assets.DISPLAY_FRAME),
            "canvas": list(art_assets.NATIVE_FRAME),
            "layers": ["body"], "clips": clips}


def spec(root=art_assets.ART_DIR):
    root = Path(root)
    actors = {"knight": _knight(root)}
    actors.update(_enemies(root))
    actors["warden"] = _warden(root)
    return {"version": VERSION, "actors": actors}


def export(root=art_assets.ART_DIR, force=False):
    """Write frames and the manifest; returns the manifest path.

    An existing manifest is never clobbered, so an artist's replacement (or a
    shipped library) survives a re-export unless ``--force`` is given.
    """
    root = Path(root)
    path = root / "manifest.json"
    if path.exists() and not force:
        raise FileExistsError(f"{path} already exists; pass --force to replace it")
    manifest = spec(root)
    path.write_text(json.dumps(manifest, sort_keys=True, indent=1) + "\n", encoding="utf-8")
    return path


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description="Export the EMBERFALL art library.")
    parser.add_argument("--output", default=str(art_assets.ART_DIR),
                        help="art root to write into (default: the shipped library)")
    parser.add_argument("--force", action="store_true",
                        help="replace an existing manifest.json")
    args = parser.parse_args(argv)
    path = export(Path(args.output), force=args.force)
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
