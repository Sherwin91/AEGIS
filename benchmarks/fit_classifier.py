"""Print advisory class counts learned from the retired development corpus only."""
import json
from pathlib import Path
from backend.app.classifier import FEATURES
from backend.app.session import Session


def fit():
    counts={k:{"total":0,"counts":dict.fromkeys(FEATURES,0)} for k in ("positive","negative")}
    for line in (Path(__file__).resolve().parents[1]/"evaluation/heldout.jsonl").read_text().splitlines():
        row=json.loads(line)
        s=Session(consent="active")
        for turn in row["turns"]:
            s.process(s.turn+1,turn["speaker"],turn["text"],set())
        group=counts["positive" if row["expected_alert"] else "negative"]
        group["total"]+=1
        for key in FEATURES:
            group["counts"][key]+=key in s.evidence and s.evidence[key]["verification"]=="rule_matched"
    return counts


if __name__=="__main__":
    print(json.dumps(fit(),indent=2))
