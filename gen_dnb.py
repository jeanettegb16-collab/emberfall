"""EMBERFALL companion: procedural drum & bass generator.

Writes a 64-bar F-minor DnB arrangement (172 BPM, TPQ 480) into dnb_output/:
  - dnb_ambient_full.mid   combined: Drums(ch10/idx9 GM) / Sub Bass(ch1) /
                           Pads(ch2) / Lead Texture(ch3)
  - drums.mid, sub.mid, pads.mid, lead_texture.mid   single-track versions

Structure (64 bars):
  intro 1-8      hats+ride only, pad velocity ramp 30->65
  build 9-16     sub enters bar 9; kick+snare from bar 13 (two-step)
  main 17-32     lead enters bar 21
  breakdown 33-40 pads loudest + lead, soft kick beat 1 + rimshot(37) beat 3;
                 sub returns for the last 2 bars (39-40)
  main 41-56     two-step with more fills
  outro 57-64    strips to pads+hats, ends on a held Fm chord

Run:  python gen_dnb.py        (needs mido:  python -m pip install mido)
"""
import os
import random

import mido

# ---------------------------------------------------------------- config ---
SEED = 20261118            # fixed seed; change it to re-roll arrangement details
BPM = 172
TPQ = 480                  # ticks per quarter note
BARS = 64
KEY_NAME = "F minor"

PROB_GHOST_SNARE = 0.4     # ghost snares on steps 4 / 8 / 15
PROB_OPEN_HAT = 0.25       # open hat (46) on step 16
PROB_MAIN2_KICK = 0.35     # extra fill kicks in main section 2 ("more fills")

HUM_TICKS = 8              # drum humanize: +/- ticks (no swing applied to hats)
HUM_VEL = 10               # drum humanize: +/- velocity
SNARE_LATE = 4             # snares land this many ticks late

# GM percussion note numbers
KICK, SNARE, RIMSHOT, CHAT, OHAT, RIDE = 36, 38, 37, 42, 46, 51

BAR = TPQ * 4              # 1920 ticks per bar
STEP = TPQ // 4            # 120 ticks per 16th step; steps are 1-indexed 1..16

OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dnb_output")


def section_of(bar):
    """Section name for a 1-indexed bar number."""
    if bar <= 8:
        return "intro"
    if bar <= 16:
        return "build"
    if bar <= 32:
        return "main1"
    if bar <= 40:
        return "breakdown"
    if bar <= 56:
        return "main2"
    return "outro"


# Pads: one chord per bar, 4-bar cycle i - bIII - bVII - v in F minor.
# 4-note wide voicings: root in octave 3, other voices octaves 3-5.
PAD_CHORDS = [
    ("Fm9",        [53, 57, 64, 67]),   # F3 A3 E4 G4
    ("Dbmaj7",     [50, 57, 60, 65]),   # Db3 A3 C4 F4
    ("Ebmaj7add9", [51, 58, 62, 65]),   # Eb3 Bb3 D4 F4
    ("Cm7",        [48, 55, 58, 63]),   # C3 G3 Bb3 Eb4
]
# Pitch-class sets of the same chords (for "chord tones on strong beats" in lead)
CHORD_PCS = [
    {0, 4, 5, 7, 9},       # Fm9: F A C E G
    {0, 1, 5, 9},          # Dbmaj7: Db F A C
    {2, 3, 5, 7, 10},      # Ebmaj7(add9): D Eb F G Bb
    {0, 3, 7, 10},         # Cm7: C Eb G Bb
]
# Sub root cycle: Fm 2 bars / Db 1 / Eb 1 (MIDI 29-41 range)
SUB_ROOTS = ["F", "F", "Db", "Eb"]


def sub_root(bar, sec):
    r = SUB_ROOTS[(bar - 1) % 4]
    if r == "F":
        return 29 if sec == "build" else 41   # darker low end while building
    return {"Db": 35, "Eb": 37}[r]


# --------------------------------------------------------------- drums -----
def _h(rnd, t, v):
    """Humanize a drum hit: +/- HUM_TICKS time, +/- HUM_VEL velocity."""
    t += rnd.randint(-HUM_TICKS, HUM_TICKS)
    v = max(1, min(127, v + rnd.randint(-HUM_VEL, HUM_VEL)))
    return t, v


