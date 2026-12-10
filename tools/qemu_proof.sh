#!/bin/bash
# Run tools/vst_proof.c through both device binaries under qemu-user
# (family method, see Ominous tools/ab.sh).
set -e
cd "$(dirname "$0")/.."
export PATH="$HOME/workspace/vt27-arm32/toolchain/crossbin:$PATH"
Q="$HOME/workspace/qemu-user/extracted/usr/bin"; OUT=vst/build/proof; mkdir -p $OUT
aarch64-linux-gnu-gcc -O2 -o $OUT/vst_proof.a64 tools/vst_proof.c -ldl -lm
arm-linux-gnueabihf-gcc -O2 -o $OUT/vst_proof.arm7 tools/vst_proof.c -ldl -lm
mkr(){ mkdir -p "$4/lib"; ln -sfn "$1/usr" "$4/usr"; ln -sfn "../usr/$2/lib/$3" "$4/lib/$3"; }
mkr "$HOME/workspace/qemu-user/sysroot-a64" aarch64-linux-gnu ld-linux-aarch64.so.1 $OUT/root-a64
mkr "$HOME/workspace/qemu-user/sysroot-arm7" arm-linux-gnueabihf ld-linux-armhf.so.3 $OUT/root-arm7
echo "== aarch64 qemu =="
$Q/qemu-aarch64-static -L $OUT/root-a64 -E LD_LIBRARY_PATH=/usr/aarch64-linux-gnu/lib $OUT/vst_proof.a64 $PWD/vst/build/aarch64/glass_ceiling.so
echo "== armv7 qemu =="
$Q/qemu-arm-static -L $OUT/root-arm7 -E LD_LIBRARY_PATH=/usr/arm-linux-gnueabihf/lib $OUT/vst_proof.arm7 $PWD/vst/build/armv7/glass_ceiling-arm32.so
