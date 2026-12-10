"""Save/load: JSON snapshot of player progress next to the source.

Writes are atomic (temp in the same directory, then replace) so a failure can
never truncate a working save. Reads are validated and cached by file identity
so the title menu can poll exists() every frame without touching the disk.
"""
import json
import os
import tempfile
from pathlib import Path

SAVE_PATH = Path(__file__).parent / "savegame.json"

# Known progress fields. Unknown keys are kept verbatim; a missing required
# field or a wrong type anywhere makes the whole snapshot unusable.
_REQUIRED = ("sparks", "hp", "upgrades", "relics", "sparks_earned", "deaths",
             "taken", "boss_dead")

_cache = {"key": None, "data": None}


def _int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _bool(v):
    return isinstance(v, bool)


def _str(v):
    return isinstance(v, str)


def _list(v):
    return isinstance(v, list)


def _dict(v):
    return isinstance(v, dict)


_TYPES = {"sparks": _int, "hp": _int, "sparks_earned": _int, "deaths": _int,
          "checkpoint": _int, "checkpoint_id": _str, "boss_dead": _bool,
          "upgrades": _dict, "relics": _list, "encounter_rewards": _list, "cleared_rooms": _list,
          "taken": _list, "vol_music": _num, "vol_sfx": _num}


def _upgrade_limits():
    from data import UPGRADES
    return {u["key"]: u["max"] for u in UPGRADES}


def validate(data):
    """Return the snapshot when it is a usable save, else None."""
    if not isinstance(data, dict) or not ('checkpoint' in data or 'checkpoint_id' in data):
        return None
    for key, ok in _TYPES.items():
        if key not in data:
            if key in _REQUIRED:
                return None
            continue
        if not ok(data[key]):
            return None
    limits = _upgrade_limits()
    for key, lvl in data["upgrades"].items():
        if not _int(lvl) or lvl < 0 or (key in limits and lvl > limits[key]):
            return None
    for key in ("relics", "encounter_rewards", "taken", "cleared_rooms"):
        if key in data and not all(isinstance(i, (str, int)) and not isinstance(i, bool)
                                   for i in data[key]):
            return None
    return data


def _discard(tmp):
    if tmp:
        try:
            os.remove(tmp)
        except OSError:
            pass


def _atomic_write(path, data):
    payload = json.dumps(data, indent=1)
    tmp = None
    try:
        fd, tmp = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp",
                                   dir=str(path.parent))
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(payload)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except OSError:
        _discard(tmp)
        return False
    return True


def save(data: dict) -> bool:
    if not _atomic_write(Path(SAVE_PATH), data):
        return False
    _cache["key"] = None
    return True


def load_crt():
    path = Path(SAVE_PATH).with_name('display.json')
    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return 'subtle'
    value = data.get('crt') if isinstance(data, dict) else None
    return value if value in ('off', 'subtle', 'strong') else 'subtle'


def save_crt(style):
    return _atomic_write(Path(SAVE_PATH).with_name('display.json'), {'crt': style})


def _read():
    """Validated snapshot, cached by (path, mtime, size) to avoid per-frame I/O."""
    try:
        st = SAVE_PATH.stat()
    except OSError:
        _cache["key"] = _cache["data"] = None
        return None
    key = (str(SAVE_PATH), st.st_mtime_ns, st.st_size)
    if _cache["key"] == key:
        return _cache["data"]
    try:
        data = validate(json.loads(SAVE_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        data = None
    _cache["key"] = key
    _cache["data"] = data
    return data


def load():
    data = _read()
    return dict(data) if data else None


def exists() -> bool:
    return _read() is not None
