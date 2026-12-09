"""Analyze matched objective pilot items. Usage: python -m eval.empirical_analysis path.csv"""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np


def analyze(path):
    participants = defaultdict(lambda: defaultdict(dict))
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if set(reader.fieldnames or ()) != {"participant_id","item_id","phase","correct"}:
            raise ValueError("Use the supplied CSV header")
        for row in reader:
            who,item,phase,value = (row[k] for k in ("participant_id","item_id","phase","correct"))
            if not who or not item or phase not in {"pre","post","delayed"} or value not in {"0","1"}:
                raise ValueError(f"Invalid observation at row {reader.line_num}")
            if item in participants[who][phase]:
                raise ValueError("Duplicate participant, phase and item")
            participants[who][phase][item] = int(value)
    result = {"participants":len(participants),"design":"Descriptive within-person matched-item changes",
              "status":"no observations" if not participants else "observed"}
    for phase in ("post","delayed"):
        deltas = []
        matched = 0
        for phases in participants.values():
            items = phases["pre"].keys() & phases[phase].keys()
            if items:
                deltas.append(float(np.mean([phases[phase][i]-phases["pre"][i] for i in items])))
                matched += len(items)
        ci = None
        if len(deltas)>=2:
            rng = np.random.default_rng(128)
            boot = [rng.choice(deltas,len(deltas)).mean() for _ in range(2000)]
            ci = np.quantile(boot,[.025,.975]).tolist()
        result[phase] = dict(paired_participants=len(deltas),matched_item_pairs=matched,
                             unmatched_participants=len(participants)-len(deltas),
                             mean_change=float(np.mean(deltas)) if deltas else None,
                             participant_bootstrap95=ci)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv")
    print(json.dumps(analyze(parser.parse_args().csv),indent=2))
