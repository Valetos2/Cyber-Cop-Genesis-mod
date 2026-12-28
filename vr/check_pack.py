#!/usr/bin/env python3
"""Check a private VR 0.1 pack and, optionally, its two signed ARM64 exports."""
import argparse
import base64
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import zipfile

EXPECTED = "d413294d36dc4ee7f2c1892bbbf23af3f8d9b6769d5c01e30b62e4ea7b7f7acb"


def decode(text):
    return base64.b64decode(text, validate=True)


def check_pack(raw):
    assert sha256(raw).hexdigest() == EXPECTED
    obj = json.loads(raw)
    pics = obj["sprites"]
    assert obj["version"] == 1 and len(obj["levels"]) == 32 and len(pics) == 28
    for w, h, encoded in pics:
        pixels = decode(encoded)
        assert w in (32, 64) and 0 < h <= 128 and len(pixels) == w*h
        assert min(pixels) == 0 and 0 < max(pixels) <= 15
    props = actors = stops = demos = 0
    for number, stage in enumerate(obj["levels"]):
        grid = decode(stage["grid"])
        sky = decode(stage["sky"])
        assert len(grid) == 4000 and len(stage["palette"]) == 23
        if number in (6, 22):
            assert len(sky) == 4000 and set(sky) == {0, 1}
            for n, t in enumerate(grid):
                assert t != 0x9a or sky[n]
                assert t not in (0x81, 0x84, 0xc4) or not sky[n]
        else:
            assert not sky
        assert len(stage["demo"]) == int(number in (23, 24, 25))
        occupied = set()
        for x, z, pic, lift in stage["props"] + stage["actors"] + stage["demo"]:
            n = int(z)*80+int(x)
            assert 0 < x < 80 and 0 < z < 50 and grid[n] != 0x81
            assert 0 <= pic < len(pics) and 0 <= lift <= 128-pics[pic][1]
            occupied.add(n)
        assert len(stage["stops"]) == 7
        for x, z, angle in stage["stops"]:
            n = int(z)*80+int(x)
            assert grid[n] in (0, 0x82) and n not in occupied
            assert x % 1 == z % 1 == .5 and angle in (0, 90, 180, 270)
        props += len(stage["props"])
        actors += len(stage["actors"])
        stops += len(stage["stops"])
        demos += len(stage["demo"])
    assert (props, actors, stops, demos) == (2378, 85, 224, 3)
    print("Validated 32 floors, 224 stops, 2378 props, 85 actors and 3 tour previews")


def check_apk(filename, family, raw):
    subprocess.run(["apksigner", "verify", str(filename)], check=True)
    subprocess.run(["zipalign", "-c", "4", str(filename)], check=True)
    xml = subprocess.check_output(
        ["aapt", "dump", "xmltree", str(filename), "AndroidManifest.xml"], text=True)
    assert 'package="org.valetos2.ccvr.' + family + '"' in xml
    assert "android.hardware.vr.headtracking" in xml
    assert "com.oculus.permission.EYE_TRACKING" not in xml
    assert "android.permission.INTERNET" not in xml
    assert ("pvr.app.type" in xml) == (family == "pico")
    assert ("com.oculus.intent.category.VR" in xml) == (family == "quest")
    with zipfile.ZipFile(filename) as apk:
        assert apk.testzip() is None
        assert apk.read("assets/world.ccvr") == raw
        assert b"--xr_mode_openxr" in apk.read("assets/_cl_")
        for lib in ("godot_android", "openxr_loader", "godotopenxrvendors"):
            assert f"lib/arm64-v8a/lib{lib}.so" in apk.namelist()
        for component in ("world.gdc", "hall.gdc", "navigator.gdc", "hall.gdshader",
                          "world.tscn.remap", "openxr_action_map.tres.remap"):
            assert len(apk.read("assets/"+component)) > 0
        assert not any(n.lower().endswith((".keystore", ".srm", ".gen", ".rom", ".md"))
                       or n.endswith("export_presets.cfg") or (n.endswith(".bin") and apk.getinfo(n).file_size == 0x400000) for n in apk.namelist())
    print(family, "verified", sha256(filename.read_bytes()).hexdigest())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so validation is enabled")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pack", type=Path)
    parser.add_argument("--pico", type=Path)
    parser.add_argument("--quest", type=Path)
    args = parser.parse_args()
    payload = args.pack.read_bytes()
    check_pack(payload)
    for name in ("pico", "quest"):
        path = getattr(args, name)
        if path:
            check_apk(path, name, payload)
