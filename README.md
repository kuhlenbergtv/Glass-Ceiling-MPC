# Glass Ceiling

**A clean mastering limiter for MPC, by AC3 Technologies.**

![Glass Ceiling LIMIT page, program 01 CLEAN MASTER at its true defaults](docs/face.png)

![Glass Ceiling EXPERT page](docs/expert.png)

Glass Ceiling is the clean ceiling at the end of the chain: no box tone, no
saturation stage, nothing added when it is not reducing. Push the gain, set
the ceiling, and pick how peaks are caught.

## What it does

- **Three peak-suppression methods** — STEADY (lowest distortion, all-round),
  ADAPTIVE (snappy on transients, slower under bass), FAST (dense and
  aggressive, near-clipping without a waveshaper). A true lookahead law: the
  ceiling is met exactly at the peak at any smoothing.
- **Smoothing** (0–5 ms) — with Gain, the control that matters most. More
  smoothing, less distortion, softer feel.
- **Two releases** — a Transient release (5–500 ms) and a slower
  program-dependent Adaptive release (20–2000 ms) with its own Amount, so
  long releases do not punish the mix. Both controls are linear in
  milliseconds (the host parameter route has no log taper), so their pointers
  sit far left at typical settings; the glass seats always show the exact value.
- **Freq Adapt** — longer release for low frequencies, shorter for high
  transients. Detector only; the gain path stays broadband, so the spectrum
  is untouched.
- **Bass Guard** — a smooth fast gain rider that takes over sub-bass limiting
  so an 808 is ridden down instead of chopped. Range (40–250 Hz) and
  Fast/Slow mode on the Expert page.
- **True Peak** (4x detection with a final catcher) and **Oversample**
  (4x gain application), **Ceiling** from -12 to 0 dB, **Gain** 0 to +18 dB,
  **Gain Match** for honest A/B, **Delta** to hear what was removed, and a
  clickless, delay-matched **Bypass**.
- **Link** gangs the slow envelopes only; peak suppression stays unlinked per
  channel, so width survives.
- **Metering on the MPC itself** — 48-column gain-reduction scope (6/12/24 dB),
  total / adaptive / bass-guard reduction, K-weighted LUFS (momentary, short,
  integrated gated), true peak, peak, loudness loss and a distortion warning.
  The distortion meter is our own heuristic warning light (high-frequency
  energy of the removed signal relative to output), not a laboratory
  measurement, and true-peak handling is BS.1770-style, not a certification
  claim: measured with an independent 8x meter, an inter-sample-peak sine
  holds at +0.000 dB over ceiling with True Peak on, while full-band noise
  plus 808 leaves +0.059 dB with oversampling on (+0.302 dB off). Integrated
  LUFS stops accumulating after one hour without a meter reset.
- **Fixed lookahead**, the same in every mode, so timing does not move when
  toggles change: 6.8 ms, 300 samples at 44.1 kHz (326 at 48 kHz), reported
  to the host.

Desk proof (engine tests + wrapper renders on both architectures): worst
pre-clamp peak/ceiling 1.000000 over 216 runs (3 methods x true peak x
oversampling x smoothing 0/1/5 ms x six signal classes at +18 dB into -1 dB);
-23 dBFS 997 Hz stereo reads LUFS -23.04 momentary / -23.04 short / -23.09
integrated; bypass is the delayed dry signal exactly, and with no reduction
and oversampling off the path is bit-clean; an 808 burst's distortion measures
4.90% with Bass Guard off and 2.18% on, at the same peak. No hardware load is
claimed in v1.0.1: first Live III and Gen 1 loads, Gen 1 CPU with
oversampling, scope repaint feel and live numeric-text repaint are still to
be settled on device.

## Library

24 presets in three contiguous categories, 8 each:

- **MASTER** — CLEAN MASTER, LOUD MASTER, STREAMING MASTER, CLUB MASTER,
  ACOUSTIC MASTER, BALLAD BASS MASTER, ROCK MASTER, SAFE MASTER
- **MIX** — BUS CEILING MIX, DENSE MIX, TRAP MIX, POP MIX, DYNAMIC MIX,
  BRIGHT MIX, DARK MIX, PARALLEL SAFE MIX
- **TRACK** — 808 TRACK, KICK TRACK, SNARE TRACK, VOCAL TRACK, BASS TRACK,
  SYNTH TRACK, DRUMS TRACK, SAMPLE TRACK

Every preset carries the whole state with a sane gain; there are no preset
locks.

## Controls

Two pages, LIMIT and EXPERT. Every settable control is on a Q-Link exactly
once (21/21, zero spent on meters or the scope), in reading order; the big
knob scrolls the preset exactly one step per click. Stepped controls are tap
radios/toggles; continuous knobs drag vertically. Since v1.0.1 the seven
toggle Q-Links and Reset Meters answer an encoder turn as well as touch
(in v1.0.0 a readback-plus-delta encoder could never move them); the sound,
face and presets are unchanged.

## Install

Universal package: Gen 1 (32-bit ARM) and Gen 2 (aarch64) in one folder, each
machine loading its matching build. Both install forms ship in every release:
the copy-in folder zip and the installer zip. See `INSTALL.txt`.
Reinstalling keeps your presets in the plugin folder's `Presets/`.

## Build

`./build.sh universal` (Rust engine + Open MPC wrapper), `./build.sh test`
for the DSP proof, `python3 skin/build_skin.py` for the face,
`python3 package/package.py` for both install forms.

## Licence

Glass Ceiling by AC3 Technologies, MIT. See `LICENSE`. Original DSP, artwork
and presets.
