"""Optional offline Bernoulli naive Bayes on verified categories only."""
import json
import math
import os
from pathlib import Path

from .detection import BY_CATEGORY

FEATURES = tuple(sorted(BY_CATEGORY))


def load_model():
    if os.getenv("AEGIS_CLASSIFIER") != "enabled":
        return None, "Disabled"
    try:
        raw = Path(__file__).with_name("classifier_counts.json").read_bytes()
        if len(raw) > 4096:
            raise ValueError
        model = json.loads(raw)
        if set(model) != {"positive","negative"}:
            raise ValueError
        for group in model.values():
            n = group["total"]
            if type(n) is not int or not 1 <= n <= 100000:
                raise ValueError
            if set(group["counts"]) != set(FEATURES) or any(
                type(v) is not int or not 0 <= v <= n for v in group["counts"].values()
            ):
                raise ValueError
        return model, "Offline advisory"
    except (OSError, KeyError, ValueError, TypeError, AttributeError):
        return None, "Unavailable"


MODEL, STATUS = load_model()


def estimate(categories, model):
    scores = {}
    for label, group in model.items():
        n = group["total"]
        score = math.log(n)
        for category in FEATURES:
            p = (group["counts"][category]+1)/(n+2)
            score += math.log(p if category in categories else 1-p)
        scores[label] = score
    return round(1/(1+math.exp(scores["negative"]-scores["positive"])),4)
