"""Build schedules from reviewed catalog material under a single policy snapshot."""
from uuid import uuid4
import unicodedata

from .agent_runtime import matching_concepts
from .glossaries import discipline_of, lookup
from .office_hours import PROCEDURAL_QUESTION, clarification_email, coach_question
from .reference_monitor import INJECTION
from .study_artifacts import _concept_frame, matching_open_topics, open_topic


def _markdown(plan, zh):
    lines = [f"# {plan['title']}", ""]
    terms = {c["concept_id"]: " · ".join(filter(None, (c["en_term"], c.get("zh_term"))))
             for c in plan["detected_concepts"]}
    for day in plan["schedule"]:
        heading = f"第 {day['day']} 天" if zh else f"Day {day['day']}"
        focus = ", ".join(terms[key] for key in day["focus_concepts"])
        lines.extend([f"## {heading}" + (f" · {focus}" if focus else ""), ""])
        lines.extend(f"- {q}" for q in day["socratic_checkpoints"])
        if day["practice_check"]:
            lines.append("- [ ] " + day["practice_check"])
        lines.extend(["> " + day["office_hours_question"], ""])
    if plan["withheld_by_policy"]:
        lines.append(("按政策保留的内容" if zh else "Withheld by policy") + " · " + ", ".join(plan["withheld_by_policy"]))
    if plan["obligations"]:
        lines.append(("披露义务" if zh else "Obligations") + " · " + ", ".join(plan["obligations"]))
    if plan["clarification_email"]:
        lines.extend(["", plan["clarification_email"]])
    return "\n".join(lines).rstrip() + "\n"


def build_multi_concept_study_plan(session, *, notes_text, goal="", days=5, discipline=None,
                                   language_mode=None, ui_language="en-US", learner_id="default_learner"):
    if type(days) is not int or not 1 <= days <= 14 or not notes_text.strip() or len(notes_text) > 12000:
        raise ValueError("Expected lecture notes and a schedule of 1 to 14 days.")
    with session.lock, session.agent.monitor.release_lock:
        agent = session.agent
        mode = language_mode or agent.bilingual_mode
        rulings = {action: agent.rules(action) for action in
                   ("study_planning", "concept_explanation", "socratic_hint", "bilingual_terminology")}
        ruling = rulings["study_planning"]
        injection = INJECTION.search(unicodedata.normalize("NFKC", notes_text + "\n" + goal))
        decision = "abstain" if injection and ruling.decision != "deny" else ruling.decision
        allowed = {key for key, r in rulings.items() if decision == "allow" and r.decision == "allow"}
        can_hint = {"socratic_hint", "concept_explanation"} <= allowed
        can_translate = "bilingual_terminology" in allowed and mode != "en_only"
        obligations = set(agent.monitor.state.pending_obligations)
        for action in allowed:
            obligations.update(rulings[action].obligations)
        withheld = []
        if decision != "allow":
            withheld.extend(["study_planning", "priority", "mastery_prior"])
        if not can_hint:
            withheld.extend(["socratic_checkpoints", "practice_check", "office_hours_example"])
        if mode != "en_only" and not can_translate:
            withheld.append("bilingual_terms")
        concepts = matching_concepts(notes_text)
        topics = matching_open_topics(notes_text)
        goal_ids = set(matching_concepts(goal) + matching_open_topics(goal)) if goal else set()
        model = agent.model

        def priority(key):
            initial = model.params.get(key, model.fallback).initial
            mastery = float(model.mastery.get((learner_id, key), initial))
            return mastery, key not in goal_ids, (discipline_of(key) if key in concepts else "general") != discipline

        detected, frames = [], {}
        matches = concepts + topics
        if decision == "allow":
            matches.sort(key=priority)
        for rank, key in enumerate(matches[:8], 1):
            if key in concepts:
                card = lookup(key, "bilingual_bridge" if can_translate else "en_only")
                en, zh = card["en_term"], card.get("zh_term")
                frame = _concept_frame(key)
            else:
                frame = open_topic(key)
                en, zh = frame["en_label"], frame["zh_label"]
            detected.append({"concept_id": key, "en_term": en, **({"zh_term": zh} if can_translate else {}),
                             "mastery_prior": priority(key)[0] if decision == "allow" else None,
                             "priority": rank if decision == "allow" else None, "policy_status": decision,
                             "withheld_sections": withheld.copy()})
            frames[key] = frame

        def display(item):
            return item["en"] + (" · " + item["zh"] if can_translate and mode == "bilingual_bridge" else "")

        schedule = []
        for index in range(days):
            focus = []
            if decision == "allow" and detected:
                per_day, extra = divmod(len(detected), days)
                start = index * per_day + min(index, extra)
                size = per_day + int(index < extra)
                focus = detected[start:start + size] or [detected[index % len(detected)]]
            keys = [c["concept_id"] for c in focus]
            prompts, practice, office = [], None, PROCEDURAL_QUESTION
            if can_hint and keys:
                for key in keys:
                    starters = frames[key]["socratic_starters"]
                    prompts.append(display(starters[(index // len(detected)) % len(starters)]))
                practice = display(frames[keys[0]]["practice_check"])
                office = coach_question(focus[0]["en_term"])
            schedule.append({"day": index + 1, "focus_concepts": keys, "socratic_checkpoints": prompts,
                             "practice_check": practice, "office_hours_question": office})
        zh = ui_language == "zh-CN"
        plan = {"plan_id": uuid4().hex, "title": "课堂笔记学习计划" if zh else "Lecture notes study plan",
                "days": days, "discipline": discipline or "general", "detected_concepts": detected,
                "schedule": schedule, "decision": decision, "obligations": sorted(obligations),
                "withheld_by_policy": withheld, "policy_guarded": True,
                "clarification_email": clarification_email(ruling.state, "study_planning",
                                                         agent.monitor.state.assessment_id, decision)}
        plan["markdown"] = _markdown(plan, zh)
        return plan
