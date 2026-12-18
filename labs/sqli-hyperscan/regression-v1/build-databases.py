#!/usr/bin/env python3
"""Build deterministic teaching HDBs offline with the independent C++ libhs tool."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parent
TOOL = ROOT / "tools" / "compile-hdb.cpp"


def load_manifest(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    entries = data.get("pattern_ids")
    if data.get("mode") != "regex" or not isinstance(entries, list) or not entries:
        raise ValueError(f"not a non-empty regex manifest: {path}")
    if data.get("flags") != ["CASELESS", "DOTALL"]:
        raise ValueError(f"unexpected flags in {path}")
    patterns = []
    for expected, item in enumerate(entries):
        if item.get("id") != expected or not isinstance(item.get("pattern"), str):
            raise ValueError(f"pattern IDs must be contiguous and ordered from zero: {path}")
        patterns.append(item["pattern"])
    return data, patterns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default=os.environ.get("CXX", "c++"))
    args = ap.parse_args()
    v1, patterns_v1 = load_manifest(ROOT / "pattern-manifest.json")
    v2, patterns_v2 = load_manifest(ROOT / "pattern-manifest-v2.json")
    if patterns_v2[:len(patterns_v1)] != patterns_v1 or len(patterns_v2) != len(patterns_v1) + 1:
        raise ValueError("v2 must preserve every v1 expression and append exactly one expression")

    pkg = subprocess.run(["pkg-config", "--cflags", "--libs", "libhs"],
                         check=True, text=True, capture_output=True)
    flags = shlex.split(pkg.stdout)
    with tempfile.TemporaryDirectory(prefix="dcssf-hs-compiler-") as temporary:
        executable = Path(temporary) / "compile-hdb"
        subprocess.run([args.cxx, "-std=c++17", "-O2", str(TOOL), "-o", str(executable), *flags], check=True)
        outputs = [("teaching.hdb", patterns_v1), ("teaching-v2.hdb", patterns_v2)]
        for name, patterns in outputs:
            destination = ROOT / name
            subprocess.run([str(executable), str(destination), *patterns], check=True)
            digest = hashlib.sha256(destination.read_bytes()).hexdigest()
            print(f"SHA256 {name} {digest}")
    print(f"HYPERSCAN_VERSION {subprocess.check_output(['pkg-config', '--modversion', 'libhs'], text=True).strip()}")
    print(f"V1_PROFILE {v1['profile_id']} patterns={len(patterns_v1)}")
    print(f"V2_PROFILE {v2['profile_id']} patterns={len(patterns_v2)}")


if __name__ == "__main__":
    main()