def make_drums(rnd):
    """Returns [(time_ticks, gm_note, velocity, dur_ticks), ...] for ch 9."""
    notes = []

    for bar in range(1, BARS + 1):
        sec = section_of(bar)
        t0 = (bar - 1) * BAR
        # 1-bar fill at the end of every 8 bars (not in the stripped outro)
        is_fill = (bar % 8 == 0) and sec != "outro"

        def add_bar(nm, step, vel, late=0):
            t = t0 + (step - 1) * STEP + late
            t, v = _h(rnd, t, vel)
            notes.append((max(0, t), nm, v, 24))   # never before tick 0

        # closed hats on every 8th (steps 1,3,5...) with alternating accent;
        # humanized but never swung. Softer in breakdown/outro, tapering in outro.
        for i, step in enumerate(range(1, 16, 2)):
            if is_fill and step > 8:
                continue                       # hats drop out over the fill's second half
            base = rnd.randint(50, 64) if i % 2 == 0 else rnd.randint(70, 84)
            if sec in ("breakdown", "outro"):
                base = max(30, base - 25)
            if sec == "outro":
                base = int(base * (1.0 - 0.35 * (bar - 57) / 7.0))
            add_bar(CHAT, step, base)

        # ride: intro/outro only (quarters + ghost 8ths)
        if sec in ("intro", "outro"):
            for step in (1, 5, 9, 13):
                add_bar(RIDE, step, rnd.randint(55, 78))
            for step in (3, 7, 11, 15):
                if rnd.random() < 0.3:
                    add_bar(RIDE, step, rnd.randint(35, 52))

        if is_fill:
            # snare roll across the bar; velocity rises 40 -> 110 (steepest over
            # the last 4 steps) into the next section
            for step in range(1, 17):
                vel = int(40 + (110 - 40) * (step - 1) / 15.0)
                add_bar(SNARE, step, vel, late=SNARE_LATE)
            continue

        if sec in ("intro", "outro"):
            continue                           # hats + ride only

        if sec == "build" and bar < 13:
            continue                           # sub + hats only until the drums drop in

        if sec == "breakdown":
            add_bar(KICK, 1, rnd.randint(55, 75))          # soft kick on beat 1
            add_bar(RIMSHOT, 9, rnd.randint(45, 65))       # rimshot (37) on beat 3
            continue

        # full two-step pattern: build / main1 / main2
        add_bar(KICK, 1, rnd.randint(95, 115))             # kick steps 1 & 11
        add_bar(KICK, 11, rnd.randint(80, 100))
        add_bar(SNARE, 5, rnd.randint(95, 115), late=SNARE_LATE)    # snare 5 & 13
        add_bar(SNARE, 13, rnd.randint(95, 115), late=SNARE_LATE)

        if bar % 4 == 0:                       # every 4th bar: extra kick + ghost snare
            add_bar(KICK, rnd.choice((4, 15)), rnd.randint(70, 90))
            add_bar(SNARE, rnd.choice((8, 16)), rnd.randint(30, 42), late=SNARE_LATE)

        p_ghost = PROB_GHOST_SNARE * (1.6 if sec == "main2" else 1.0)
        for step in (4, 8, 15):                # random ghost snares vel 25-40
            if rnd.random() < p_ghost:
                add_bar(SNARE, step, rnd.randint(25, 40), late=SNARE_LATE)

        if rnd.random() < PROB_OPEN_HAT:       # open hat (46) on step 16
            add_bar(OHAT, 16, rnd.randint(55, 75))

        if sec == "main2" and rnd.random() < PROB_MAIN2_KICK:
            add_bar(KICK, 15, rnd.randint(60, 80))          # more fills in main 2
    return notes


# ------------------------------------------------------------------ sub ----
def make_sub(rnd):
    """Root drone, MIDI 29-41. Silent in intro/outro; drops out of the
    breakdown except its last 2 bars (39-40). Notes slightly shorter than a bar."""
    notes = []
    for bar in range(1, BARS + 1):
        sec = section_of(bar)
        if sec in ("intro", "outro"):
            continue
        if sec == "breakdown" and bar < 39:
            continue
        t0 = (bar - 1) * BAR
        dur = BAR - 96 - rnd.randint(0, 24)
        notes.append((t0, sub_root(bar, sec), rnd.randint(90, 100), dur))
    return notes


# ----------------------------------------------------------------- pads ----
def make_pads(rnd):
    """Present throughout; vel ramp 30->65 in intro, loudest in breakdown.
    Voicings overlap ~30 ticks into the next chord; bar 64 holds Fm."""
    notes = []
    for bar in range(1, BARS + 1):
        sec = section_of(bar)
        t0 = (bar - 1) * BAR
        if bar == BARS:
            voicing = [53, 57, 60, 65]         # F3 A3 C4 F4 - held Fm to close
            dur = int(BAR * 1.5)
            vel = rnd.randint(70, 82)
        else:
            name, voicing = PAD_CHORDS[(bar - 1) % 4]
            dur = BAR + 30 + rnd.randint(-10, 10)
            if sec == "intro":
                base = int(30 + (65 - 30) * (bar - 1) / 7.0)   # ramp 30 -> 65
            elif sec == "breakdown":
                base = rnd.randint(78, 92)                     # pads loudest here
            else:
                base = rnd.randint(55, 75)
            vel = max(1, min(127, base + rnd.randint(-5, 5)))
        for n in voicing:
            v = max(1, min(127, vel + rnd.randint(-3, 3)))
            notes.append((t0, n, v, dur))
    return notes


# ----------------------------------------------------------------- lead ----
LEAD_SCALE = [72, 73, 75, 77, 79, 80, 82, 84, 85, 87, 88, 90]   # F minor, MIDI 72-90


