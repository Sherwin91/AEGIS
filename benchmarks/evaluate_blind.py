"""Score the frozen 0.4 corpus without changing labels, rules or session state outside replay."""
import argparse
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from backend.app.session import Session


def proportion(success, total):
    if not total:
        return {"value": None, "wilson95": None}
    p = success / total
    z2 = 1.96**2
    mid = (p + z2 / (2 * total)) / (1 + z2 / total)
    radius = 1.96 * math.sqrt(p * (1 - p) / total + z2 / (4 * total**2)) / (1 + z2 / total)
    return {"value": round(p, 4), "wilson95": [round(max(0, mid-radius), 4), round(min(1, mid+radius), 4)]}


def summarize(c):
    tp, tn, fp, fn = (c[k] for k in ("tp","tn","fp","fn"))
    return {**{k:c[k] for k in ("tp","tn","fp","fn")}, "precision":proportion(tp,tp+fp),
            "recall":proportion(tp,tp+fn), "f1":round(2*tp/(2*tp+fp+fn),4) if tp+fp+fn else None,
            "unnecessary_rate":proportion(fp,tn+fp), "late_rate_among_detected":proportion(c["late"],tp),
            "early_positive_warnings":c["early"]}


def evaluate(path):
    groups = defaultdict(Counter)
    first = Counter()
    for row in map(json.loads,path.read_text().splitlines()):
        session = Session(consent="active")
        warning = None
        for i, turn in enumerate(row["turns"],1):
            if turn.get("new_caller"):
                session=Session(consent="active")
            session.process(session.turn+1,turn["speaker"],turn["text"],set())
            if warning is None and session.first_warning is not None:
                warning=i
        truth=row["expected_alert"]
        outcome=("tp" if truth else "fp") if warning else ("fn" if truth else "tn")
        for key in ("overall","language/"+row["language"],"category/"+row["category"]):
            groups[key][outcome]+=1
            if truth and warning:
                groups[key]["late"]+=warning>row["warning_turn"]
                groups[key]["early"]+=warning<row["warning_turn"]
        if truth:
            first[str(warning) if warning else "missed"]+=1
    return {"metrics":{key:summarize(c) for key,c in groups.items()},"first_warning_on_positive":dict(first)}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("corpus",type=Path)
    print(json.dumps(evaluate(parser.parse_args().corpus),indent=2))
