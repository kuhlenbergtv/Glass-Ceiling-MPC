# Glass Ceiling v1.0.1

Q-Link fix only. Sound, face, presets and latency are unchanged from v1.0.0.

- **The seven toggle Q-Links and Reset Meters now answer the encoder.**
  Freq Adapt, Bass Guard, True Peak, Gain Match, Delta, Bypass, Oversample
  and Reset Meters were declared as plain 0/1 values, so a host encoder
  that sends the read-back value plus a small delta (1/128, 0.01 or 0.05
  per click) re-snapped to the same state forever: 200 clicks never flipped
  a toggle, and Reset only fired at half travel or more. Touch always
  worked. They now carry the same whole-step nudge law the option and
  preset parameters already had: one encoder click flips a toggle in
  either direction, and one upward click fires Reset Meters (it stays
  momentary and reads back 0). Exact 0/1 sets — touch, automation,
  preset loads and saved-state restore — land exactly as before, and a
  same-value set never flips anything.
- Installer wording corrected: the install script header and INSTALL.md
  claimed files you added are kept generally. Only `Presets/` survives an
  upgrade or uninstall, as INSTALL.txt already said. Installer behaviour
  is unchanged; presets were already safe.
- Proof, measured on the final zip binaries under qemu, both
  architectures: audio bit-identical to shipped v1.0.0 in 28/28 renders
  (fresh default, six presets, noise/808/inter-sample sine at high gain,
  bypass, delta, all toggles off, adaptive with smoothing, 48 kHz,
  silence; pre/post parameters identical too); encoder law 2,522/2,522 checks
  per architecture, readback clicks and accumulating sweeps/spins (the
  same test fails 1,427 on v1.0.0); all 56 skin images,
  TUI and Q-Link maps byte-identical to v1.0.0. Final-zip gates: Q-Links
  21/21 exactly once, 0 readouts; 24 presets MASTER/MIX/TRACK 8/8/8
  contiguous; 0 generic overlays or Q-Link boxes; 56 non-indexed PNGs
  ≤8192 px; page-size keys 2/2; thumbnail 270x110; SDK check_skins 0
  errors, 0 warnings; sandboxed installer tests both architectures plus a
  copy-in merge, user presets surviving every reinstall.
- **No hardware load is claimed** — first Live III and Gen 1 loads, Gen 1
  CPU with oversampling, and meter/scope repaint feel are still owed. The
  encoder law is proven against the readback-plus-delta host behaviour at
  the desk; the feel on device is a hardware settler.

- Staged audit items (oversampling top end, true-peak overshoot, wet meters,
  delta clip, block latency, reset scope, taper, thumbnail zoom, 2px
  overlaps, etc.) are NOT claimed fixed in v1.0.1; they remain untouched.

Assets:

- `Glass-Ceiling-1.0.1-folder.zip` (copy-in, single folder
  `AC3 Technologies - VST - Glass Ceiling`) — 8,462,400 B
  sha256 `8788f7e690276e63eaaebe0702c4cbb7fe0c9e2f10e4f864c6f94ec57f46a231`
- `Glass-Ceiling-1.0.1-mpc.zip` (installer) — 8,481,279 B
  sha256 `3abe57e4babb15fc48d2ecca693c9080884b4e434179fd4565b0bfa6863ee7b5`

Each with a `.sha256` sidecar. Original DSP, artwork and presets. MIT,
AC3 Technologies.
