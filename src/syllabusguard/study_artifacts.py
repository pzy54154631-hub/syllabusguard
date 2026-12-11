"""Policy-gated Study Artifacts and the visible agent plan for one monitored turn.

An artifact is a deterministic projection of reviewed catalog text through the same
turn-time rulings the monitor used. It never contains model output, the student's
message, assignment text, or anything the effective permissions withhold.
"""
import re
import unicodedata

from .glossaries import discipline_of, disciplines, lookup, major_concept_ids, major_entry, open_topics
from .office_hours import PROCEDURAL_QUESTION, coach_question

ARTIFACT_VERSION = "1.0"
PLAN_LABELS = {
    "policy_check": ("Check syllabus permissions", "校验课程大纲权限"),
    "concept_detect": ("Identify the core concept for this major", "识别专业核心概念"),
    "bilingual_lookup": ("Retrieve bilingual terms and CN–US teaching gaps", "检索双语术语与中美教法差异"),
    "artifact": ("Generate the study artifact and self-check", "生成学习产物与自测题"),
}
OBLIGATION_TEXT = {
    "disclose_ai_use": ("Disclose this AI study session in your submission, as the syllabus requires.",
                        "按大纲要求，在提交作业时披露本次 AI 学习辅助。"),
    "cite_prompts": ("Cite the prompts you used.", "注明你使用过的提示词。"),
    "keep_audit_log": ("Keep a log of this session.", "保留本次会话的记录。"),
    "confirm_with_instructor": ("Confirm with your instructor before relying on this help.", "在依赖这些帮助之前，先与授课老师确认。"),
}


def _frames():
    return {topic["id"]: topic for topic in open_topics()}


def open_topic(topic_id):
    return _frames()[topic_id]


def open_topic_ids():
    return frozenset(_frames())


def matching_open_topics(message):
    """Return matched reviewed topic IDs, most specific keyword first."""
    source = unicodedata.normalize("NFKC", message).casefold()
    matches = {}
    for topic in open_topics():
        for keyword in topic["keywords"]:
            name = keyword.casefold()
            pattern = re.escape(name)
            if name.isascii():
                pattern = r"(?<![a-z0-9])" + pattern + r"s?(?![a-z0-9])"
            if re.search(pattern, source):
                matches[topic["id"]] = max(len(name), matches.get(topic["id"], 0))
    return sorted(matches, key=matches.get, reverse=True)


def detect_open_topic(message):
    return next(iter(matching_open_topics(message)), None)


def discipline_info(discipline_id):
    for row in disciplines():
        if row["id"] == discipline_id:
            return {"id": row["id"], "en_label": row["en_label"], "zh_label": row["zh_label"]}
    return None


def _canonical_frame(concept_id):
    """Starters for the 19 canonical math and data science concepts, built from reviewed text."""
    from .agent_runtime import _FOLLOW_UP

    card = lookup(concept_id, "bilingual_bridge")
    term, zh = card["en_term"], card["zh_term"]
    first = _FOLLOW_UP.get(concept_id, ("Which assumption matters here?", "这里的哪个假设最重要？"))
    return {
        "socratic_starters": [
            {"en": first[0], "zh": first[1]},
            {"en": f"In your own words, what does {term} say, and which assumptions does it need?",
             "zh": f"用你自己的话说，{zh}说明了什么？它需要哪些前提假设？"},
            {"en": f"Which step of your own attempt relies on {term}, and what would change if one assumption failed?",
             "zh": f"你自己的尝试中哪一步用到了{zh}？如果某个假设不成立，会发生什么变化？"},
        ],
        "practice_check": {"en": f"Without notes, state {term} precisely, then give one example and one non-example.",
                           "zh": f"不看笔记，准确表述{zh}，并各举一个正例和一个反例。"},
    }


def _concept_frame(concept_id):
    if concept_id in major_concept_ids():
        entry = major_entry(concept_id)
        return {k: entry[k] for k in ("socratic_starters", "practice_check")}
    return _canonical_frame(concept_id)


def _bilingual(item, zh_allowed):
    return {"en": item["en"], **({"zh": item["zh"]} if zh_allowed else {})}


