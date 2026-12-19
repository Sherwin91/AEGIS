"""Inventory the locked application, browser tooling and optional platform dependencies."""
import json
from pathlib import Path
from importlib.metadata import metadata

root=Path(__file__).resolve().parents[1]
components=[]
optional_licenses = {
    "joblib": "BSD-3-Clause",
    "numpy": "BSD-3-Clause",
    "scikit-learn": "BSD-3-Clause",
    "scipy": "BSD-3-Clause",
    "threadpoolctl": "BSD-3-Clause",
}
for lock,scope in (("backend/requirements.txt","application"),
                   ("backend/requirements-ml.txt","optional_ml")):
    for line in (root/lock).read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        name, version=line.split("==")
        if scope == "optional_ml":
            license_value=optional_licenses[name]
        else:
            meta=metadata(name)
            license_value=meta.get("License-Expression") or meta.get("License") or "See installed metadata"
        components.append(dict(ecosystem="PyPI",name=name,version=version,scope=scope,
                               license=license_value))
lock=json.loads((root/"frontend/package-lock.json").read_text())
for key,pkg in lock["packages"].items():
    if key:
        components.append(dict(ecosystem="npm",name=key.split("node_modules/")[-1],version=pkg["version"],
                               license=pkg.get("license","See package distribution"),integrity=pkg.get("integrity")))
print(json.dumps({"application":"AEGIS","version":(root/"VERSION").read_text().strip(),"components":components},indent=2))
