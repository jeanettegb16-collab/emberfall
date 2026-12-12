"""Runtime bindings for the extra presentation art slots.

Every lookup is optional: a missing slot leaves the procedural drawing in
place, slot by slot, and nothing here reads or writes simulation state.
"""

# ------------------------------------------------------------------ slots ---
# Shared with export_extra_art.py; one name per authored slot.
PICKUPS = {'coin': 'props/coin', 'heal': 'props/heal', 'relic': 'props/relic'}
BRAZIER = 'props/brazier'
BRAZIER_LIT = 'props/brazier_lit'
BULKHEAD_JAMB = 'props/bulkhead_jamb'
BULKHEAD_PANEL = 'props/bulkhead_panel'
BULKHEAD_LAMPS = {'open': 'props/bulkhead_lamp_open',
                  'cleared': 'props/bulkhead_lamp_cleared',
                  'locked': 'props/bulkhead_lamp_locked'}
SPARK = 'fx/spark'
IMPACT = 'fx/impact'
TRAIL = 'fx/trail'
GLYPH = 'hud/glyph/{key}'
SLOT = 'hud/slot'
RANK_FILLED = 'hud/rank/filled'
RANK_EMPTY = 'hud/rank/empty'
SLIDER = 'hud/slider'
RETICLE = 'hud/reticle'


def plate(w, h):
    """Instrument plate slot for one exact pixel size."""
    return f"hud/plate/{w}x{h}"


def glyph(key):
    return GLYPH.format(key=key)


def bulkhead_lamp(cleared, opened):
    return BULKHEAD_LAMPS['open' if opened >= 1 else 'cleared' if cleared else 'locked']
