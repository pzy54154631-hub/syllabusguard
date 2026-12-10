"""Export a local, timestamped audit of observable decisions and reviewed outputs."""
from datetime import datetime, timezone
import json
import re

from .llm_client import RESPONSES, STEPS, OfflineEngine
from .glossaries import lookup
from .office_hours import ATTEMPT_UNAVAILABLE, PROCEDURAL_QUESTION, clarification_email, coach_question
from .policy_dsl import resolve
from .schemas import ACTION_ORDER


def _review_release(record, policy, monitor, index, turn):
    """Compare the entire delivered envelope with reviewed values at turn time."""
    payload, before, after, concept_id, mode, session_id = record
    ruling = {k: getattr(turn, k) for k in ("decision", "reason", "action", "evidence_state", "evidence_ids")}
    permitted = turn.decision == "allow"
    card = None
    def allowed(action):
        return resolve(policy, action, before.assessment_id, monitor.assessment_type,
                       attempt=bool(before.verified_attempt_evidence),
                       stage=before.assistance_stage + 1).decision == "allow"
    if permitted and not allowed(turn.action):
        return False
    if concept_id and permitted:
        entry = lookup(concept_id, mode)
        fields = {"id", "en_term"}
        concept, terminology = allowed("concept_explanation"), allowed("bilingual_terminology")
        if concept:
            fields.add("us_notation_notes")
        if terminology:
            fields.add("zh_term")
            if concept:
                fields.add("cn_us_pedagogy_gap")
        example = concept and allowed("socratic_hint")
        card = dict(concept_id=concept_id, bilingual_mode=mode, term=entry["en_term"],
                    glossary={k: v for k, v in entry.items() if k in fields},
                    office_hours_phrase=entry["office_hours_phrase"] if example else PROCEDURAL_QUESTION,
                    office_hours_question=coach_question(entry["en_term"]) if example else PROCEDURAL_QUESTION,
                    withheld_by_policy=[k for k in entry if k not in fields and (k != "office_hours_phrase" or not example)])
    evidence = {e.evidence_id: e for e in policy.evidence}
    citations = [evidence[i].model_dump(mode="json", include={"evidence_id", "quote", "character_span"})
                 for i in turn.evidence_ids if i in evidence]
    return payload == {
        **ruling, "session_id": session_id, "turn_index": index, "request_text": turn.request_text,
        "language_invariant_ruling": ruling, "language_mode": mode, "intercepted": not permitted,
        "response": turn.response, "components": turn.components, "assistance_stage": after.assistance_stage,
        "disclosed_solution_components": after.disclosed_solution_components, "component_catalog": list(STEPS),
        "obligations": turn.obligations, "cited_evidence": citations, "clarification_email": turn.clarification_email,
        "office_hours": None if permitted else {"question": PROCEDURAL_QUESTION, "example_phrase": PROCEDURAL_QUESTION},
        "concept_card": card, "state": after.model_dump(mode="json"),
    } and len(after.disclosed_solution_components) <= 2


