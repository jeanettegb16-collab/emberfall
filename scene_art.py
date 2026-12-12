"""EMBERFALL scene art library: baked world and atmosphere assets.

Mirrors the character art library's contract - manifest, a snapshot that owns
its decoded frames, prepare/activate reload, transactional generation counter -
for the world layer: per-area backgrounds, foreground terrain and hazards,
gatehouse strips, tungsten fixtures and silhouettes, and the animated fire,
smoke, fog and cloud tiles.

``prepare_reload`` validates and decodes a candidate without touching the
running one; ``activate`` swaps it in, so an F5 is all-or-nothing. Drawing reads
only the snapshot, so no frame ever touches the disk after the swap.

Every lookup is optional. A missing manifest, slot or image makes ``frame``
return ``None`` so callers keep their procedural fallback, slot by slot.
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import pygame as pg

ROOT = Path(__file__).resolve().parent
ART_DIR = ROOT / "art" / "scenes"
MANIFEST_PATH = ART_DIR / "manifest.json"
VERSION = 1


def _size(value, label, default=None):
    if value is None:
        if default is None:
            raise ValueError(f"{label}: expected [w, h]")
        return tuple(default)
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


@dataclass(frozen=True)
class Clip:
    """One slot's frames, their durations and how the sequence advances."""
    name: str
    frames: tuple
    durations: tuple
    loop: bool = True
    progress: bool = False
    anchor: tuple = (0, 0)
    display: tuple = None

    @property
    def count(self):
        return len(self.frames)

    @property
    def duration(self):
        return sum(self.durations)

    @property
    def fps(self):
        return 1.0 / self.durations[0] if self.durations and self.durations[0] > 0 else 0.0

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
class Slot:
    """One named asset: its clip plus the native canvas and extra metadata."""
    name: str
    clip: Clip
    canvas: tuple
    data: dict = field(default_factory=dict)

    @property
    def display(self):
        return self.clip.display or self.canvas


def _slot(name, raw):
    if not isinstance(raw, dict):
        raise ValueError(f"{name}: slot must be a JSON object")
    clip_raw = raw.get("clip")
    if clip_raw is None:
        clip_raw = {}
    if not isinstance(clip_raw, dict):
        raise ValueError(f"{name}: clip must be a JSON object")
    frames = clip_raw.get("frames")
    if not isinstance(frames, (list, tuple)) or not frames:
        raise ValueError(f"{name}: slot has no frames")
    for frame in frames:
        if not isinstance(frame, str) or not frame:
            raise ValueError(f"{name}: frames must be non-empty paths")
    frames = tuple(frames)
    canvas = _size(raw.get("canvas"), f"{name}: canvas")
    durations = clip_raw.get("durations")
    clip = Clip(name, frames,
                _durations(durations if durations is not None else [1.0] * len(frames),
                           f"{name}: durations"),
                bool(clip_raw.get("loop", True)),
                bool(clip_raw.get("progress", False)),
                _point(clip_raw.get("anchor"), f"{name}: anchor"),
                _size(clip_raw.get("display"), f"{name}: display", canvas))
    if len(clip.frames) != len(clip.durations):
        raise ValueError(f"{name}: frames and durations disagree")
    data = raw.get("data") or {}
    if not isinstance(data, dict):
        raise ValueError(f"{name}: data must be a JSON object")
    return Slot(name, clip, canvas, dict(data))


class Snapshot:
    """Immutable snapshot: the manifest plus every frame it references, decoded.

    Swapped in whole by ``activate``; the previous snapshot keeps serving frames
    until then, including frames never drawn before the reload.
    """

    def __init__(self, spec, images=None):
        if not isinstance(spec, dict):
            raise ValueError("scene manifest: expected a JSON object")
        version = spec.get("version", 0)
        if isinstance(version, bool) or not isinstance(version, int) or version != VERSION:
            raise ValueError(f"scene manifest version {spec.get('version')!r} != {VERSION}")
        slots = spec.get("slots")
        if not isinstance(slots, dict) or not slots:
            raise ValueError("scene manifest lists no slots")
        self.slots = {name: _slot(name, raw) for name, raw in slots.items()}
        meta = spec.get("meta") or {}
        if not isinstance(meta, dict):
            raise ValueError("scene manifest: meta must be a JSON object")
        decor = meta.get('decor', [])
        if not isinstance(decor, list):
            raise ValueError('scene meta.decor must be a list')
        for i, item in enumerate(decor):
            if not isinstance(item, dict) or not isinstance(item.get('slot'), str) or item['slot'] not in self.slots:
                raise ValueError(f'scene meta.decor[{i}]: unknown slot')
            _point(item.get('at'), f'scene meta.decor[{i}].at', default=None)
            if item.get('at') is None:
                raise ValueError(f'scene meta.decor[{i}]: missing at')
        self.meta = dict(meta)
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


