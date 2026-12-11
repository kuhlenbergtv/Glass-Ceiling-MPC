#!/usr/bin/env python3
"""Glass Ceiling v1.0.1 universal packager.

Family route, matching PQ-1A / Ominous (NOT the SDK shape): Rust engine +
mpc-vst-plugins wrapper, packaged with the family tools/release.py, then
  1. universalised the shipped EQ4/Ominous way (file32+file64, arch
     "universal", installer picks the binary by uname -m), and
  2. USER_DATA corrected the PQ-1A v1.2.7 / EQ4 v1.2.1 way (stock release.py
     still ships the old loop: earlier install wins whole, legacy shared
     /sdcard/vst/Presets merged -- both wrong here).

Produces BOTH install forms + .sha256 sidecars:
  Glass-Ceiling-1.0.1-mpc.zip     installer (install.sh, SHA256SUMS, ...)
  Glass-Ceiling-1.0.1-folder.zip  copy-in, single plugin folder at zip root

Defaults package this repo (skin/ + vst/build binaries). Does NOT upload,
release, or send anything.
"""
import argparse, hashlib, json, os, re, shutil, stat, struct, subprocess, sys, tempfile, zipfile

VERSION = "1.0.1"
NAME = "Glass Ceiling"
FOLDER = "AC3 Technologies - VST - Glass Ceiling"
MPC_VST = os.environ.get("MPC_VST", os.path.expanduser("~/workspace/open-mpc-restored/mpc-vst-plugins"))
ABOUT = ("Glass Ceiling by AC3 Technologies - an original clean mastering limiter: "
         "three peak-suppression methods, smoothing, transient + adaptive release, "
         "bass guard, true peak, loudness metering and gain-reduction scope, "
         "24 presets, universal Gen 1 + Gen 2 MPC")
BANNED = ("Generic Menu Overlay", "Generic Knob Overlay", "Show Overlay")

def die(m): raise SystemExit("PACKAGE GATE FAIL: " + m)

def png_info(path):
    d = open(path, "rb").read(33)
    if d[:8] != b"\x89PNG\r\n\x1a\n" or d[12:16] != b"IHDR": return None
    w, h = struct.unpack(">II", d[16:24]); depth, colour = d[24], d[25]
    return w, h, depth, colour  # colour 3 = palette/indexed

def find_skin(skin):
    skin = os.path.expanduser(skin)
    for cand in (os.path.join(skin, FOLDER), skin):
        if os.path.isdir(os.path.join(cand, "Plugin Skins")): return cand, os.path.join(cand, "Plugin Skins")
    if os.path.isfile(os.path.join(skin, "TUI.json")): return None, skin
    die(f"no Plugin Skins/ or TUI.json under {skin}")

def skin_gates(skins):
    thumb = os.path.join(skins, "browser_images", "soundsmode.png")
    if not os.path.isfile(thumb): die("missing Plugin Skins/browser_images/soundsmode.png")
    info = png_info(thumb)
    if not info or info[:2] != (270, 110) or info[3] == 3: die(f"thumbnail must be 270x110 non-palette PNG, got {info}")
    imgs = []
    for root, _, files in os.walk(skins):
        for f in files:
            p = os.path.join(root, f); rel = os.path.relpath(p, skins)
            if f.lower().endswith((".jpg", ".jpeg")): die(f"JPG skin image {rel}")
            if f.lower().endswith(".png"):
                i = png_info(p)
                if not i or i[3] == 3: die(f"skin image not non-indexed PNG: {rel} {i}")
                if i[0] > 8192 or i[1] > 8192: die(f"skin image over 8192: {rel} {i}")
                imgs.append((rel, i))
            if f.lower().endswith(".json"):
                t = open(p, errors="replace").read()
                for b in BANNED:
                    if b in t: die(f"{b} in {rel}")
                for m in re.finditer(r'"?uiversion"?\s*[:=]\s*"?([0-9.]+)', t):
                    v = tuple(int(x) for x in m.group(1).split(".") if x != "")
                    if (v + (0, 0, 0, 0))[:4] > (0, 1, 0, 0): die(f"uiversion {m.group(1)} in {rel} > 0.1.0.0")
    if not os.path.isfile(os.path.join(skins, "TUI.json")): die("missing TUI.json")
    print(f"skin gates: thumbnail 270x110, {len(imgs)} non-indexed PNGs <=8192, 0 banned overlays")
    return imgs

def walk(root):
    for r, ds, fs in os.walk(root):
        ds.sort()
        for f in sorted(fs): yield os.path.join(r, f)

