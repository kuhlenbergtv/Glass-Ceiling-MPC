#!/bin/bash
# Build Glass Ceiling for MPC (Gen2 + Gen1 universal, fleet Rust route).
#   ./build.sh            host engine + host .so
#   ./build.sh test       cargo test (DSP proof, numbers with --nocapture)
#   ./build.sh device     aarch64 glass_ceiling.so
#   ./build.sh device32   armv7 glass_ceiling-arm32.so
#   ./build.sh universal  both
# Toolchain: shared fleet Rust (masterplan-clone/rust/env.sh, stable,
# offline) + workspace sysroot cross gcc (glibc <= 2.39), same as the
# Ominous/PQ-1A trees. Skin is built by the skin leg (custom_skin).
set -e
cd "$(dirname "$0")"
export MPC_VST="${MPC_VST:-$HOME/workspace/open-mpc-restored/mpc-vst-plugins}"
WRAP=$MPC_VST/wrapper
export PATH="${ARM32_CROSSBIN:-$HOME/workspace/vt27-arm32/toolchain/crossbin}:$PATH"
source ~/workspace/masterplan-clone/rust/env.sh
export RUSTUP_TOOLCHAIN=stable

link() { # gcc out staticlib
  mkdir -p "$(dirname "$2")"
  "$1" -O2 -Wall -Wextra -Wno-unused-parameter -fPIC -shared \
    -fvisibility=hidden -std=gnu11 -Ivst/src -Ivst/build -I"$WRAP" \
    vst/src/glass_ceiling_engine.c "$WRAP/vst2_wrap.c" \
    "$3" -lm -lpthread -ldl -Wl,--no-undefined -o "$2"
}
checks() {
  readelf -sW "$1" | grep -q VSTPluginMain || { echo "FAIL: no VSTPluginMain"; exit 1; }
  echo "exported: $(readelf --dyn-syms -W "$1" | grep -E ' GLOBAL .* [0-9]+ [A-Za-z]' | grep -v UND | awk '{print $8}' | tr '\n' ' ')"
  echo "highest glibc: $(readelf -V "$1" | grep -oE 'GLIBC_[0-9.]+' | sort -Vu | tail -1)"
  file "$1"; sha256sum "$1"; ls -l "$1"
}
params_h() { python3 "$MPC_VST/tools/gen_vst.py" vst/vst.json --params-h; }

case "${1:-host}" in
  test) cargo test --release --offline -p glass-ceiling-engine -- --nocapture ;;
  host)
    cargo build --release --offline -p glass-ceiling-engine
    mkdir -p vst/native && cp target/release/libglass_ceiling_engine.a vst/native/
    params_h
    link gcc vst/build/host/glass_ceiling.so vst/native/libglass_ceiling_engine.a
    checks vst/build/host/glass_ceiling.so ;;
  device)
    cargo build --release --offline -p glass-ceiling-engine --target aarch64-unknown-linux-gnu
    mkdir -p vst/native && cp target/aarch64-unknown-linux-gnu/release/libglass_ceiling_engine.a vst/native/
    params_h
    link aarch64-linux-gnu-gcc vst/build/aarch64/glass_ceiling.so vst/native/libglass_ceiling_engine.a
    aarch64-linux-gnu-strip vst/build/aarch64/glass_ceiling.so
    checks vst/build/aarch64/glass_ceiling.so ;;
  device32)
    cargo build --release --offline -p glass-ceiling-engine --target armv7-unknown-linux-gnueabihf
    mkdir -p vst/native && cp target/armv7-unknown-linux-gnueabihf/release/libglass_ceiling_engine.a vst/native/lib_armv7.a
    params_h
    link arm-linux-gnueabihf-gcc vst/build/armv7/glass_ceiling-arm32.so vst/native/lib_armv7.a
    arm-linux-gnueabihf-strip vst/build/armv7/glass_ceiling-arm32.so
    checks vst/build/armv7/glass_ceiling-arm32.so ;;
  universal) "$0" device; "$0" device32 ;;
  *) echo "usage: $0 [host|test|device|device32|universal]"; exit 2 ;;
esac
