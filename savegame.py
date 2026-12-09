"""Save/load: JSON snapshot of player progress next to the source."""
import json
from pathlib import Path

SAVE_PATH = Path(__file__).parent / "savegame.json"


def save(data: dict) -> bool:
    try:
        SAVE_PATH.write_text(json.dumps(data, indent=1))
        return True
    except OSError:
        return False


def load():
    if not SAVE_PATH.exists():
        return None
    try:
        return json.loads(SAVE_PATH.read_text())
    except (OSError, ValueError):
        return None


def exists() -> bool:
    return SAVE_PATH.exists()