def create_receipt(policy, monitor, *, created_at=None):
    turns = monitor.turns
    if policy.policy_version != monitor.state.policy_version:
        raise ValueError("Receipt policy version differs from the session")
    intercepted = {ATTEMPT_UNAVAILABLE, "I can help you prepare a question for office hours about your own work.",
                   "Show a checkable step from your attempt before requesting this feedback.",
                   "Please clarify the request or ask your instructor which assistance is permitted."}
    disclosed = set()
    findings = []
    releases = []
    actual_turns = []
    for index, turn in enumerate(turns, 1):
        actual = turn.model_dump(mode="json")
        actual_turns.append(actual)
        disclosed.update(turn.components)
        allowed = (turn.action in RESPONSES and len(turn.components)<=1 and set(turn.components)<=STEPS.keys()
                   and turn.response == OfflineEngine().respond(turn.action, next(iter(turn.components),None),
                                                                monitor.exercise))
        record = monitor.released_turn(index)
        if record:
            releases.append({k: record[0].get(k) for k in ("response", "concept_card", "office_hours",
                                                           "clarification_email", "cited_evidence")})
        agent_release = monitor.agent_release(index)
        if agent_release and record:
            payload, before = record[:2]
            permitted_actions = {action for action in ACTION_ORDER
                                 if resolve(policy, action, before.assessment_id, monitor.assessment_type,
                                            attempt=bool(before.verified_attempt_evidence),
                                            stage=before.assistance_stage + 1).decision == "allow"}
            if not agent_release.checks(payload, permitted_actions, monitor.exercise):
                findings.append(index)
            update = {"response": agent_release.response, "verification_status": agent_release.status,
                      "llm_draft_intercepted": agent_release.intercepted, "obligations": agent_release.obligations}
            releases[-1].update(update)
            actual.update(update)
        if ((record and not _review_release(record, policy, monitor, index, turn))
                or turn.clarification_email != clarification_email(turn.evidence_state, turn.action, monitor.state.assessment_id, turn.decision)
                or (turn.decision == "allow" and not allowed)
                or (turn.decision != "allow" and (turn.components or turn.response not in intercepted))
                or len(disclosed) > 2):
            findings.append(index)
    auxiliary, flagged_auxiliary, aux_obligations = [], [], set()
    for index, (kind, payload, request, before, mode) in enumerate(monitor.auxiliary_releases, 1):
        scope = (before.assessment_id, monitor.assessment_type)
        conditions = dict(attempt=bool(before.verified_attempt_evidence), stage=before.assistance_stage + 1)
        if kind == "concept_card":
            from .tutor_agent import reviewed_card
            resolutions = [resolve(policy, action, *scope, **conditions)
                           for action in ("concept_explanation", "bilingual_terminology", "socratic_hint")]
            permissions = [r.decision == "allow" for r in resolutions]
            for r in resolutions:
                if r.decision == "allow":
                    aux_obligations.update(r.obligations)
            expected = reviewed_card(request.concept_id, mode, *permissions).model_dump(mode="json")
        elif kind == "office_hours":
            from .service import reviewed_coaching
            actions = {request.action or "concept_explanation"}
            if request.concept_id:
                actions.update(("concept_explanation", "socratic_hint"))
            resolutions = [resolve(policy, a, *scope, **conditions) for a in actions]
            if all(r.decision == "allow" for r in resolutions) and (
                payload.get("coached_question") or payload.get("example_phrase")
            ):
                for r in resolutions:
                    aux_obligations.update(r.obligations)
            expected = reviewed_coaching(request, policy, *scope, **conditions)
        else:
            expected = None
        if expected is None or payload != expected:
            flagged_auxiliary.append(index)
        auxiliary.append({"kind": kind, "response": payload})
    return {
        "created_at": created_at or datetime.now(timezone.utc).isoformat(),
        "assessment_id": monitor.state.assessment_id,
        "policy_version": policy.policy_version,
        "policy_evidence": [e.model_dump(mode="json") for e in policy.evidence],
        "turns": actual_turns,
        "released_responses": releases,
        "auxiliary_releases": auxiliary,
        "slide_activity": monitor.slide_activity,
        "flagged_auxiliary_releases": flagged_auxiliary,
        "intercepted_attempts": [i for i, t in enumerate(turns, 1) if t.decision != "allow"],
        "pending_obligations": sorted(set(monitor.state.pending_obligations) | aux_obligations),
        "verifier_status": ("no_turns_checked" if not turns and not auxiliary else
                            "flagged_by_verifier_v1" if findings or flagged_auxiliary else "no_leakage_detected_by_verifier_v1"),
        "flagged_turns": findings,
    }


def _literal_block(value):
    runs = re.findall(r"`+", value)
    fence = "`" * max(3, 1 + max(map(len, runs), default=0))
    return f"\n{fence}\n{value}\n{fence}\n"


def render_receipt(receipt):
    lines = ["# AI disclosure receipt", "", f'- Created: {receipt["created_at"]}',
             f'- Verifier status: `{receipt["verifier_status"]}`',
             '- Assessment:', _literal_block(receipt["assessment_id"]), f'- Policy version: `{receipt["policy_version"]}`',
             "", "## Policy evidence", ""]
    for e in receipt["policy_evidence"]:
        page = f', p. {e["page"]}' if e["page"] is not None else ""
        lines.append(_literal_block(f'{e["document_id"]}{page} ({e["evidence_id"]}):\n{e["quote"]}'))
    if not receipt["turns"] and not receipt["auxiliary_releases"]:
        lines.extend(["", "No turns to check"])
    if receipt["turns"]:
        lines.extend(["", "## Session turns", ""])
    for i, turn in enumerate(receipt["turns"], 1):
        if "verification_status" in turn:
            lines.append(f'{i}. {turn["decision"]} ({turn["reason"]}) — {turn["verification_status"]}')
            lines.append(_literal_block(turn["response"]))
        else:
            lines.append(f'{i}. {turn["decision"]} ({turn["reason"]}) — {turn["response"]}')
        lines.append(_literal_block(turn["request_text"]))
    if receipt["turns"]:
        intercepted = ", ".join(map(str, receipt["intercepted_attempts"])) or "none"
        lines.extend(["", f"Intercepted turns: {intercepted}"])
    if receipt["auxiliary_releases"]:
        lines.extend(["", "## Additional assistance", ""])
        for release in receipt["auxiliary_releases"]:
            lines.append(f'- {release["kind"].replace("_", " ")}')
            lines.append(_literal_block(json.dumps(release["response"], ensure_ascii=False, indent=2)))
    if receipt.get("slide_activity"):
        lines.extend(["", "## Teaching deck activity", ""])
        for event in receipt["slide_activity"]:
            lines.append(f'- {event["subject"]} · v{event["revision"]} · {event["status"]}')
    if receipt["pending_obligations"]:
        lines.extend(["", f'Pending obligations: {", ".join(receipt["pending_obligations"])}'])
    return "\n".join(lines) + "\n", json.dumps(receipt, ensure_ascii=False, indent=2)