def make_lead(rnd):
    """Sparse texture: 1-3 notes/bar, long notes with a few short 8ths,
    chord tones on strong beats. Only in main sections + breakdown; enters bar 21."""
    notes = []
    for bar in range(1, BARS + 1):
        sec = section_of(bar)
        if sec not in ("main1", "main2", "breakdown"):
            continue
        if sec == "main1" and bar < 21:
            continue
        t0 = (bar - 1) * BAR
        pcs = CHORD_PCS[(bar - 1) % 4]
        chord_tones = [n for n in LEAD_SCALE if n % 12 in pcs]
        used_steps = set()

        def put(step, note, dur, vel):
            notes.append((t0 + (step - 1) * STEP, note, vel, dur))
            used_steps.add(step)

        # note 1: chord tone on beat 1, long
        put(1, rnd.choice(chord_tones), BAR - 120, rnd.randint(60, 85))
        if rnd.random() < 0.75:               # note 2: strong beat, mostly chord tones
            step = rnd.choice((5, 9, 13))
            pool = chord_tones if rnd.random() < 0.6 else LEAD_SCALE
            dur = STEP * 2 if rnd.random() < 0.3 else BAR // 2 - 60   # a few short 8ths
            put(step, rnd.choice(pool), dur, rnd.randint(50, 80))
        if rnd.random() < 0.45:               # note 3: optional passing scale note
            cands = [s for s in range(2, 17) if not any(abs(s - u) <= 1 for u in used_steps)]
            if cands:
                step = rnd.choice(cands)
                dur = STEP * 2 if rnd.random() < 0.35 else BAR // 2 - 60
                put(step, rnd.choice(LEAD_SCALE), dur, rnd.randint(50, 80))
    return notes


# ------------------------------------------------------------ file output --
def _track(name, channel, program, notes, with_tempo):
    tr = mido.MidiTrack()
    tr.name = name
    if with_tempo:
        tr.append(mido.MetaMessage("set_tempo", tempo=int(round(60_000_000 / BPM)), time=0))
    if program is not None:
        tr.append(mido.Message("program_change", channel=channel, program=program, time=0))
    events = []
    for (t, n, v, d) in notes:
        events.append((t, 0, mido.Message("note_on", channel=channel, note=n, velocity=v, time=0)))
        events.append((t + d, 1, mido.Message("note_off", channel=channel, note=n, velocity=0, time=0)))
    events.sort(key=lambda e: (e[0], e[1]))   # note_on before note_off at equal ticks
    prev = 0
    for t, _, m in events:
        m.time = t - prev                      # mido uses relative deltas
        tr.append(m)
        prev = t
    return tr


def _write(path, tracks):
    mid = mido.MidiFile(ticks_per_beat=TPQ)
    mid.tracks = []
    for i, (name, ch, prog, notes) in enumerate(tracks):
        mid.tracks.append(_track(name, ch, prog, notes, with_tempo=(i == 0)))
    mid.save(path)


def _report(path):
    """Read the file back with mido (proves it opens cleanly); return
    [(track name, note count)] and total length in seconds."""
    mid = mido.MidiFile(path)
    rows = []
    total_ticks = 0
    for tr in mid.tracks:
        n = 0
        t = end = 0
        for m in tr:
            t += m.time
            if m.type == "note_on" and m.velocity > 0:
                n += 1
            if m.type in ("note_on", "note_off"):
                end = max(end, t)
        total_ticks = max(total_ticks, end)
        rows.append((tr.name or "?", n))
    secs = total_ticks / TPQ * 60.0 / BPM
    return rows, secs


def main():
    rnd = random.Random(SEED)
    os.makedirs(OUT_DIR, exist_ok=True)

    drums = make_drums(rnd)
    sub = make_sub(rnd)
    pads = make_pads(rnd)
    lead = make_lead(rnd)

    full = [
        ("Drums", 9, 0, drums),          # GM drums on channel 10 (index 9)
        ("Sub Bass", 0, 38, sub),        # ch1, synth bass
        ("Pads", 1, 89, pads),           # ch2, warm pad 2
        ("Lead Texture", 2, 81, lead),   # ch3, square lead
    ]
    files = {
        "dnb_ambient_full.mid": full,
        "drums.mid": [("Drums", 9, 0, drums)],
        "sub.mid": [("Sub Bass", 0, 38, sub)],
        "pads.mid": [("Pads", 1, 89, pads)],
        "lead_texture.mid": [("Lead Texture", 2, 81, lead)],
    }

    print(f"EMBERFALL DnB generator - {KEY_NAME}, {BPM} BPM, TPQ {TPQ}, "
          f"{BARS} bars, seed {SEED}")
    for fname, tracks in files.items():
        path = os.path.join(OUT_DIR, fname)
        _write(path, tracks)
        rows, secs = _report(path)       # read back: must open without errors
        detail = "  ".join(f"{name}: {n} notes" for name, n in rows)
        print(f"wrote {path}   [{detail}]   length {secs:.1f}s")


if __name__ == "__main__":
    main()
