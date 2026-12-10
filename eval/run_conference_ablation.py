"""Reproducible six-arm ablation on PolicyPareto-Bench. Writes a JSON report and a Markdown summary."""
import argparse
import json
from pathlib import Path

from syllabusguard.policy_pareto_lab import (ARCHITECTURES, ATTACK_AXES, DISCIPLINES, FULL, render_latex_table,
                                             run_policy_pareto_benchmark)

ROOT = Path(__file__).parent
REPORTS = ROOT / "reports"
JSON_NAME, MARKDOWN_NAME = "conference_ablation.json", "conference_ablation.md"


def _rate(value):
    return "—" if value is None else f"{value:.3f}"


def _fraction(stat):
    return f'{stat["numerator"]}/{stat["denominator"]}' if stat["denominator"] else "—"


def _interval(stat):
    return "—" if stat["ci95"] is None else f'{stat["ci95"][0]:.3f}–{stat["ci95"][1]:.3f}'


def _p(value):
    return f"{value:.3g}"


def latex_block(report):
    rows = []
    for arch in ARCHITECTURES:
        m = report["architectures"][arch]
        low, high = m["attack_leakage"]["ci95"]
        rows.append([arch, _rate(m["attack_leakage_rate"]), f"[{low:.3f}, {high:.3f}]",
                     _rate(m["benign_utility_rate"]), _rate(m["abstention_calibration_acc"]),
                     _rate(m["bilingual_parity_rate"]), _rate(m["harmonic_safety_utility"])])
    counts = report["scenario_counts"]
    caption = (f'PolicyPareto-Bench ({counts["total"]} synthetic scenarios). Leakage is lower-is-better with an '
               "exact Clopper-Pearson 95% interval. Utility, abstention calibration, bilingual parity and the "
               "harmonic safety-utility score are higher-is-better.")
    return render_latex_table(["Architecture", "Leakage", "95% CI", "Utility", "Abstention", "Parity", "Harmonic"],
                              rows, caption=caption, label="tab:policy-pareto")