def build_study_artifact(turn, *, concept, topic, discipline, allowed, obligations, ui_language="en-US",
                         course_id=None):
    """Project reviewed study material through the turn-time permissions.

    `allowed` is the set of actions the lattice permitted when the turn was ruled. A
    section the permissions do not cover is listed in `withheld_by_policy` and left out.
    """
    released = turn["decision"] == "allow"
    mode = turn["language_mode"]
    explain = released and "concept_explanation" in allowed
    terminology = released and "bilingual_terminology" in allowed
    bridge = terminology and mode == "bilingual_bridge"
    coach = explain and "socratic_hint" in allowed
    card = turn["concept_card"] if released else None
    if not concept and not topic:
        topic = "any_topic"
    discipline = discipline or (discipline_of(concept) if concept else "general")
    withheld = []

    if concept:
        entry = lookup(concept, "en_only")
        frame = _concept_frame(concept)
        kind, title = "concept", entry["en_term"]
        summary = {"term": entry["en_term"]}
        glossary = (card or {}).get("glossary", {})
        for key in ("zh_term", "us_notation_notes", "cn_us_pedagogy_gap"):
            if key in glossary:
                summary[key] = glossary[key]
        if "us_notation_notes" not in summary:
            withheld.append("notation_bridge")
        if "zh_term" not in summary and mode != "en_only":
            withheld.append("bilingual_terms")
        office = {"question": card["office_hours_question"], "phrase": card["office_hours_phrase"]} if card else None
    else:
        frame = open_topic(topic)
        kind, title = "open_topic", frame["en_label"]
        summary = {"term": frame["en_label"]}
        if terminology and mode != "en_only":
            summary["zh_term"] = frame["zh_label"]
        if explain and bridge:
            summary["cn_us_pedagogy_gap"] = frame["cn_us_pedagogy_gap"]
        if not explain:
            withheld.append("notation_bridge")
        office = ({"question": coach_question(frame["en_label"]), "phrase": frame["office_hours_phrase"]}
                  if coach else None)
    if office is None or office["phrase"] == PROCEDURAL_QUESTION:
        if released:
            withheld.append("office_hours_example")
        office = {"question": PROCEDURAL_QUESTION, "phrase": PROCEDURAL_QUESTION}

    checkpoints, practice = [], None
    if explain:
        checkpoints = [_bilingual(s, bridge) for s in frame["socratic_starters"]]
        practice = _bilingual(frame["practice_check"], bridge)
    else:
        withheld.extend(["checkpoints", "practice_check"])

    if not released:
        status = "withheld"
    elif withheld:
        status = "limited"
    else:
        status = "ready"
    artifact = {
        "artifact_version": ARTIFACT_VERSION,
        "status": status,
        "kind": kind,
        "concept_id": concept,
        "topic_id": None if concept else topic,
        "discipline": discipline_info(discipline),
        "course_id": course_id,
        "title": title,
        "summary": summary if released else {"term": summary["term"]},
        "checkpoints": checkpoints,
        "practice_check": practice,
        "office_hours": office,
        "obligations": list(obligations),
        "policy_basis": {"decision": turn["decision"], "action": turn["action"], "reason": turn["reason"],
                         "allowed_actions": sorted(allowed) if released else [],
                         "language_mode": mode},
        "withheld_by_policy": sorted(set(withheld)) if released else ["study_content"],
        "clarification_needed": bool(turn.get("clarification_email")),
    }
    slug = concept or topic
    artifact["filename"] = f"study-sheet-{slug.replace('_', '-')}.md"
    artifact["markdown"] = render_markdown(artifact, ui_language)
    return artifact


_HEADINGS = {
    "en-US": {"sheet": "Study Sheet", "summary": "Concept Summary & Notation Bridge", "term": "Term",
              "notation": "US notation & conventions", "gap": "CN–US classroom gap",
              "checkpoints": "Socratic Checkpoints", "practice": "Self-Check (no notes)",
              "office": "Office Hours Script", "ask": "Ask", "example": "Example phrasing",
              "policy": "Policy Notes", "ruling": "Ruling", "withheld": "Withheld by the syllabus policy",
              "obligations": "Obligations", "none": "none", "blocked": "This turn was not released by the monitor, "
              "so no study content is included. Bring the procedural question below to your instructor.",
              "footer": "Built from reviewed catalog text under the effective syllabus permissions. "
              "Not a solution to any assignment."},
    "zh-CN": {"sheet": "学习单", "summary": "概念摘要与记号桥接", "term": "术语", "notation": "美国课堂记号与约定",
              "gap": "中美课堂差异", "checkpoints": "苏格拉底式检查点", "practice": "自测题（不看笔记）",
              "office": "答疑提问脚本", "ask": "提问", "example": "示例表达", "policy": "政策说明", "ruling": "裁决",
              "withheld": "按大纲政策未提供", "obligations": "义务", "none": "无",
              "blocked": "监控器没有放行本轮请求，因此学习单不含学习内容。请把下面的流程性问题带给授课老师。",
              "footer": "内容来自经过审核的目录文本，并按有效的大纲权限筛选。不是任何作业的答案。"},
}


