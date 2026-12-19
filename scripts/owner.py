"""Host-only policy validation and diagnostics. Reads no browser identities or incidents."""
import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from backend.app.policy import validate_configuration

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation",choices=("diagnostics","apply-policy"))
    parser.add_argument("--file",type=Path)
    args = parser.parse_args()
    target = ROOT/"backend/app/config.json"
    if os.getuid() != target.stat().st_uid:
        parser.error("Run as the operating-system owner of the policy")
    if args.operation == "diagnostics":
        validate_configuration(json.loads(target.read_text()))
        print(json.dumps({"version":(ROOT/"VERSION").read_text().strip(),"policy":"valid","interface":"host-only"}))
        return
    if not args.file or args.file.stat().st_size > 8192:
        parser.error("Supply a policy file of at most 8192 bytes")
    config=json.loads(args.file.read_text())
    validate_configuration(config)
    with NamedTemporaryFile(mode="w",dir=target.parent,delete=False) as new:
        json.dump(config,new,indent=2)
        new.write("\n")
        new.flush()
        os.fsync(new.fileno())
    os.replace(new.name,target)
    print("Policy saved. Restart the backend and revalidate the release.")


if __name__=="__main__":
    main()