def _decode(snapshot):
    """Decode and size-check every referenced frame; a bad file blocks the swap."""
    images = {}
    for entry in snapshot.slots.values():
        for name in entry.clip.frames:
            image = images.get(name)
            if image is None:
                image = _load(snapshot.path(name))
            if image.get_size() != entry.canvas:
                raise ValueError(f"{name}: {image.get_size()} != canvas {entry.canvas}")
            images[name] = image
    snapshot.images = images
    return snapshot


def prepare_reload():
    """Read, validate and decode a candidate snapshot without swapping it in."""
    return _decode(Snapshot(_read()))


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

    Raises on bad metadata or a broken image, leaving the previous snapshot in
    place so the running world keeps its current surfaces.
    """
    return activate(prepare_reload())


def library():
    """Current snapshot, loading it on first use; None when no art ships."""
    global _FAILED_PATH
    if _LIBRARY is None and _FAILED_PATH != MANIFEST_PATH:
        try:
            activate(prepare_reload())
        except (OSError, ValueError, KeyError, TypeError, OverflowError, pg.error):
            _FAILED_PATH = MANIFEST_PATH
    return _LIBRARY


def generation():
    return _GENERATION


def names():
    """Every slot name the current snapshot declares."""
    lib = library()
    return tuple(lib.slots) if lib is not None else ()


def slot(name):
    lib = library()
    return lib.slots.get(name) if lib is not None else None


def clip(name):
    entry = slot(name)
    return entry.clip if entry is not None else None


def meta(key, default=None):
    lib = library()
    return lib.meta.get(key, default) if lib is not None else default


def data(name, key, default=None):
    entry = slot(name)
    return entry.data.get(key, default) if entry is not None else default


def _load(path):
    surface = pg.image.load(str(path))
    return surface.convert_alpha() if pg.display.get_init() else surface


def _compose(lib, entry, index):
    """Scale one decoded frame into its display size; no disk access."""
    image = lib.image(entry.clip.frames[index])
    if image is None:
        return None
    display = entry.display
    return image if display == entry.canvas else pg.transform.scale(image, display)


def frame(name, time=0.0, progress=None, beat=None):
    """Display-size surface for one slot frame, or None when art is unavailable.

    ``time`` is seconds into a looping clip; ``beat`` is a frame index expressed
    in that clip's own seconds; ``progress`` drives a normalized 0..1 clip.
    """
    entry = slot(name)
    if entry is None:
        return None
    spec = entry.clip
    if beat is not None:
        time = spec.start(beat)
    key = (name, spec.index(time, progress))
    cached = _CACHE.get(key)
    if cached is not None:
        return cached
    try:
        image = _compose(library(), entry, key[1])
    except (pg.error, ValueError):
        return None
    if image is None:
        return None
    _CACHE[key] = image
    return image


def sequence(name):
    """Every frame of a clip at display size, in order; empty when the slot is missing.

    Frames are addressed by their own start time, so a clip whose durations are
    not uniform still yields exactly one image per authored frame.
    """
    entry = slot(name)
    if entry is None:
        return ()
    spec = entry.clip
    return tuple(image for image in (frame(name, time=spec.start(i))
                                     for i in range(spec.count))
                 if image is not None)


def fps(name):
    spec = clip(name)
    return spec.fps if spec is not None else 0.0


def place(surface, name, x, y, image=None, time=0.0):
    """Blit a slot at its authored anchor, or at (x, y) when it declares none."""
    entry = slot(name)
    image = image if image is not None else frame(name, time)
    if image is None:
        return None
    ax, ay = entry.clip.anchor if entry is not None else (0, 0)
    if entry is not None:
        ax = round(ax * image.get_width() / entry.canvas[0])
        ay = round(ay * image.get_height() / entry.canvas[1])
    surface.blit(image, (x - ax, y - ay))
    return image


def blit(surface, name, pos, image=None, rect=None, flags=0, time=0.0):
    """Blit a slot anywhere, with the same optional clip rect and blend flags."""
    image = image if image is not None else frame(name, time)
    if image is None:
        return None
    surface.blit(image, pos, rect, special_flags=flags)
    return image
