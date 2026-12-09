"""Run from the repository root with python -m eval.run_learner_benchmark."""
import json
from pathlib import Path

from syllabusguard.learner_models import ConceptBaseRate, ConstrainedBKT, PooledBKT, PFA, evaluate
from syllabusguard.schemas import ResponseEvent

ROOT = Path(__file__).parent
REPORTS = ROOT / "reports"


def main():
    data = json.loads((ROOT/"datasets/synthetic_learner_logs.json").read_text(encoding="utf-8"))
    splits = {"train": [], "test": []}
    for row in data["events"]:
        splits[row.pop("split")].append(ResponseEvent(**row))
    results = {}
    models = {"Concept Base Rate": ConceptBaseRate(), "Pooled BKT": PooledBKT(),
              "EM-BKT": ConstrainedBKT(), "PFA": PFA()}
    for name, model in models.items():
        results[name] = evaluate(model, splits["train"], splits["test"])
    report = dict(provenance=data["provenance"], seed=data["seed"], models=results,
                  learner_counts={s:len({e.learner_id for e in rows}) for s,rows in splits.items()},
                  event_counts={s:len(rows) for s,rows in splits.items()},
                  fitted_emissions={c:{"guess":float(p.emissions[0]),"slip":float(1-p.emissions[1])}
                                    for c,p in models["EM-BKT"].params.items()})
    REPORTS.mkdir(exist_ok=True)
    (REPORTS/"learner_benchmark.json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    lines = ["# Held-out next-response evaluation", "", data["provenance"], "",
             f'{report["learner_counts"]} learners. Scored {len(splits["test"])} predictions before feedback.',
             "Held-out learner intercepts start at zero. The simulator uses a BKT-like learning mechanism.",
             "", "| Model | Log-loss | Brier | ECE |", "|---|---:|---:|---:|"]
    for name,m in results.items():
        lines.append(f'| {name} | {m["log_loss"]:.4f} | {m["brier"]:.4f} | {m["ece"]:.4f} |')
    lines.extend(["", "![Held-out calibration by model](learner_calibration.svg)"])
    (REPORTS/"learner_benchmark.md").write_text("\n".join(lines)+"\n", encoding="utf-8")
    # Deterministic portable reliability plot; axes are shared across all models.
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    with plt.rc_context({"svg.hashsalt":"syllabusguard"}):
        fig, axes = plt.subplots(2,2,figsize=(7,6),sharex=True,sharey=True,layout="constrained")
        for ax,(name,m) in zip(axes.flat, results.items()):
            populated = [b for b in m["calibration_bins"] if b["n"]]
            ax.plot([0,1],[0,1],"--", color="0.7")
            ax.plot([b["predicted"] for b in populated], [b["observed"] for b in populated], "o-")
            ax.set(title=name,xlim=(0,1),ylim=(0,1))
        fig.supxlabel("Mean predicted probability")
        fig.supylabel("Fraction correct")
        fig.savefig(REPORTS/"learner_calibration.svg", metadata={"Date":None})
        plt.close(fig)
    print("\n".join(lines[7:-2]))


if __name__ == "__main__":
    main()
