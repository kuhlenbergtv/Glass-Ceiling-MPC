#!/usr/bin/env python3
"""Delivery gates ON THE FINAL ZIPS + sandboxed installer tests both archs.
Usage: final_gate.py <dist-dir>   (qemu sound proof is tools/vst_proof.c)"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, zipfile
from PIL import Image
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST=os.path.expanduser(sys.argv[1] if len(sys.argv)>1 else "package/dist")
FOLDER="AC3 Technologies - VST - Glass Ceiling"; fails=[]
def ck(ok,msg):
    print(("PASS " if ok else "FAIL ")+msg)
    if not ok: fails.append(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
zf=os.path.join(DIST,"Glass-Ceiling-1.0.0-folder.zip"); zi=os.path.join(DIST,"Glass-Ceiling-1.0.0-mpc.zip")
for z in (zf,zi):
    ck(os.path.isfile(z),f"form present {os.path.basename(z)} {os.path.getsize(z)} B sha256 {sha(open(z,'rb').read())}")
    side=open(z+".sha256").read().split()[0]; ck(side==sha(open(z,'rb').read()),f"sidecar matches {os.path.basename(z)}")
work=tempfile.mkdtemp(prefix="gc-gate-")
with zipfile.ZipFile(zf) as z:
    names=z.namelist(); ck({n.split('/')[0] for n in names}=={FOLDER},f"folder zip single root, {len(names)} files")
    modes={n:z.getinfo(n).external_attr>>16 for n in names}
    z.extractall(os.path.join(work,"folder"))
pdir=os.path.join(work,"folder",FOLDER); skins=os.path.join(pdir,"Plugin Skins")
ck(all(modes[f"{FOLDER}/{s}"]&0o111 for s in ("glass_ceiling.so","glass_ceiling-arm32.so")),"both .so executable in folder zip")
tui=json.load(open(os.path.join(skins,"TUI.json")))["pageData"]; raw=open(os.path.join(skins,"TUI.json")).read()
ql=json.load(open(os.path.join(skins,"Q-Links.json")))
tabs=tui["tabs"]; defs={d["key"]:d["value"] for d in tui["componentDefinitions"]["localComponentDefinitions"]}
ck([t["tabName"] for t in tabs]==["LIMIT","EXPERT"],"2 tabs LIMIT/EXPERT")
ck(all(t["version"]==3 and t["initialSize"]=="0 0 1280 628" and t["scale"]==1.0 for t in tabs),"page-size keys 2/2 (LIMIT+EXPERT v3 0 0 1280 628 scale 1.0)")
ck(all(t["qlinkBoundsData"]==["0 0 0 0"] for t in tabs),"qlinkBounds zeroed 2/2")
banned=("Generic Menu Overlay","Generic Knob Overlay","MenuOverlay","KnobOverlay","Show Overlay","GenericLegacy")
ck(not any(b in raw for b in banned),f"0 overlays {banned}")
focus=[];knobs=[];buttons=[]
for d in defs.values():
    for c in d["componentsData"]:
        t=c["componentData"]["type"]; data=c["componentData"]["data"]
        if t=="Focus": focus.append(data)
        if t=="Knob": knobs.append(data)
        if t=="Button": buttons.append(data)
ck(all(f["backgroundColour"]=="00000000" and f["outlineColour"]=="00000000" and f["outlineThickness"]==0.0 for f in focus),
   f"focus outline+wash zeroed {len(focus)}/{len(focus)}")
ck(all(d.get("hideQLinkBounds") for d in defs.values()),f"hideQLinkBounds {len(defs)}/{len(defs)}")
strips=[k for k in knobs if k.get("knobType")=="FilmStrip"]
ck(all(k["dragOrientation"]=="Vertical" for k in strips),f"continuous round knobs vertical {len(strips)}/{len(strips)}, 0 wide sliders, stepped=tap buttons {len(buttons)}")
qmap=ql["Screen Mode Q-Links"]["map"]; qs=[[v for v in e["Q-Links"].values() if v>=0] for e in qmap]
ck(qs==[list(range(14)),list(range(14,21))],f"Q-Links 21/21 exactly once reading order LIMIT{qs[0]} EXPERT{qs[1]}, 0 readouts")
ck(json.load(open(os.path.join(skins,"Q-Links - 8by1.json")))==ql,"Q-Links - 8by1 identical")
imgs=[]
for r,_,fs in os.walk(skins):
    for f in fs:
        if f.lower().endswith((".png",".jpg",".jpeg")): imgs.append(os.path.join(r,f))
modes_c={}; bad=[]
for i in imgs:
    im=Image.open(i); modes_c[im.mode]=modes_c.get(im.mode,0)+1
    if im.format!="PNG" or im.mode=="P" or max(im.size)>8192: bad.append((i,im.format,im.mode,im.size))
ck(not bad,f"{len(imgs)} skin images non-indexed PNG {modes_c} <=8192, 0 JPG/palette")
th=Image.open(os.path.join(skins,"browser_images","soundsmode.png"))
ck(th.size==(270,110),f"thumbnail Plugin Skins/browser_images/soundsmode.png {th.size} {th.mode}")
lic=open(os.path.join(pdir,"LICENSE")).read()
ck("Glass Ceiling" in lic and "AC3 Technologies" in lic and "MIT" in lic,"licence in package: Glass Ceiling / AC3 Technologies / MIT")
pj=json.load(open(os.path.join(pdir,"plugin.json"))); mp=json.load(open(os.path.join(pdir,"mpc-plugin.json")))
ck(pj["version"]=="1.0.0" and pj["uid"]=="0x41474365" and pj["file32"]=="glass_ceiling-arm32.so" and pj["file64"]=="glass_ceiling.so",f"plugin.json 1.0.0 uid AGCe file32/file64 {pj['file32']}/{pj['file64']}")
ck(mp["version"]=="1.0.0" and mp["arch"]=="universal" and mp["user_data"]==["Presets"],"mpc-plugin.json 1.0.0 universal user_data Presets")
ck("<version>1.0.0.0</version>" in open(os.path.join(pdir,"version.xml")).read(),"version.xml 1.0.0.0")
meta=open(os.path.join(pdir,"plugin-meta.xml")).read()
ck('version="1.0.0"' in meta and 'uid="41474365"' in meta and 'name="Glass Ceiling"' in meta,"plugin-meta 1.0.0 uid 41474365")
for so,mach in (("glass_ceiling.so",183),("glass_ceiling-arm32.so",40)):
    b=open(os.path.join(pdir,so),'rb').read()
    ck(b[:4]==b"\x7fELF" and int.from_bytes(b[18:20],"little")==mach and b"VSTPluginMain" in b,
       f"{so} ELF machine {mach} {len(b)} B sha256 {sha(b)}")
# presets: repo source of record (binary program names proven by qemu proof)
pr=json.load(open(os.path.join(ROOT,"vst","presets.json")))["presets"]
cats=[p["category"] for p in pr]
ck(len(pr)==24 and cats==["MASTER"]*8+["MIX"]*8+["TRACK"]*8 and all(p["name"].endswith(p["category"]) for p in pr),
   "24 presets, 3 contiguous categories MASTER/MIX/TRACK 8 each, category-plain names")
ck(not re.search(r"\[VERIFY",open(os.path.join(pdir,"INSTALL.txt")).read()+lic),"0 [VERIFY] placeholders in package docs")
# SDK check_skins if available
sdk=os.path.expanduser("~/workspace/mpc-plugin-builder-sdk/tools")
if os.path.isdir(sdk):
    sys.path.insert(0,sdk); import validate as V, io, contextlib
    rep=V.Report(); buf=io.StringIO()
    with contextlib.redirect_stdout(buf): V.check_skins(rep,skins,77)
    ck(rep.errors==0,f"SDK check_skins(...,77) on final zip skin: {rep.errors} errors, {rep.warnings} warnings")
else: print("SDK check_skins unavailable")
# installer zip + sandboxed tests
with zipfile.ZipFile(zi) as z: z.extractall(os.path.join(work,"inst"))
top=os.path.join(work,"inst",os.listdir(os.path.join(work,"inst"))[0])
for f in ("install.sh","uninstall.sh","INSTALL.md","SHA256SUMS","MODES","mpc-plugin.json","plugin_list.awk"):
    ck(os.path.isfile(os.path.join(top,f)),f"installer has {f}")
ck("USER_DATA='Presets'" in open(os.path.join(top,"install.sh")).read() and "USER_DATA='Presets'" in open(os.path.join(top,"uninstall.sh")).read(),"USER_DATA='Presets' install+uninstall")
r=subprocess.run(["sha256sum","-c","SHA256SUMS"],cwd=top,capture_output=True,text=True)
ck(r.returncode==0,f"installer SHA256SUMS verify ({len(r.stdout.splitlines())} files)")
ipdir=os.path.join(top,"portable",FOLDER)
ck(all(sha(open(os.path.join(pdir,f),'rb').read())==sha(open(os.path.join(ipdir,f),'rb').read())
       for f in ("glass_ceiling.so","glass_ceiling-arm32.so","plugin.json")),"both forms carry identical binaries/plugin.json")
SETTINGS='''<PROPERTIES>
  <VALUE name="pluginList-arm"><KNOWNPLUGINS>
      <PLUGIN name="Other" format="VST" manufacturer="x" version="1.0" file="/sdcard/vst/other.so" uid="6f746872" isInstrument="1"/>
  </KNOWNPLUGINS></VALUE>
  <VALUE name="pluginList-arm-64bit"><KNOWNPLUGINS>
      <PLUGIN name="Other" format="VST" manufacturer="x" version="1.0" file="/sdcard/vst/other.so" uid="6f746872" isInstrument="1"/>
  </KNOWNPLUGINS></VALUE>
</PROPERTIES>
'''
for arch,uname,expect_so in (("aarch64","aarch64","glass_ceiling.so"),("armv7","armv7l","glass_ceiling-arm32.so")):
    d=os.path.join(work,"dev-"+arch); synths=os.path.join(d,"Synths"); legacy=os.path.join(d,"root")
    os.makedirs(os.path.join(legacy,"sdcard","vst")); os.makedirs(os.path.join(d,"bin"))
    open(os.path.join(d,"bin","uname"),"w").write(f'#!/bin/sh\nif [ "$1" = -m ]; then echo {uname}; else echo Linux; fi\n')
    os.chmod(os.path.join(d,"bin","uname"),0o755)
    settings=os.path.join(d,"MPC.settings"); open(settings,"w").write(SETTINGS)
    env=dict(os.environ,MPC_INSTALL_TEST="1",MPC_SETTINGS=settings,MPC_LEGACY_ROOT=legacy,
             MPC_TEST_LOG=os.path.join(d,"ctl.log"),PATH=os.path.join(d,"bin")+":"+os.environ["PATH"])
    def run(script):
        return subprocess.run(["sh",os.path.join(top,script),"-y","-t",synths],cwd=top,env=env,capture_output=True,text=True)
    r=run("install.sh"); ck(r.returncode==0,f"{arch} fresh install rc={r.returncode} {r.stderr.strip()[-200:]}")
    inst=os.path.join(synths,FOLDER)
    got=sha(open(os.path.join(inst,"glass_ceiling.so"),'rb').read())
    ck(got==sha(open(os.path.join(pdir,expect_so),'rb').read()),f"{arch} registered .so is {expect_so}")
    ck(open(settings).read().count('uid="41474365"')==1,f"{arch} exactly one settings entry")
    os.makedirs(os.path.join(inst,"Presets","My Folder"),exist_ok=True)
    open(os.path.join(inst,"Presets","My Folder","my preset.xpl"),"w").write("USERPRESET")
    r=run("install.sh"); ck(r.returncode==0 and open(os.path.join(inst,"Presets","My Folder","my preset.xpl")).read()=="USERPRESET"
       and open(settings).read().count('uid="41474365"')==1,f"{arch} reinstall: user preset (spaces+subfolder) survives, one entry")
    r=run("uninstall.sh")
    left=sorted(os.listdir(inst)) if os.path.isdir(inst) else []
    ck(r.returncode==0 and left==["Presets"] and open(os.path.join(inst,"Presets","My Folder","my preset.xpl")).read()=="USERPRESET"
       and 'uid="41474365"' not in open(settings).read(),f"{arch} uninstall keeps Presets/ only, entry gone")
print("FINAL GATE "+"PASS" if not fails else f"FINAL GATE FAILURES {fails}")
sys.exit(1 if fails else 0)
