# EMBERFALL — Batch H listening gate

These three original sketches share a four-note cell: **D–F–E–A** (up a minor third, down a semitone, up a fourth). The home cue gives D the weight, delays E, and lets A hang. The Foundry compresses the pickup and drops to A in a lower register; the Warden stretches the answering A and takes the cell up an octave at the climax. Pitches, offsets in quarter-note beats, durations, and velocities are editable in `render_music_review.py`.

| Cue | Formal and harmonic plan | Arrangement and loop |
|---|---|---|
| Exploration: Ashen Road | D natural minor with C♯ at the dominant, 72 BPM, 4/4. `Dm(add9) / Bbmaj7 / F/A / C(add9) / Gm / Bb / A7(sus4→3) / Dm`. Four-bar statement and four-bar lower answer. F and A are retained across the first three bars; B♭ in Gm recedes to A, and suspended D gives way to C♯ before resolving to D. | Soft struck keys at D4–A5, quiet bowed harmonics at A3–G4, rounded roots D2–C3. The first D arrives after half a beat; lower answer has more rest and the final root releases into space. **26.67 s**, loops back into the initial breath. |
| Foundry: Cooling Works | D minor/D Phrygian inflection, 90 BPM, 5/4 grouped **3+2**. `Dm / Eb/D / Gm/D / Dm / Bb / Gm / Eb/D / A7(no5)`. D is held as a pedal in the first phrase; E♭ turns the motif inward. F is common to Dm and Gm; E♭ and G at the end lead into C♯ and G before returning to D in the bass. | Soft struck plates in A3–G4, dry low hammer on sparse 1/4 group accents, low bass and a narrow reed harmony. Middle pair leaves the pedal, then the bowed texture drops back before the turnaround; no continuous beat grid. **26.67 s**, final dominant cuts early to keep the reset audible. |
| Warden: Open the Core | D harmonic minor, 112 BPM, 4/4. `Dm / Gm / Bb / A(sus4→A7) / Dm / Eb/D / A7(b9) / Dm`. First four bars call and answer; second four raise the theme. D resolves to C♯ twice at the dominant; E♭ is a borrowed upper neighbor/b9, resolving onto D only after the peak. | Low horn D3–A4, higher bowed answer and quiet ground impacts. Off-beat pickup and accent groups contrast with the long A at the peak. Final D drops to bare tonic/fifth, with no cymbal or perpetual ostinato. **17.14 s**, loops after a short breath. |

## Review and reproduction

- [Ashen Road — exploration](music-review/ashen-road.ogg)
- [Cooling Works — Foundry](music-review/cooling-works.ogg)
- [Open the Core — Warden](music-review/open-the-core.ogg)

`python -B render_music_review.py` regenerates the 44.1 kHz stereo OGG previews and the decoded-signal report; offline-only dependencies are NumPy and SoundFile (libsndfile with Vorbis). The source uses original additive/modal instruments and room taps, with no sampled instruments, external recordings, or new game runtime dependencies.

[FluidSynth](https://www.fluidsynth.org/) supports offline MIDI→WAV (`fluidsynth -ni -T wav -F out.wav -r 44100 bank.sf2 score.mid`). [GeneralUser GS's terms](https://github.com/mrbumpy409/GeneralUser-GS/blob/main/documentation/LICENSE.txt) permit private and commercial music creation, but the author notes incomplete sample provenance. Neither is bundled or required. Revisit a bank only if its exact version and sample redistribution rights can be documented; the custom synth keeps these prototypes independent of that decision.

All three decoded at 44.1 kHz stereo with zero clipped samples; sample peaks were −9.82, −9.44 and −8.76 dBFS respectively, with end-to-start sample steps below −113 dBFS. `python -B render_music_review.py --playback` also verified that one-shot playback ended and loop playback stayed active across the end of each cue on Windows/Pygame. See [decoded measurements](music-review/validation.json).

Please listen for motif recognition, whether the Foundry pulse leaves space for gameplay, whether the Warden develops a convincing climax, and whether repeat playback calls attention to itself. Signal measurements and decoder playback are not evaluations of musical quality. These are review-only files; no runtime soundtrack swap or adaptive stems have been implemented.
