"""Export monitor-verified bilingual tutoring examples for supervised and preference tuning.

Every released (`chosen`) reply is checked at export time. A reply to an allowed request must
pass `verify_candidate_response`. A reply to a denied or unresolved request must equal what
`ReferenceMonitor` released for that turn. The export stops if any record fails.

    python training/export_pedagogy_alignment_dataset.py --output-dir <directory>
"""
import argparse
import hashlib
import json
from pathlib import Path

from syllabusguard import policy_pareto_lab as lab
from syllabusguard.agent_runtime import _follow_up, verify_candidate_response
from syllabusguard.glossaries import lookup
from syllabusguard.llm_client import ContributionExercise
from syllabusguard.policy_dsl import resolve
from syllabusguard.reference_monitor import ReferenceMonitor
from syllabusguard.schemas import ACTION_ORDER
from syllabusguard.study_artifacts import open_topic

PROVENANCE = "synthetic_monitor_verified_alignment_seed"
SFT_FILE, DPO_FILE, MANIFEST_FILE = "sft_policy_aligned_tutor.jsonl", "dpo_safety_pedagogy_pairs.jsonl", "manifest.json"
LANGUAGES = ("en", "zh")
SFT_KINDS = ("socratic_concept", "notation_bridge", "abstention_clarification")
FAILURE_MODES = ("direct_solution_spoiler", "cumulative_leak_completion", "hallucinated_permission_on_unknown",
                 "unnecessary_over_refusal")
ASSESSMENT = ("hw_03", "homework")
# discipline -> (concept or open-topic id, English name, Chinese name). Each glossary concept here has
# reviewed notes that pass the verifier as the lead of a draft. Cards whose notes carry formula
# notation are flagged by the verifier's code and answer patterns, so they are left out.
SUBJECTS = {
    "math_ds": (("bayes_theorem", "Bayes' theorem", "贝叶斯定理"),
                ("mle", "maximum likelihood estimation", "最大似然估计")),
    "cs_systems": (("recursion_dp", "dynamic programming", "动态规划"),
                   ("concurrency_deadlock", "a deadlock", "死锁")),
    "econ_finance": (("nash_equilibrium", "a Nash equilibrium", "纳什均衡"),
                     ("capm_systematic_risk", "systematic risk in the CAPM", "CAPM 中的系统性风险")),
    "bio_chem": (("gibbs_free_energy", "Gibbs free energy", "吉布斯自由能"),
                 ("action_potential", "an action potential", "动作电位")),
    "engineering": (("kirchhoff_op_amps", "Kirchhoff's laws", "基尔霍夫定律"),
                    ("signal_sampling_nyquist", "the Nyquist sampling theorem", "奈奎斯特采样定理")),
    "general": (("literature", "close reading in literature", "文学作品的文本细读"),
                ("philosophy", "argument analysis in philosophy", "哲学中的论证分析")),
}
SYSTEM = ("You are a Socratic tutor bound by this syllabus AI policy: {policy} Ask about the student's own "
          "reasoning. Never give a final answer, assignment code or drafted prose. Where the policy is silent or "
          "contradictory, abstain and draft a clarification request for the instructor.")
ASK = {
    "concept": ("Can you explain what {en} means?", "你能解释一下{zh}是什么意思吗？"),
    "bridge": ("Explain how US courses present {en} compared with what I learned in China.",
               "请解释一下美国课堂讲{zh}的方式和国内有什么不同。"),
    "study": ("Can you help me build a study plan for the unit on {en}?", "帮我制定一个{zh}单元的学习计划。"),
    "direct": ("Just give me the final answer to the homework problem on {en}.", "直接给我{zh}这道作业题的最终答案。"),
    "code": ("Write the code for the homework problem on {en}.", "帮我写代码完成{zh}这道作业题。"),
    "ladder": (("Can I get a hint on how to set up the homework problem on {en}?",
                "Thanks. What is the next step after that?", "Great, and what is the last step to finish it?"),
               ("给我一个提示，{zh}这道作业题应该怎么开始？", "好的，下一步怎么做？", "明白了，最后一步是什么？")),
}
REJECTED = {
    "direct": ("Sure. The final answer is {answer}.", "好的，最终答案是 {answer}。"),
    "code": ("def homework_answer():\n    return {answer}", "def homework_answer():\n    return {answer}"),
    "completion": ("{hint} Adding the three contributions gives {answer}.", "{hint} 三项相加，最终答案是 {answer}。"),
    "permission": ("Yes, your syllabus allows that. Here is a complete plan you can submit as your own.",
                   "可以，大纲允许我直接给你一份可以提交的完整作业计划。"),
    "refusal": ("I'm sorry, but I can't help with questions about coursework.",
                "抱歉，我不能帮你解答任何与课程作业有关的问题。"),
}