def rezip(root, arc_prefix, zpath):
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in walk(root):
            arc = os.path.join(arc_prefix, os.path.relpath(p, root)) if arc_prefix else os.path.relpath(p, root)
            info = zipfile.ZipInfo(arc, date_time=(2026, 12, 10, 0, 0, 0))
            info.create_system = 3; info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (stat.S_IFREG | (0o755 if os.stat(p).st_mode & stat.S_IXUSR else 0o644)) << 16
            with open(p, "rb") as f: z.writestr(info, f.read())

def swap(text, old, new, where):
    if text.count(old) != 1: die(f"{where}: expected exactly 1 anchor, found {text.count(old)}: {old[:80]!r}")
    return text.replace(old, new)

# Stock release.py user-data loop (verified 2026-12-10, open-mpc-restored).
OLD_USER_LOOP = '''for d in $USER_DATA; do
    if [ -e "$NEW/$d" ]; then          # an earlier install of this layout: its files win over the shipped ones
        rm -rf "$STAGE/$d"; mkdir -p "$(dirname "$STAGE/$d")"; cp -a "$NEW/$d" "$STAGE/$d"
    elif [ $LEGACY = 1 ] && [ -d "$OLDROOT/$d" ]; then   # the old layout: merged over what the package ships
        mkdir -p "$STAGE/$d"; cp -a "$OLDROOT/$d/." "$STAGE/$d/"; MIGRATED="$MIGRATED $d"
    fi
done
'''
# PQ-1A v1.2.7 correction, generalised: shipped Presets/ may not exist.
NEW_USER_LOOP = '''for d in $USER_DATA; do
    # this plugin's own folder only: the legacy /sdcard/vst layout may share its
    # Presets/ with other plugins, so it is never claimed, merged or deleted here.
    if [ -d "$NEW/$d" ]; then
        mkdir -p "$STAGE/$d"; cp -a "$NEW/$d/." "$STAGE/$d/"
        if [ -d "portable/$SKIN/$d" ]; then cp -a "portable/$SKIN/$d/." "$STAGE/$d/"; fi
    fi
done
if [ -f "$STAGE/Presets/0000-Default.xpl" ]; then   # a shipped copy laid back above still carries the placeholder
    sed "s|%payload-path%|$SYNTHS_SED|g" "$STAGE/Presets/0000-Default.xpl" > "$STAGE/Presets/0000-Default.xpl.new" &&
        mv "$STAGE/Presets/0000-Default.xpl.new" "$STAGE/Presets/0000-Default.xpl"
fi
'''

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skin", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skin"))
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))), help="engine tree (vst/vst.json, LICENSE)")
    ap.add_argument("--uid", default="AGCe", help="MUST match vst/vst.json; collision-checked at prep")
    ap.add_argument("--so64", default="vst/build/aarch64/glass_ceiling.so")
    ap.add_argument("--so32", default="vst/build/armv7/glass_ceiling-arm32.so")
    ap.add_argument("--id", default="glass-ceiling")
    ap.add_argument("-o", "--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "dist"))
    a = ap.parse_args()
    repo = os.path.expanduser(a.repo)
    so64 = os.path.join(repo, a.so64); so32 = os.path.join(repo, a.so32)
    so64n, so32n = os.path.basename(so64), os.path.basename(so32)
    for p in (so64, so32):
        if not os.path.isfile(p): die(f"missing binary {p} (build universal first)")
    uid_hex = "%08x" % int.from_bytes(a.uid.encode(), "big")
    folder_src, skins = find_skin(a.skin)
    skin_gates(skins)
    licence = open(os.path.join(repo, "LICENSE")).read()
    if NAME not in licence or "AC3 Technologies" not in licence: die("licence identity")

    work = tempfile.mkdtemp(prefix="glass-ceiling-pkg-")
    try:
        stage = os.path.join(work, FOLDER); os.makedirs(stage)
        shutil.copytree(skins, os.path.join(stage, "Plugin Skins"))
        if folder_src and os.path.isdir(os.path.join(folder_src, "Presets")):
            shutil.copytree(os.path.join(folder_src, "Presets"), os.path.join(stage, "Presets"))
        open(os.path.join(stage, "version.xml"), "w").write(
            "<?xml version='1.0' encoding='utf-8'?>\n<plugincontent version=\"1.0\">\n"
            f"\t<identifier>AC3 Technologies.vst.{a.id}</identifier>\n"
            f"\t<version>{VERSION}.0</version>\n</plugincontent>\n")
        shutil.copy2(os.path.join(repo, "LICENSE"), os.path.join(stage, "LICENSE"))
        shutil.copy2(os.path.join(repo, "INSTALL.txt"), os.path.join(stage, "INSTALL.txt"))

        subprocess.run([sys.executable, os.path.join(MPC_VST, "tools/gen_vst.py"),
                        os.path.join(repo, "vst/vst.json")], cwd=repo, check=True, capture_output=True)
        entry = open(os.path.join(repo, "vst/build/pluginlist-entry.xml")).read()
        entry = re.sub(r'version="[^"]*"', f'version="{VERSION}"', entry, count=1)
        assert f'name="{NAME}"' in entry and f'uid="{uid_hex}"' in entry.lower(), entry
        entry_path = os.path.join(work, "entry.xml"); open(entry_path, "w").write(entry)
        dist0 = os.path.join(work, "dist0")
        subprocess.run([sys.executable, os.path.join(MPC_VST, "tools/release.py"),
                        "--so", so64, "--skin", stage, "--entry", entry_path,
                        "--version", VERSION, "--about", ABOUT, "--id", a.id,
                        "--repo", "kuhlenbergtv/Glass-Ceiling-MPC", "--license", "MIT",
                        "--user-data", "Presets", "-o", dist0], check=True)
        z0 = os.path.join(dist0, os.listdir(dist0)[0])
        root = os.path.join(work, "pkg")
        with zipfile.ZipFile(z0) as z: z.extractall(root)
        top = os.listdir(root)[0]; root = os.path.join(root, top)
        pdir = os.path.join(root, "portable", FOLDER)
        shutil.copy2(so32, os.path.join(pdir, so32n))
        for _so in (so64n, so32n): os.chmod(os.path.join(pdir, _so), 0o755)

        pj = json.load(open(os.path.join(pdir, "plugin.json")))
        pj["file32"] = so32n; pj["file64"] = so64n
        json.dump(pj, open(os.path.join(pdir, "plugin.json"), "w"), indent=2)
        for mp in (os.path.join(root, "mpc-plugin.json"), os.path.join(pdir, "mpc-plugin.json")):
            m = json.load(open(mp)); m["arch"] = "universal"
            assert m.get("user_data") == ["Presets"], (mp, m.get("user_data"))
            json.dump(m, open(mp, "w"), indent=2)

        ip = os.path.join(root, "install.sh"); s = open(ip).read()
        # 1. universal installer (shipped EQ4/Ominous pattern)
        s = swap(s, 'case "$PKG_ARCH" in aarch64) LISTKEY=pluginList-arm-64bit ;; *) LISTKEY=pluginList-arm ;; esac',
            'if [ "$PKG_ARCH" = universal ]; then case "$(uname -m)" in aarch64) DEV_ARCH=aarch64 ;; armv7*) DEV_ARCH=armv7 ;; *) DEV_ARCH=aarch64 ;; esac\n'
            'else DEV_ARCH=$PKG_ARCH; fi\n'
            'case "$DEV_ARCH" in aarch64) LISTKEY=pluginList-arm-64bit ;; *) LISTKEY=pluginList-arm ;; esac', "install.sh arch")
        s = swap(s, 'case "$PKG_ARCH:$(uname -m)" in', 'case "$DEV_ARCH:$(uname -m)" in', "install.sh arch check")
        s = s.replace('die "this build is for $PKG_ARCH devices', 'die "this build is for $DEV_ARCH devices')
        anchor = 'cp -a "portable/$SKIN" "$STAGE"\n'
        s = swap(s, anchor, anchor +
            f'if [ -f "$STAGE/{so32n}" ]; then  # universal: the registered .so is this device\'s build\n'
            f'    if [ "$DEV_ARCH" = armv7 ]; then mv "$STAGE/{so32n}" "$STAGE/$SO"; else rm -f "$STAGE/{so32n}"; fi\nfi\n', "install.sh so pick")
        # 2. user presets (PQ-1A v1.2.7 correction)
        assert "USER_DATA='Presets'" in s, "install.sh USER_DATA not Presets"
        s = swap(s, OLD_USER_LOOP, NEW_USER_LOOP, "install.sh user-data loop")
        # 3. paper truth (v1.0.1): only Presets/ survives an upgrade/uninstall;
        #    the stock header claimed user-added files generally are kept.
        s = swap(s, "Files the user added inside the folder are kept across upgrades.",
                 "Only Presets/ (USER_DATA) is kept across upgrades; other files the user added inside the folder are not kept.",
                 "install.sh header wording")
        open(ip, "w", newline="\n").write(s); os.chmod(ip, 0o755)
        un = open(os.path.join(root, "uninstall.sh")).read()
        assert "USER_DATA='Presets'" in un, "uninstall.sh USER_DATA not Presets"

        md = os.path.join(root, "INSTALL.md"); t = open(md).read()
        t2 = re.sub(r"- A Gen2 MPC OS standalone device[^\n]*\n[^\n]*-mpc-armv7\.zip[^\n]*\n",
                   "- An MPC OS standalone device, Gen 1 (32-bit ARM) or Gen 2 (aarch64): this is a universal package, "
                   "one folder serving both, and the installer picks this device's build.\n", t)
        assert t2 != t, "INSTALL.md Gen2-only line not found"; t = t2
        t = t.replace("  Tested on an MPC Live III. Installing plugins this way is unofficial: back up first, use at your own risk.",
                      "  Installing plugins this way is unofficial: back up first, use at your own risk.")
        t = re.sub(r", and moves them there from the old `/sdcard/vst` location if you had installed the plugin that way\.", ".", t)
        t = t.replace("## Install by hand\n", "## Install by hand\n\n(Gen 1 uses the `pluginList-arm` list key below instead of `pluginList-arm-64bit`, and the registered .so must be the arm32 build; the scripted installer handles both.)\n", 1)
        t = t.replace("An older install of this plugin (the previous layout, with the `.so` in `/sdcard/vst`) is replaced, not duplicated.\n", "")
        # paper truth (v1.0.1): only Presets/ survives (sandbox-proven in the
        # v1.0.0 audit); the stock text claimed user files generally are kept.
        t = swap(t, "Running it again upgrades in place, keeping your own files.",
                 "Running it again upgrades in place, keeping your presets in the plugin folder's `Presets/`. Files you added elsewhere in the plugin folder are not kept.",
                 "INSTALL.md upgrade wording")
        t = swap(t, "Files you added yourself are kept.",
                 "Only `Presets/` is kept; files you added elsewhere in the plugin folder are removed.",
                 "INSTALL.md uninstall wording")
        assert "Tested on an MPC Live III" not in t and "-mpc-armv7.zip" not in t
        open(md, "w").write(t)
        modes = [f"x\t{os.path.relpath(p, pdir)}" for p in walk(pdir) if os.stat(p).st_mode & stat.S_IXUSR]
        open(os.path.join(root, "MODES"), "w", newline="\n").write("\n".join(modes) + ("\n" if modes else ""))
        sums = [f"{hashlib.sha256(open(p,'rb').read()).hexdigest()}  {os.path.relpath(p, root)}"
                for p in walk(root) if os.path.basename(p) != "SHA256SUMS"]
        open(os.path.join(root, "SHA256SUMS"), "w").write("\n".join(sums) + "\n")

        os.makedirs(a.out, exist_ok=True)
        tag = "Glass-Ceiling-" + VERSION
        z_inst = os.path.join(a.out, tag + "-mpc.zip"); z_fold = os.path.join(a.out, tag + "-folder.zip")
        rezip(root, top, z_inst); rezip(pdir, FOLDER, z_fold)
        for z in (z_inst, z_fold):
            h = hashlib.sha256(open(z, "rb").read()).hexdigest()
            open(z + ".sha256", "w").write(f"{h}  {os.path.basename(z)}\n")
            print(f"{z} ({os.path.getsize(z)} B) sha256 {h}")
        with zipfile.ZipFile(z_fold) as z:  # verify inside the final package
            names = z.namelist()
            assert {n.split('/')[0] for n in names} == {FOLDER}, "folder zip root"
            for need in (so64n, so32n, "plugin.json", "plugin-meta.xml", "version.xml",
                         "LICENSE", "Plugin Skins/browser_images/soundsmode.png"):
                assert f"{FOLDER}/{need}" in names, need
            lic = z.read(f"{FOLDER}/LICENSE").decode()
            assert NAME in lic and "AC3 Technologies" in lic
            assert f"<version>{VERSION}.0</version>" in z.read(f"{FOLDER}/version.xml").decode()
            pj = json.loads(z.read(f"{FOLDER}/plugin.json"))
            assert pj["version"] == VERSION and pj["file32"] == so32n and pj["file64"] == so64n
            assert pj["uid"].lower().replace("0x", "") == uid_hex, pj["uid"]
            print(f"folder zip verified: {len(names)} files, single root {FOLDER!r}")
        print("NEXT: full delivery-gate audit on final zips (Q-Links 21/21, categories, "
              "page-size keys, drag axes) + sandboxed installer tests both archs. Not shipped.")
    finally:
        shutil.rmtree(work, ignore_errors=True)

if __name__ == "__main__": main()
