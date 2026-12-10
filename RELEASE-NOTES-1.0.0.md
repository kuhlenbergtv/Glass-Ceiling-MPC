# Glass Ceiling v1.0.0

First release. An original clean mastering limiter by AC3 Technologies for
MPC — universal Gen 1 + Gen 2, both install forms.

- Three peak-suppression methods (STEADY / ADAPTIVE / FAST) on a true
  lookahead law, smoothing 0–5 ms, transient (5–500 ms) + adaptive
  (20–2000 ms) release with amount, frequency-adaptive release, Bass Guard,
  4x true-peak detection with a final catcher, 4x oversampling, ceiling
  -12 to 0 dB, gain 0 to +18 dB, gain match, delta, clickless delay-matched
  bypass, sidechain link (slow envelopes only).
- 48-column gain-reduction scope plus LUFS (momentary / short / integrated
  gated), true peak, peak, loudness loss and a distortion warning meter
  (our own heuristic, not a laboratory measurement).
- Fixed lookahead in every mode: 6.8 ms, 300 samples at 44.1 kHz (326 at
  48 kHz), reported to the host.
- 24 presets in three contiguous categories: MASTER 8 (CLEAN MASTER to SAFE
  MASTER), MIX 8 (BUS CEILING MIX to PARALLEL SAFE MIX), TRACK 8 (808 TRACK
  to SAMPLE TRACK).
- Every settable control Q-Linked exactly once (21/21, zero on readouts),
  reading order, big knob scrolls the preset exactly one step per click.
  Final-zip gates: 0 overlays/boxes/focus wash, 56 non-indexed PNG skin
  images ≤8192 px, page-size keys 2/2, continuous knobs vertical (0 wide
  sliders), thumbnail 270x110, SDK check_skins(77) 0 errors 0 warnings,
  sandboxed installer tests both architectures (user preset survives
  reinstall and uninstall).
- Desk proof, measured only: worst pre-clamp peak/ceiling 1.000000 over 216
  runs at +18 dB into -1 dB; independent 8x true-peak meter — inter-sample
  sine +0.000 dB over ceiling with True Peak on, full-band noise + 808
  +0.059 dB with oversampling on (+0.302 dB off), no certification claimed;
  -23 dBFS 997 Hz reads LUFS -23.04 / -23.04 / -23.09; bypass exact, no-GR
  oversampling-off bit-clean; 808 burst distortion 4.90% guard off → 2.18%
  on at the same peak. Final-zip qemu renders, both architectures identical:
  gain +18 test signal peak 0.89127 (ceiling 0.89125), RMS 0.39451, 77
  params, 24 programs, initialDelay 300.
- Honest flags: release controls are linear in milliseconds (the host
  parameter route has no log taper), so typical pointers sit far left;
  integrated LUFS caps after one hour without reset; live numeric-text
  repaint, scope repaint feel and Gen 1 CPU with oversampling are device
  settlers. **No hardware load is claimed** — first Live III and Gen 1 loads
  are still owed.

Assets:

- `Glass-Ceiling-1.0.0-folder.zip` (copy-in, single folder
  `AC3 Technologies - VST - Glass Ceiling`) — 8,462,399 B
  sha256 `bec20e2ea841e3a83e750f85e1f494569274d4f151b62f1f17a45e26f156f922`
- `Glass-Ceiling-1.0.0-mpc.zip` (installer) — 8,481,240 B
  sha256 `2ed03f294784c86de4fd444063ad8c351980aff1e7e097008e5aa32693faab0b`

Each with a `.sha256` sidecar. Original DSP, artwork and presets. MIT,
AC3 Technologies.
