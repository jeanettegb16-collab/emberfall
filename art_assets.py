"""EMBERFALL runtime art library: manifest, decoded frame store and F5 reload.

Frames ship as native-pixel transparent PNGs under ``art/characters``. The
manifest lists each actor's frame files, per-frame durations, the native anchor
and the display size, and describes two clip kinds: looping clips advanced by
seconds, and progress clips whose frame index comes from a normalized 0..1
value weighted by those same durations. Knight frames are composites of a body
layer plus a weapon layer.

``prepare_reload`` decodes and validates a candidate snapshot without touching
the running one; ``activate`` swaps it in, so an F5 is all-or-nothing. The
snapshot owns every decoded image, which keeps the last good library serving
frames it has never been asked to draw and keeps drawing off the disk.

Every lookup is optional. A missing manifest, actor, clip or image makes
``frame`` return ``None`` so callers keep their procedural fallback.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import pygame as pg

ROOT = Path(__file__).resolve().parent
ART_DIR = ROOT / "art" / "characters"
MANIFEST_PATH = ART_DIR / "manifest.json"

VERSION = 2
NATIVE_FRAME = (96, 78)
NATIVE_ANCHOR = (48, 76)
SCALE = 2
DISPLAY_FRAME = (NATIVE_FRAME[0] * SCALE, NATIVE_FRAME[1] * SCALE)
DISPLAY_ANCHOR = (NATIVE_ANCHOR[0] * SCALE, NATIVE_ANCHOR[1] * SCALE)
WEAPON_PATH = "knight/weapon/{set}/{dir}/{name}"
# Every eighth-turn key an overlay may declare. A missing key is a legal
# body-only frame, so the loader never has to guess how many aims exist.
DIRECTIONS = tuple(range(8))
# Native pixels the flip nudges the drawn content when facing left.
FLIP_SHIFT = 1
# Phase cores, the exposed core, the intro/phase shell and the five attack
# tells. enemies.py picks a clip by the exact core colour it draws, so every
# colour it can produce has to appear here.
WARDEN_CORES = ((255, 140, 40), (255, 90, 60), (255, 60, 120),
                (255, 245, 174), (176, 168, 204),
                (255, 178, 99), (255, 231, 153), (255, 116, 90),
                (242, 161, 229), (199, 151, 255))


@dataclass(frozen=True)
class Clip:
    """One authored clip: frame files, their durations and how it advances."""
    name: str
    frames: tuple
    durations: tuple
    loop: bool = True
    progress: bool = False
    anchor: tuple = NATIVE_ANCHOR
    display: tuple = DISPLAY_FRAME
    canvas: tuple = NATIVE_FRAME

    @property
    def count(self):
        return len(self.frames)

    @property
    def duration(self):
        return sum(self.durations)

    def start(self, index):
        """Seconds at which frame ``index`` begins."""
        return sum(self.durations[:max(0, min(self.count, index))])

    def index(self, time=0.0, progress=None):
        """Frame for a looping time or a normalized progress, weighted by durations."""
        span = self.duration
        if span <= 0:
            return 0
        if progress is not None:
            target = max(0.0, min(1.0, float(progress))) * span
        else:
            target = float(time)
            target = target % span if self.loop else min(max(0.0, target), span - 1e-6)
        acc = 0.0
        for i, dur in enumerate(self.durations):
            acc += dur
            if target < acc:
                return i
        return self.count - 1


@dataclass(frozen=True)
class Actor:
    name: str
    anchor: tuple
    display: tuple
    canvas: tuple
    layers: tuple
    weapon_sets: tuple
    weapon_path: str
    clips: dict


def _size(value, label):
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label}: expected [w, h]")
    out = []
    for n in value:
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            raise ValueError(f"{label}: dimensions must be positive integers")
        out.append(n)
    return tuple(out)


def _point(value, label, default=(0, 0)):
    """A coordinate pair; zero is a legal anchor, negatives are not."""
    if value is None:
        return tuple(default)
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{label}: expected [x, y]")
    out = []
    for n in value:
        if isinstance(n, bool) or not isinstance(n, int) or n < 0:
            raise ValueError(f"{label}: must be non-negative integers")
        out.append(n)
    return tuple(out)


def _anchor(value, canvas, label):
    size = _point(value, label)
    if size[0] > canvas[0] or size[1] > canvas[1]:
        raise ValueError(f"{label}: anchor lies outside the canvas")
    return size


def _durations(values, label):
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError(f"{label}: expected a list of durations")
    out = []
    for d in values:
        if isinstance(d, bool):
            raise ValueError(f"{label}: durations must be numbers")
        try:
            d = float(d)
        except (TypeError, ValueError):
            raise ValueError(f"{label}: durations must be numbers") from None
        if not math.isfinite(d) or d <= 0:
            raise ValueError(f"{label}: durations must be positive and finite")
        out.append(d)
    return tuple(out)


def _clip(actor, name, raw, anchor, canvas, display):
    if not isinstance(raw, dict):
        raise ValueError(f"{actor}/{name}: clip must be a JSON object")
    frames = raw.get("frames")
    if not isinstance(frames, (list, tuple)) or not frames:
        raise ValueError(f"{actor}/{name}: clip has no frames")
    for frame in frames:
        if not isinstance(frame, str) or not frame:
            raise ValueError(f"{actor}/{name}: frames must be non-empty paths")
    frames = tuple(frames)
    durations = _durations(raw.get("durations"), f"{actor}/{name}")
    if len(frames) != len(durations):
        raise ValueError(f"{actor}/{name}: frames and durations disagree")
    canvas = _size(raw.get("canvas", canvas), f"{actor}/{name}: canvas")
    return Clip(
        name, frames, durations,
        bool(raw.get("loop", True)),
        bool(raw.get("progress", False)),
        _anchor(raw.get("anchor", anchor), canvas, f"{actor}/{name}"),
        _size(raw.get("display", display), f"{actor}/{name}"), canvas)


def _actor(name, raw):
    if not isinstance(raw, dict):
        raise ValueError(f"{name}: expected a JSON object")
    canvas = _size(raw.get("canvas", NATIVE_FRAME), f"{name}: canvas")
    anchor = _anchor(raw.get("anchor", NATIVE_ANCHOR), canvas, f"{name}: anchor")
    display = _size(raw.get("display", DISPLAY_FRAME), f"{name}: display")
    layers = tuple(raw.get("layers", ("body",)))
    weapon_sets = tuple(raw.get("weapon_sets", ()))
    if len(layers) > 1 and not weapon_sets:
        raise ValueError(f"{name}: layered actor without weapon sets")
    table = raw.get("clips")
    if not isinstance(table, dict) or not table:
        raise ValueError(f"{name}: clip table is missing")
    clips = {clip_name: _clip(name, clip_name, body, anchor, canvas, display)
             for clip_name, body in table.items()}
    weapon_path = raw.get("weapon_path", WEAPON_PATH)
    if not isinstance(weapon_path, str):
        raise ValueError(f"{name}: weapon_path must be a string")
    return Actor(name, anchor, display, canvas, layers, weapon_sets,
                 weapon_path, clips)


class Library:
    """Immutable snapshot: the manifest plus every frame it references, decoded.

    Swapped in whole by ``activate``; the previous snapshot keeps serving frames
    until then, including frames never drawn before the reload.
    """

    def __init__(self, spec, images=None):
        if not isinstance(spec, dict):
            raise ValueError("manifest: expected a JSON object")
        version = spec.get("version", 0)
        if isinstance(version, bool) or not isinstance(version, int) or version != VERSION:
            raise ValueError(f"manifest version {spec.get('version')!r} != {VERSION}")
        actors = spec.get("actors")
        if not isinstance(actors, dict) or not actors:
            raise ValueError("manifest lists no actors")
        self.actors = {name: _actor(name, raw) for name, raw in actors.items()}
        self.images = dict(images or {})

    def path(self, name):
        """Resolved frame path, rejected when it escapes the art root."""
        root = MANIFEST_PATH.parent.resolve()
        path = root / name
        try:
            path.resolve().relative_to(root)
        except ValueError:
            raise ValueError(f"{name}: path escapes the art root")
        return path

    def image(self, name):
        """Decoded frame already held by this snapshot, or None."""
        return self.images.get(name)


_LIBRARY = None
_FAILED_PATH = None
_GENERATION = 0
_CACHE = {}


def _read():
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def overlay_path(actor, weapon, direction, body_name):
    """Manifest-relative path of one weapon overlay, or None when unusable."""
    try:
        return actor.weapon_path.format(set=weapon, dir=direction or 0,
                                        name=Path(body_name).name)
    except (KeyError, IndexError, ValueError):
        return None


def _decode(candidate):
    """Decode and size-check every frame the candidate references.

    Body frames must exist. Overlays are optional per aim key - a frame whose
    overlay was never authored simply draws body-only - but an overlay that is
    there has to load and match the canvas.
    """
    images = {}
    for actor in candidate.actors.values():
        bodies = {}
        for clip in actor.clips.values():
            for name in clip.frames:
                bodies[name] = clip.canvas
                image = images.get(name)
                if image is None:
                    image = _load(candidate.path(name))
                if image.get_size() != clip.canvas:
                    raise ValueError(f"{name}: {image.get_size()} != canvas {clip.canvas}")
                images[name] = image
        if len(actor.layers) > 1:
            for weapon in actor.weapon_sets:
                for direction in DIRECTIONS:
                    for name in sorted(bodies):
                        rel = overlay_path(actor, weapon, direction, name)
                        if rel is None or rel in images:
                            continue
                        path = candidate.path(rel)
                        if not path.is_file():
                            continue
                        overlay = _load(path)
                        if overlay.get_size() != bodies[name]:
                            raise ValueError(f"{rel}: {overlay.get_size()} != canvas {bodies[name]}")
                        images[rel] = overlay
    candidate.images = images
    return candidate


def prepare_reload():
    """Read, validate and decode a candidate snapshot without swapping it in."""
    return _decode(Library(_read()))


def activate(candidate):
    """Swap a prepared snapshot in and retire the frame cache with it."""
    global _LIBRARY, _GENERATION, _FAILED_PATH
    _LIBRARY = candidate
    _FAILED_PATH = None
    _GENERATION += 1
    _CACHE.clear()
    return _GENERATION


def reload():
    """F5 entry point: prepare everything, then activate it in one step.

    Raises on bad metadata or a broken image, leaving the previous library (or
    the procedural fallback) untouched.
    """
    return activate(prepare_reload())


def library():
    """Current library, loading it on first use; None when no art ships."""
    global _FAILED_PATH
    if _LIBRARY is None and _FAILED_PATH != MANIFEST_PATH:
        try:
            activate(prepare_reload())
        except (OSError, ValueError, KeyError, TypeError, OverflowError, pg.error):
            _FAILED_PATH = MANIFEST_PATH
    return _LIBRARY


def generation():
    return _GENERATION


def core_index(color):
    try:
        return WARDEN_CORES.index(tuple(color))
    except ValueError:
        return None


def _load(path):
    surface = pg.image.load(str(path))
    return surface.convert_alpha() if pg.display.get_init() else surface


def _layer(lib, actor, spec, index, direction, weapon):
    """Composite one frame from the snapshot; never touches the disk."""
    body = lib.image(spec.frames[index])
    if body is None:
        return None
    if actor.layers == ("body",) or weapon is None:
        return body
    image = pg.Surface(spec.canvas, pg.SRCALPHA)
    image.blit(body, (0, 0))
    overlay = lib.image(overlay_path(actor, weapon, direction, spec.frames[index]))
    if overlay is not None:
        image.blit(overlay, (0, 0))
    return image


def _finish(image, facing, canvas, display):
    if facing < 0:
        image = pg.transform.flip(image, True, False)
        shifted = pg.Surface(canvas, pg.SRCALPHA)
        shifted.blit(image, (1, 0))
        image = shifted
    return image if display == canvas else pg.transform.scale(image, display)


def frame(actor, clip, time=0.0, facing=1, direction=None, weapon=None,
          progress=None, beat=None):
    """Display-size composite for one frame, or None when art is unavailable.

    ``time`` is seconds into a looping clip; ``beat`` is a frame index expressed
    in that clip's own seconds; ``progress`` drives a normalized 0..1 clip.
    """
    lib = library()
    if lib is None:
        return None
    entry = lib.actors.get(actor)
    spec = entry.clips.get(clip) if entry is not None else None
    if spec is None:
        return None
    if beat is not None:
        time = spec.start(beat)
    index = spec.index(time, progress)
    key = (actor, clip, index, facing, direction, weapon)
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    image = _layer(library(), entry, spec, index, direction, weapon)
    if image is None:
        return None
    try:
        image = _finish(image, facing, spec.canvas, spec.display)
    except (pg.error, ValueError):
        return None
    _CACHE[key] = image
    return image


def has_clip(actor, clip):
    lib = library()
    return lib is not None and actor in lib.actors and clip in lib.actors[actor].clips


def display_anchor(actor, clip, facing=1):
    """Clip anchor in display space: per-clip sizing plus the flip nudge."""
    lib = library()
    entry = lib.actors.get(actor) if lib is not None else None
    spec = entry.clips.get(clip) if entry is not None else None
    canvas = spec.canvas if spec is not None else NATIVE_FRAME
    anchor = spec.anchor if spec is not None else NATIVE_ANCHOR
    display = spec.display if spec is not None else DISPLAY_FRAME
    ax = canvas[0] - anchor[0] if facing < 0 else anchor[0]
    return (round(ax * display[0] / canvas[0]),
            round(anchor[1] * display[1] / canvas[1]))


def place(surface, actor, clip, x, y, image, facing=1):
    """Blit a library frame at its own display anchor, corrected for facing."""
    ax, ay = display_anchor(actor, clip, facing)
    surface.blit(image, (x - ax, y - ay))