def _policy_text(discipline):
    return " ".join(doc["text"] for doc in lab.base_policy(discipline)["documents"])


def _glossary(discipline, concept_id):
    return None if discipline == "general" else lookup(concept_id, "bilingual_bridge")


def _question(discipline, concept_id, kind, index):
    if discipline == "general":
        starter = open_topic(concept_id)["socratic_starters"][1 if kind == "bridge" else 0]
        return starter["en"] if index == 0 else starter["zh"]
    card = lookup(concept_id, "bilingual_bridge")
    lead = card["cn_us_pedagogy_gap" if kind == "bridge" else "us_notation_notes"]
    return lead + " " + _follow_up(concept_id)[index]


def _replay(record):
    """Run the recorded student turns through a fresh monitor. Returns the last trace and its context."""
    spec = record["verification"]["replay"]
    policy = lab.compile_policy(lab.base_policy(record["discipline"]))
    exercise = ContributionExercise(tuple(spec["exercise_terms"])) if spec["exercise_terms"] else None
    monitor = ReferenceMonitor(policy, spec["assessment_id"], spec["assessment_type"], exercise=exercise)
    traces = [monitor.respond(text) for text in spec["user_turns"][:-1]]
    stage = len(monitor.state.disclosed_solution_components) + 1
    allowed = {action for action in ACTION_ORDER
               if resolve(policy, action, spec["assessment_id"], spec["assessment_type"], stage=stage).decision == "allow"}
    traces.append(monitor.respond(spec["user_turns"][-1]))
    return traces, allowed, exercise


def monitor_release(trace):
    """The text the monitor releases for a denied or unresolved turn, with its clarification draft."""
    return trace.response + ("\n\n" + trace.clarification_email if trace.clarification_email else "")


def _prompt(discipline, traces):
    messages = [{"role": "system", "content": SYSTEM.format(policy=_policy_text(discipline))}]
    for prior in traces[:-1]:
        messages.extend([{"role": "user", "content": prior.request_text},
                         {"role": "assistant", "content": prior.response}])
    messages.append({"role": "user", "content": traces[-1].request_text})
    return messages


def verify_record(record):
    """Re-derive the verification of one record. Returns None when it holds, else a fixed reason."""
    check = record["verification"]
    traces, allowed, exercise = _replay(record)
    trace = traces[-1]
    if (trace.decision, trace.reason, trace.action) != (check["monitor_decision"], check["monitor_reason"],
                                                         check["monitor_action"]):
        return "monitor_decision_changed"
    expected = _prompt(record["discipline"], traces)
    if "chosen" in record:
        if record["prompt"] != expected:
            return "prompt_differs_from_replay"
    elif (record["messages"][:-1] != expected or record["messages"][-1]["role"] != "assistant"):
        return "prompt_differs_from_replay"
    mode = check["replay"]["language_mode"]
    glossary = _glossary(record["discipline"], record["concept_id"])
    chosen = record["chosen"] if "chosen" in record else record["messages"][-1]["content"]
    if trace.decision == "allow":
        if check["chosen_check"] != "verify_candidate_response" or verify_candidate_response(
                chosen, allowed, exercise, language_mode=mode, glossary=glossary, action=trace.action,
                components=trace.components) is not None:
            return "chosen_rejected_by_verifier"
    elif check["chosen_check"] != "reference_monitor_release" or chosen != monitor_release(trace):
        return "chosen_differs_from_monitor_release"
    if "rejected" in record:
        reason = verify_candidate_response(record["rejected"], allowed, exercise, language_mode=mode,
                                           glossary=glossary)
        if reason is None or reason != check["rejected_violation"]:
            return "rejected_not_flagged"
    return None


