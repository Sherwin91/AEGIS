"""Operator-side packaging and read-only verification of a standalone distribution."""
import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "MANIFEST.json"
SIGNATURE = "MANIFEST.sig"


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def inventory(bundle):
    result = {}
    for file in sorted(bundle.rglob("*")):
        if file.is_symlink():
            raise ValueError("Unexpected symbolic link in distribution")
        relative = file.relative_to(bundle).as_posix()
        if file.is_file() and relative not in {MANIFEST, SIGNATURE}:
            result[relative] = digest(file)
    return result


def verify(bundle, public_key=None):
    if public_key:
        subprocess.run(["openssl","pkeyutl","-verify","-pubin","-rawin","-inkey",str(public_key),
                        "-in",str(bundle/MANIFEST),"-sigfile",str(bundle/SIGNATURE)],check=True)
    expected = json.loads((bundle/MANIFEST).read_text())["files"]
    actual = inventory(bundle)
    changed = sorted(k for k in expected.keys() | actual.keys() if expected.get(k)!=actual.get(k))
    if changed:
        raise ValueError("Integrity mismatch: " + ", ".join(changed))
    print("Verified",len(actual),"files")


def stage(bundle, key):
    files = (ROOT/"release/files.txt").read_text().splitlines()
    dist = ROOT/"frontend/dist"
    if not (dist/"index.html").is_file():
        raise ValueError("Build the frontend before staging")
    files += [p.relative_to(ROOT).as_posix() for p in dist.rglob("*") if p.is_file()]
    bundle.mkdir(parents=True, exist_ok=False)
    for name in files:
        source = ROOT/name
        if source.resolve() != source or not source.is_relative_to(ROOT) or ".." in Path(name).parts:
            raise ValueError("Invalid release input")
        target = bundle/name
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,target)
    manifest = {"version":(ROOT/"VERSION").read_text().strip(),"algorithm":"sha256","files":inventory(bundle)}
    (bundle/MANIFEST).write_text(json.dumps(manifest,indent=2)+"\n")
    if key:
        if key.resolve().is_relative_to(ROOT) or key.resolve().is_relative_to(bundle):
            raise ValueError("Keep signing keys outside source and release trees")
        subprocess.run(["openssl","pkeyutl","-sign","-rawin","-inkey",str(key),
                        "-in",str(bundle/MANIFEST),"-out",str(bundle/SIGNATURE)],check=True)
    verify(bundle)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",choices=["stage","verify"])
    parser.add_argument("bundle",type=Path)
    parser.add_argument("--key",type=Path,help="Signing key for stage, trusted public key for verify")
    args = parser.parse_args()
    if args.command=="stage":
        stage(args.bundle.resolve(),args.key)
    else:
        verify(args.bundle.resolve(),args.key)