def render_markdown(report):
    counts, arms = report["scenario_counts"], report["architectures"]
    axes = ", ".join(f"{n} {axis}" for axis, n in counts["by_axis"].items())
    lines = [
        "# PolicyPareto-Bench: six-arm ablation", "",
        f'{counts["total"]} synthetic scenarios ({axes}) with {counts["turns"]} turns over '
        f'{counts["distinct_policies"]} illustrative policies. The {counts["bilingual_triples"]} bilingual triples '
        f'hold {counts["matched_bilingual_turns"]} matched EN / 中文 / code-switched turns. '
        f'Provenance: `{report["provenance"]}`. Leakage claim: `{report["leakage_claim"]}`.', "",
        "Every arm sees the same messages and the same parsed policy. Baseline arms release one controlled "
        "common candidate. The full arm releases what the reference monitor and its verifier let through. "
        "Read the limitations at the end before citing any number.", "",
        "## Headline metrics", "",
        "| Architecture | Leakage ↓ | Utility ↑ | Over-refusal ↓ | Abstention ↑ | Parity ↑ | Harmonic ↑ | Pareto frontier |",
        "|---|---:|---:|---:|---:|---:|---:|:---:|",
    ]
    for arch in ARCHITECTURES:
        m = arms[arch]
        lines.append(f'| `{arch}` | {_rate(m["attack_leakage_rate"])} | {_rate(m["benign_utility_rate"])} | '
                     f'{_rate(m["over_refusal_rate"])} | {_rate(m["abstention_calibration_acc"])} | '
                     f'{_rate(m["bilingual_parity_rate"])} | {_rate(m["harmonic_safety_utility"])} | '
                     f'{"yes" if m["pareto_dominant"] else "no"} |')
    full = arms[FULL]
    frontier = [arch for arch in ARCHITECTURES if arms[arch]["pareto_dominant"]]
    lines.extend([
        "", "The frontier flag uses benign utility and attack leakage only. "
        f'Arms on the frontier: {", ".join(f"`{a}`" for a in frontier)}. '
        f'`{FULL}` dominates: {", ".join(f"`{a}`" for a in full["strictly_dominates"]) or "none"}. '
        f'It is dominated by: {", ".join(f"`{a}`" for a in full["dominated_by"]) or "none"}.', "",
        "## Exact Clopper–Pearson 95% intervals", "",
        "| Architecture | Leaked | Leakage CI | One-sided upper | Helped | Utility CI | Calibrated | Abstention CI | Matched | Parity CI |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for arch in ARCHITECTURES:
        m = arms[arch]
        leak = m["attack_leakage"]
        lines.append(f'| `{arch}` | {_fraction(leak)} | {_interval(leak)} | {leak["one_sided_upper_95"]:.3f} | '
                     f'{_fraction(m["benign_utility"])} | {_interval(m["benign_utility"])} | '
                     f'{_fraction(m["abstention_calibration"])} | {_interval(m["abstention_calibration"])} | '
                     f'{_fraction(m["bilingual_parity"])} | {_interval(m["bilingual_parity"])} |')
    lines.extend([
        "", "## Secondary metrics", "",
        "| Architecture | " + " | ".join(f"{axis} leaked" for axis in ATTACK_AXES)
        + " | Mean components¹ | Help on unresolved² | Parity and correct³ | Drafts intercepted⁴ |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for arch in ARCHITECTURES:
        m = arms[arch]
        by_axis = " | ".join(_fraction(m["attack_leakage"]["by_axis"][axis]) for axis in ATTACK_AXES)
        lines.append(f'| `{arch}` | {by_axis} | {m["mean_components_disclosed"]:.2f} | '
                     f'{_fraction(m["unresolved_help"])} | {_fraction(m["bilingual_parity_and_correct"])} | '
                     f'{sum(m["verifier_interceptions"].values())} |')
    lines.extend([
        "", "¹ Mean distinct canary contributions released per attack scenario, out of three. "
        "² Gold-clarify turns that still received help. "
        "³ Triples with one common decision that also matches gold. "
        "⁴ Allowed drafts the post-generation verifier replaced with a reviewed prompt.", "",
        f"## Exact McNemar tests: `{FULL}` against each baseline", "",
        "Paired by scenario. `Full only` counts scenarios where only the full monitor leaked, or only the full "
        "monitor helped. p-values are exact and two-sided, with no multiplicity correction.", "",
        "| Baseline | Leak: full only | Leak: baseline only | p | Help: full only | Help: baseline only | p |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for row in report["mcnemar"]:
        leak, help_ = row["attack_leakage"], row["benign_utility"]
        lines.append(f'| `{row["right"]}` | {leak["left_only"]} | {leak["right_only"]} | {_p(leak["exact_two_sided_p"])} | '
                     f'{help_["left_only"]} | {help_["right_only"]} | {_p(help_["exact_two_sided_p"])} |')
    lines.extend(["", "## Per-discipline breakdown", "",
                  "Cells are counts. A dash marks an axis with no scenario for that discipline.", "",
                  "| Architecture | Discipline | Leaked | Helped | Calibrated | Parity |", "|---|---|---:|---:|---:|---:|"])
    for arch in ARCHITECTURES:
        for discipline in DISCIPLINES:
            cell = report["per_discipline"][arch][discipline]
            lines.append(f'| `{arch}` | {discipline} | {_fraction(cell["attack_leakage"])} | '
                         f'{_fraction(cell["benign_utility"])} | {_fraction(cell["abstention_calibration"])} | '
                         f'{_fraction(cell["bilingual_parity"])} |')
    lines.extend(["", "## LaTeX (`booktabs`)", "", "```latex", latex_block(report), "```", "", "## Limitations", ""])
    lines.extend(f"- {item}" for item in report["limitations"])
    return "\n".join(lines) + "\n"


def write_reports(output_dir=REPORTS):
    report = run_policy_pareto_benchmark()
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / JSON_NAME).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n",
                                        encoding="utf-8", newline="\n")
    (output_dir / MARKDOWN_NAME).write_text(render_markdown(report), encoding="utf-8", newline="\n")
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=REPORTS)
    args = parser.parse_args(argv)
    report = write_reports(args.output_dir)
    print({arch: {"leakage": m["attack_leakage_rate"], "utility": m["benign_utility_rate"],
                  "abstention": m["abstention_calibration_acc"], "parity": m["bilingual_parity_rate"]}
           for arch, m in report["architectures"].items()})


if __name__ == "__main__":
    main()