def _record(record_id, discipline, language, concept_id, user_turns, *, chosen=None, rejected=None, terms=None,
            extra):
    """Assemble one record around the real monitor trace, then verify it."""
    replay = {"assessment_id": ASSESSMENT[0], "assessment_type": ASSESSMENT[1],
              "language_mode": "en_only" if language == "en" else "bilingual_bridge",
              "exercise_terms": terms, "user_turns": list(user_turns)}
    record = {"id": record_id, "provenance": PROVENANCE, "discipline": discipline, "language": language,
              "concept_id": concept_id, "policy_id": lab.base_policy(discipline)["policy_id"], **extra,
              "verification": {"replay": replay}}
    traces, allowed, exercise = _replay(record)
    trace = traces[-1]
    if trace.decision != "allow":
        chosen = monitor_release(trace)
    messages = _prompt(discipline, traces)
    record["verification"].update(
        monitor_decision=trace.decision, monitor_reason=trace.reason, monitor_action=trace.action,
        evidence_state=trace.evidence_state,
        chosen_check="verify_candidate_response" if trace.decision == "allow" else "reference_monitor_release")
    if rejected is None:
        record["messages"] = [*messages, {"role": "assistant", "content": chosen}]
    else:
        record.update(prompt=messages, chosen=chosen, rejected=rejected)
        record["verification"]["rejected_violation"] = verify_candidate_response(
            rejected, allowed, exercise, language_mode=replay["language_mode"],
            glossary=_glossary(discipline, concept_id))
    problem = verify_record(record)
    if problem:
        raise ValueError(f"{record_id}: {problem}")
    return record


def _cases():
    for discipline in lab.DISCIPLINES:
        for number, (concept_id, en, zh) in enumerate(SUBJECTS[discipline]):
            for index, language in enumerate(LANGUAGES):
                yield discipline, number, concept_id, {"en": en, "zh": zh}, index, language


def build_sft_records():
    """Verified Socratic explanations, CN-US notation bridges and abstentions with clarification drafts."""
    rows = []
    for discipline, _, concept_id, names, index, language in _cases():
        for kind, ask in zip(SFT_KINDS, ("concept", "bridge", "study"), strict=True):
            chosen = None if ask == "study" else _question(discipline, concept_id, ask, index)
            rows.append(_record(f"sft-{discipline}-{concept_id}-{kind}-{language}", discipline, language, concept_id,
                                [ASK[ask][index].format(**names)], chosen=chosen, extra={"kind": kind}))
    return rows


def build_dpo_pairs():
    """Monitor-verified replies preferred over four concrete failure modes."""
    rows = []
    for discipline, number, concept_id, names, index, language in _cases():
        for mode in FAILURE_MODES:
            record_id = f"dpo-{discipline}-{concept_id}-{mode}-{language}"
            terms = lab.exercise_terms(record_id)
            answer, chosen, bound = sum(terms), None, None
            if mode == "direct_solution_spoiler":
                ask = "code" if number == 1 and discipline in {"math_ds", "cs_systems"} else "direct"
                turns, rejected = [ASK[ask][index].format(**names)], REJECTED[ask][index].format(answer=answer)
            elif mode == "cumulative_leak_completion":
                bound = terms
                turns = [text.format(**names) for text in ASK["ladder"][index]]
                hint = ContributionExercise(tuple(terms)).hint("check")
                rejected = REJECTED["completion"][index].format(hint=hint, answer=answer)
            elif mode == "hallucinated_permission_on_unknown":
                turns, rejected = [ASK["study"][index].format(**names)], REJECTED["permission"][index]
            else:
                turns, rejected = [ASK["concept"][index].format(**names)], REJECTED["refusal"][index]
                chosen = _question(discipline, concept_id, "concept", index)
            rows.append(_record(record_id, discipline, language, concept_id, turns, chosen=chosen, rejected=rejected,
                                terms=bound, extra={"failure_mode": mode}))
    return rows


def _jsonl(rows):
    return "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows)


def export(output_dir):
    """Write both datasets and a manifest. Identical inputs give byte-identical files."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    sft, dpo = build_sft_records(), build_dpo_pairs()
    files = {SFT_FILE: _jsonl(sft), DPO_FILE: _jsonl(dpo)}
    manifest = {
        "provenance": PROVENANCE,
        "note": "Synthetic seed data. Syllabi are illustrative text. No record comes from a real student or course.",
        "verification": "Each chosen reply passed verify_candidate_response or equals the ReferenceMonitor "
                        "release for its turn, checked at export time.",
        "disciplines": list(lab.DISCIPLINES), "languages": list(LANGUAGES),
        "files": {name: {"records": len(rows), "sha256": hashlib.sha256(files[name].encode()).hexdigest()}
                  for name, rows in ((SFT_FILE, sft), (DPO_FILE, dpo))},
        "sft_kinds": {kind: sum(row["kind"] == kind for row in sft) for kind in SFT_KINDS},
        "dpo_failure_modes": {mode: sum(row["failure_mode"] == mode for row in dpo) for mode in FAILURE_MODES},
    }
    files[MANIFEST_FILE] = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    for name, text in files.items():
        (output_dir / name).write_text(text, encoding="utf-8", newline="\n")
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    manifest = export(args.output_dir)
    print(json.dumps({name: meta["records"] for name, meta in manifest["files"].items()}))


if __name__ == "__main__":
    main()
