"""Inventory the locked application, browser tooling and optional platform dependencies."""
import json
from pathlib import Path
from importlib.metadata import metadata

root=Path(__file__).resolve().parents[1]
components=[]
for line in (root/"backend/requirements.txt").read_text().splitlines():
    name, version=line.split("==")
    meta=metadata(name)
    components.append(dict(ecosystem="PyPI",name=name,version=version,
                           license=meta.get("License-Expression") or meta.get("License") or "See installed metadata"))
lock=json.loads((root/"frontend/package-lock.json").read_text())
for key,pkg in lock["packages"].items():
    if key:
        components.append(dict(ecosystem="npm",name=key.split("node_modules/")[-1],version=pkg["version"],
                               license=pkg.get("license","See package distribution"),integrity=pkg.get("integrity")))
print(json.dumps({"application":"AEGIS","version":(root/"VERSION").read_text().strip(),"components":components},indent=2))
