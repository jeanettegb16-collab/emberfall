"""Procedural audio: all SFX and the music loop are synthesized at startup
from raw sample buffers - no external asset files. Independent volume for
music and SFX, with mute toggles.
"""
import math
import array
import random

SR = 22050


def _sound(samples):
    import pygame
    buf = array.array("h", (max(-32767, min(32767, int(s * 32767))) for s in samples))
    return pygame.mixer.Sound(buffer=buf.tobytes())


def _gen(dur, fn):
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        p = i / n
        out.append(max(-1.0, min(1.0, fn(t, p))))
    return out


def _noise(seed):
    rnd = random.Random(seed)
    return [rnd.uniform(-1, 1) for _ in range(int(SR))]


class Audio:
    def __init__(self):
        self.ok = False
        self.sounds = {}
        self.music = None
        self.music_playing = False
        self.vol_music = 0.6
        self.vol_sfx = 0.8
        self.mute_music = False
        self.mute_sfx = False
        self._ambience = []
        self._ambience_level = None
        try:
            import pygame
            if not pygame.mixer.get_init():
                pygame.mixer.init(SR, -16, 1, 512, allowedchanges=0)
            self.ok = True
            self._build()
            self._build_ambience(pygame.mixer)
        except Exception:
            self.ok = False

    # ------------------------------------------------------------ synthesis --
    def _build(self):
        n1, n2 = _noise(7), _noise(13)

        def env(p, k=4):  # exponential-ish decay envelope
            return (1 - p) ** k

        S = self.sounds
        S["slash"] = _sound(_gen(.12, lambda t, p: n1[int(t * SR) % SR] * env(p, 6) * .5))
        S["hit"] = _sound(_gen(.16, lambda t, p: math.sin(2 * math.pi * 90 * t) * env(p, 4) * .8
                               + n2[int(t * SR) % SR] * env(p, 7) * .35))
        S["guard_hit"] = _sound(_gen(.11, lambda t, p: env(p, 6) * (
            .30 * math.sin(math.tau * 740 * t) + .18 * math.sin(math.tau * 1133 * t)
            + .22 * n2[int(t * SR) % SR] * env(p, 4))))
        S["heavy_hit"] = _sound(_gen(.3, lambda t, p: math.sin(2 * math.pi * 55 * t) * env(p, 3) * .9
                                     + n1[int(t * SR) % SR] * env(p, 5) * .4))
        S["jump"] = _sound(_gen(.18, lambda t, p: math.sin(2 * math.pi * (240 + 320 * p) * t) * env(p, 2.5) * .3))
        S["djump"] = _sound(_gen(.2, lambda t, p: math.sin(2 * math.pi * (360 + 520 * p) * t) * env(p, 2.5) * .3))
        S["land"] = _sound(_gen(.1, lambda t, p: n2[int(t * SR) % SR] * env(p, 6) * .4))
        S["step"] = _sound(_gen(.055, lambda t, p: env(p, 6) * (
            .15 * math.sin(math.tau * 135 * t) + .10 * n2[int(t * SR) % SR])))
        S["dash"] = _sound(_gen(.2, lambda t, p: n1[int(t * SR) % SR] * math.sin(30 * t) * env(p, 3) * .5))
        S["hurt"] = _sound(_gen(.22, lambda t, p: (2 * ((t * 200) % 1) - 1) * env(p, 4) * .5
                                + n2[int(t * SR) % SR] * env(p, 5) * .3))
        S["coin"] = _sound(_gen(.18, lambda t, p: math.sin(2 * math.pi * (990 if p < .45 else 1480) * t)
                                * env(p, 2.5) * .3))
        S["heal"] = _sound(_gen(.4, lambda t, p: math.sin(2 * math.pi * [523, 659, 784][int(p * 3)] * t) * env(p, 1.5) * .3))
        S["checkpoint"] = _sound(_gen(.55, lambda t, p: (math.sin(2 * math.pi * 660 * t) + math.sin(2 * math.pi * 990 * t))
                                               * env(p, 1.8) * .22))
        S["switch"] = _sound(_gen(.1, lambda t, p: n1[int(t * SR) % SR] * env(p, 5) * .35))
        S["ui"] = _sound(_gen(.06, lambda t, p: math.sin(2 * math.pi * 440 * t) * env(p, 3) * .25))
        S["sel"] = _sound(_gen(.1, lambda t, p: math.sin(2 * math.pi * 660 * t) * env(p, 2.5) * .3))
        S["roar"] = _sound(_gen(.7, lambda t, p: (2 * ((t * 55 + 8 * math.sin(t * 30)) % 1) - 1) * env(p, 1.6) * .6
                                 + n2[int(t * SR) % SR] * env(p, 2) * .3))
        S["boom"] = _sound(_gen(.45, lambda t, p: n1[int(t * SR) % SR] * math.sin(20 * t) * env(p, 2.2) * .7))
        S["death"] = _sound(_gen(.8, lambda t, p: (2 * ((t * 160 * (1 - p)) % 1) - 1) * env(p, 1.5) * .4))
        S["victory"] = _sound(_gen(.9, lambda t, p: math.sin(2 * math.pi * [523, 659, 784, 1046][int(p * 4)] * t)
                                      * env(p, 1.2) * .3))
        S["bolt"] = _sound(_gen(.14, lambda t, p: math.sin(2 * math.pi * (700 - 500 * p) * t) * env(p, 3) * .25))
        for name, freq, dur, grit in (
                ("tell_ashling", 190, .14, .13), ("tell_skitter", 570, .09, .09),
                ("tell_bulwark", 95, .24, .17), ("tell_wick", 680, .21, .02),
                ("tell_dash", 155, .21, .12), ("tell_burst", 245, .26, .10),
                ("swing_blade", 480, .12, .26), ("swing_hammer", 78, .20, .22),
                ("swing_lance", 820, .12, .10),
                ("arc_light", 1040, .11, .12), ("arc_heavy", 355, .28, .27)):
            S[name] = _sound(_gen(dur, lambda t, p: env(p, 2.6) * min(1, t * 230) *
                (.16 * math.sin(2 * math.pi * freq * t * (1 + .28 * p)) +
                 grit * n1[int(t * SR) % SR])))
        self._music()

    def _music(self):
        """Dark 12-bar loop: square bass, quiet arp lead, noise hats."""
        bpm = 116.0
        beat = 60.0 / bpm
        bars = 12
        roots = [55.0, 55.0, 43.65, 49.0] * 3          # A A F G x3
        n = int(SR * beat * 4 * bars)
        out = [0.0] * n
        hat = _noise(21)
        for bar in range(bars):
            r = roots[bar % 4]
            b0 = int(bar * 4 * beat * SR)
            # bass on beats 1 and 3
            for k, bidx in enumerate((0, 2)):
                start = b0 + int(bidx * beat * SR)
                dur = int(beat * .9 * SR)
                for i in range(dur):
                    if start + i < n:
                        t = i / SR
                        out[start + i] += (2 * ((t * r) % 1) - 1) * .30 * (1 - i / dur)
            # arp lead: 8th notes
            for e in range(8):
                start = b0 + int(e * beat / 2 * SR)
                dur = int(beat / 2 * .8 * SR)
                f = r * 4 * [1, 1.5, 2, 1.5][e % 4]
                for i in range(dur):
                    if start + i < n:
                        t = i / SR
                        out[start + i] += math.sin(2 * math.pi * f * t) * .07 * (1 - i / dur)
            # hats on every beat
            for bidx in range(4):
                start = b0 + int(bidx * beat * SR)
                for i in range(int(.03 * SR)):
                    if start + i < n:
                        out[start + i] += hat[i % len(hat)] * .12 * (1 - i / (.03 * SR))
        self.music = _sound(out)

    def _build_ambience(self, mixer):
        """Quiet environmental beds on reserved channels; not part of the music loop."""
        from data import AREAS

        count = len(AREAS)
        mixer.set_num_channels(mixer.get_num_channels() + count)
        mixer.set_reserved(count)
        for i, (low, upper, sway, hiss) in enumerate(((47,79,4,.28), (61,113,8,.12),
                                                      (39,149,3,.33), (53,91,6,.39))):
            rng = random.Random(560+i)
            knots = [rng.uniform(-1,1) for _ in range(256)]

            def sample(t, p):
                k = p * len(knots)
                f = k % 1
                f = f*f*(3-2*f)
                j = int(k)
                air = knots[j]*(1-f)+knots[(j+1)%len(knots)]*f
                pulse = .65+.35*math.sin(math.tau*sway*t)
                return pulse*(.30*math.sin(math.tau*low*t)+.09*math.sin(math.tau*upper*t)) + air*hiss

            channel = mixer.Channel(i)
            channel.set_volume(0)
            channel.play(_sound(_gen(2, sample)), loops=-1)
            channel.set_volume(0)
            self._ambience.append(channel)

    def update_ambience(self, x=None):
        from data import AREAS

        if not self._ambience:
            return
        gain = 0.0 if self.mute_sfx or x is None else self.vol_sfx * .085
        x = 0 if x is None else x
        weights = [1.0, 0.0, 0.0, 0.0]
        for i, (boundary, _) in enumerate(AREAS[1:]):
            f = max(0., min(1., (x-boundary+180)/360))
            f = f*f*(3-2*f)
            weights[i] -= f
            weights[i+1] += f
        levels = tuple(round(gain*w, 4) for w in weights)
        if levels != self._ambience_level:
            for channel, level in zip(self._ambience, levels):
                channel.set_volume(level)
            self._ambience_level = levels

    # ------------------------------------------------------------- control --
    def sfx(self, name):
        if not self.ok or self.mute_sfx:
            return
        s = self.sounds.get(name)
        if s is not None:
            s.set_volume(self.vol_sfx)
            s.play()

    def apply_volumes(self):
        if not self.ok:
            return
        if self.music_playing and self.music is not None:
            self.music.set_volume(0.0 if self.mute_music else self.vol_music * .8)

    def play_music(self, restart=False):
        if not self.ok or self.music is None:
            return
        if self.music.get_num_channels() == 0 or restart:
            self.music.stop()
            self.music.set_volume(0.0 if self.mute_music else self.vol_music * .8)
            self.music.play(-1)
            self.music_playing = True

    def stop_music(self):
        if self.ok and self.music is not None:
            self.music.stop()
            self.music_playing = False

    def test_sound(self):
        """Play a loud burst at full volume to verify the output device."""
        if not self.ok:
            return
        for name in ("boom", "roar"):
            s = self.sounds.get(name)
            if s is not None:
                s.set_volume(1.0)
                s.play()

    @staticmethod
    def device_name():
        """Name of the default output device, or None if unavailable."""
        try:
            from pycaw.pycaw import AudioUtilities
            return AudioUtilities.GetSpeakers().FriendlyName
        except Exception:
            return None