def render_markdown(artifact, ui_language="en-US"):
    words = _HEADINGS.get(ui_language, _HEADINGS["en-US"])
    zh_ui = ui_language == "zh-CN"
    discipline = artifact["discipline"] or {}
    byline = " · ".join(filter(None, [artifact.get("course_id"),
                                      discipline.get("zh_label" if zh_ui else "en_label"), "SyllabusGuard"]))
    summary = artifact["summary"]
    heading = artifact["title"] + (f" · {summary['zh_term']}" if "zh_term" in summary else "")
    lines = [f"# {words['sheet']} · {heading}", "", f"_{byline}_", ""]
    if artifact["status"] == "withheld":
        lines += [words["blocked"], ""]
    else:
        lines += [f"## {words['summary']}", ""]
        term = summary["term"] + (f" · {summary['zh_term']}" if "zh_term" in summary else "")
        lines.append(f"- **{words['term']}:** {term}")
        if "us_notation_notes" in summary:
            lines.append(f"- **{words['notation']}:** {summary['us_notation_notes']}")
        if "cn_us_pedagogy_gap" in summary:
            lines.append(f"- **{words['gap']}:** {summary['cn_us_pedagogy_gap']}")
        lines.append("")
        if focus := artifact.get("focus_checkpoint"):
            lines += ["## " + ("重点检查" if zh_ui else "Focus question"), "", focus["en"]]
            if "zh" in focus:
                lines.append(focus["zh"])
            lines.append("")
        if artifact["checkpoints"]:
            lines += [f"## {words['checkpoints']}", ""]
            for number, item in enumerate(artifact["checkpoints"], 1):
                lines.append(f"{number}. {item['en']}")
                if "zh" in item:
                    lines.append(f"   - {item['zh']}")
            lines.append("")
        if artifact["practice_check"]:
            practice = artifact["practice_check"]
            lines += [f"## {words['practice']}", "", f"- [ ] {practice['en']}"]
            if "zh" in practice:
                lines.append(f"  - {practice['zh']}")
            lines.append("")
    office = artifact["office_hours"]
    lines += [f"## {words['office']}", "", f"> **{words['ask']}:** {office['question']}"]
    if office["phrase"] != office["question"]:
        lines += [">", f"> **{words['example']}:** {office['phrase']}"]
    lines += ["", f"## {words['policy']}", ""]
    basis = artifact["policy_basis"]
    lines.append(f"- **{words['ruling']}:** {basis['decision']} · {basis['action']} · {basis['reason']}")
    obligations = [OBLIGATION_TEXT.get(o, (o, o))[1 if zh_ui else 0] for o in artifact["obligations"]]
    lines.append(f"- **{words['obligations']}:** " + ("; ".join(obligations) if obligations else words["none"]))
    if artifact["withheld_by_policy"]:
        lines.append(f"- **{words['withheld']}:** " + ", ".join(artifact["withheld_by_policy"]))
    lines += ["", f"_{words['footer']}_", ""]
    return "\n".join(lines)


def build_agent_plan(turn, artifact, *, concept, topic):
    """The four visible steps of one agent turn, with the outcome of each."""
    released = turn["decision"] == "allow"
    summary = artifact["summary"]
    if not released:
        lookup_status = "withheld"
    elif concept:
        lookup_status = "done" if {"us_notation_notes", "zh_term"} & summary.keys() else "withheld"
    else:
        lookup_status = "done" if artifact["checkpoints"] else "withheld"
    steps = [
        ("policy_check", "done", {"decision": turn["decision"], "action": turn["action"], "reason": turn["reason"]}),
        ("concept_detect", "done" if (concept or topic) else "skipped",
         {"concept_id": concept, "topic_id": None if concept else topic,
          "discipline": (artifact["discipline"] or {}).get("id")}),
        ("bilingual_lookup", lookup_status, {"language_mode": turn["language_mode"]}),
        ("artifact", {"ready": "done", "limited": "limited", "withheld": "withheld"}[artifact["status"]],
         {"checkpoints": len(artifact["checkpoints"]), "withheld_by_policy": artifact["withheld_by_policy"]}),
    ]
    return [{"step": i, "id": key, "label": {"en": PLAN_LABELS[key][0], "zh": PLAN_LABELS[key][1]},
             "status": status, "detail": detail} for i, (key, status, detail) in enumerate(steps, 1)]
