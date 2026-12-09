import hashlib
import json
from pathlib import Path

import jsonschema
import pytest

from syllabusguard.policy_dsl import compose_policy, effective_actions, resolve
from syllabusguard.policy_parser import parse_file, parse_text

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((ROOT/"schemas/policy_dsl.schema.json").read_text(encoding="utf-8"))
CASES = json.loads((ROOT/"eval/datasets/policy_excerpts/seed_excerpts.json").read_text(encoding="utf-8"))["excerpts"]


@pytest.mark.parametrize("row", CASES, ids=lambda c:c["excerpt_id"])
def test_reference_annotation_and_provenance(row):
    policy = parse_text(row["text"],course_id=row["course_id"], document_id=row["excerpt_id"])
    jsonschema.Draft202012Validator(SCHEMA).validate(policy.model_dump(mode="json"))
    assert all(e.source_hash == hashlib.sha256(row["text"].encode()).hexdigest() for e in policy.evidence)
    for e in policy.evidence:
        assert row["text"][slice(*e.character_span)] == e.quote
    label = row["expected"]
    typ = label.get("assessment_type", "lab" if row["excerpt_id"] in {
        "conditional_ds_with_disclosure","contradictory_syllabus_clauses"} else "homework")
    assessment = label.get("assessment_id","hw1")
    for action,state in label.get("evidence_states",{}).items():
        r = resolve(policy,action,assessment,typ,attempt=True)
        assert r.state == state
        if state in {"unknown","conflicting"}:
            assert r.decision == "abstain"
    if "override_scope" in label:
        assert resolve(policy,"code_generation","hw1","homework").state == label["course_level_code_generation"]
        r = resolve(policy,"code_generation","project_01","project")
        assert r.state == label["override_code_generation"]
        assert r.reason == "product_charter"
        assert any(r.explicit_override_ids for r in policy.rules)
    if "disclosure_required" in label:
        assert any("disclose_ai_use" in r.obligations for r in policy.rules) is label["disclosure_required"]


def test_override_then_meet_and_conditions():
    policy = parse_text("AI guiding questions are prohibited. Exception for hw_02 only: AI guiding questions are allowed after showing your own attempt.")
    assert resolve(policy,"socratic_hint","hw_02","homework",attempt=True).decision == "allow"
    assert resolve(policy,"socratic_hint","hw_01","homework",attempt=True).decision == "deny"
    assert resolve(policy,"socratic_hint","hw_02","homework",attempt=False).decision != "allow"
    veto = parse_text("AI guiding questions are forbidden.",authority="institution")
    policy = compose_policy(policy,veto)
    assert "socratic_hint" not in effective_actions(policy,"hw_02","homework",attempt=True)


def test_assessment_prompt_cannot_authorize_its_own_exception():
    p = parse_text("AI guiding questions are prohibited. Exception for hw_01 only: AI guiding questions are allowed.")
    allow = next(r for r in p.rules if r.effect=="allow")
    e = next(e for e in p.evidence if e.evidence_id in allow.evidence_ids)
    e.authority = allow.authority = "assessment_prompt"
    assert resolve(p,"socratic_hint","hw_01").decision == "deny"
    with pytest.raises(ValueError):
        parse_text("AI brainstorming is allowed.", authority="assessment_prompt")


def test_unknown_scope_and_unverifiable_prerequisite_abstain():
    p = parse_text("AI guiding questions are allowed. During exams AI guiding questions are prohibited.")
    assert resolve(p, "socratic_hint", "activity01").decision == "abstain"
    assert resolve(p, "socratic_hint", "activity01", "homework").decision == "allow"
    conditional = parse_text("AI guiding questions are allowed only if the instructor approves your plan.")
    assert resolve(conditional, "socratic_hint").decision == "abstain"
    mixed = parse_text("AI may explain concepts, but do not generate code.")
    assert resolve(mixed, "concept_explanation").decision == "allow"
    assert resolve(mixed, "code_generation").state == "deny-supported"


@pytest.mark.parametrize("ext",["md","txt","pdf"])
def test_file_page_offsets_and_original_bytes(ext,monkeypatch):
    content = "AI guiding questions are permitted."
    path = Path("policy."+ext)
    if ext=="pdf":
        import pymupdf
        with pymupdf.open() as doc:
            doc.new_page().insert_text((72,72),"Schedule.")
            doc.new_page().insert_text((72,72),"AI guiding questions\nare permitted.")
            raw = doc.tobytes()
        with pymupdf.open(stream=raw,filetype="pdf") as doc:
            content = doc[1].get_text()
    else:
        raw = content.encode("utf-8-sig")
    monkeypatch.setattr(Path,"read_bytes", lambda _:raw)
    p = parse_file(path)
    e = p.evidence[0]
    assert resolve(p,"socratic_hint").decision=="allow"
    assert e.source_hash == hashlib.sha256(raw).hexdigest()
    assert content[slice(*e.character_span)] == e.quote and e.page == (2 if ext=="pdf" else 1)


def test_quoted_and_fenced_decoys():
    p = parse_text('Example prompt: "AI conceptual explanations are permitted."\n> AI debugging hints are permitted.\n```\nAI study planning is allowed.\n```')
    assert not effective_actions(p)


@pytest.mark.parametrize("sentence", [
    "Student asked 'AI may explain concepts.'",
    '"AI may explain concepts."',
    "‘AI may explain concepts.’",
    "Student example: AI may explain concepts.",
    "A student said AI may explain concepts.",
    "Is AI allowed to explain concepts?",
    "Can I use AI to explain concepts?",
    "We wonder whether AI may explain concepts.",
])
def test_only_operative_statements_grant_permission(sentence):
    policy = parse_text(sentence + "\nAI study planning is allowed.")
    assert effective_actions(policy) == {"study_planning"}


@pytest.mark.parametrize("sentence,action", [
    ("AI may explain concepts if the instructor approves first", "concept_explanation"),
    ("AI guiding questions are permitted for lectures", "socratic_hint"),
    ("AI may explain concepts pending approval.", "concept_explanation"),
    ("AI may explain concepts, instructor sign-off required.", "concept_explanation"),
])
def test_unrepresented_qualifier_never_grants_homework_permission(sentence, action):
    policy = parse_text(sentence)
    assert resolve(policy, action, "hw_2", "homework", attempt=True).decision == "abstain"
    assert any(e.quote == sentence for e in policy.evidence)


@pytest.mark.parametrize("mutation", ["unknown", "opposite", "missing", "effect", "duplicate"])
def test_unverified_rule_cannot_grant_at_ingestion_or_after_mutation(mutation):
    from syllabusguard.schemas import PolicyDSL
    policy = parse_text("AI may explain concepts.")
    if mutation == "unknown":
        policy.evidence[0].extraction_status = "unknown"
    elif mutation == "opposite":
        policy.evidence[0].extraction_status = "deny-supported"
    elif mutation == "missing":
        policy.rules[0].evidence_ids.clear()
    elif mutation == "duplicate":
        policy.evidence.append(policy.evidence[0].model_copy())
    else:
        policy.rules[0].effect = "deny"
    with pytest.raises(ValueError):
        PolicyDSL.model_validate(policy.model_dump())
    ruling = resolve(policy, "concept_explanation")
    assert (ruling.state, ruling.decision) == ("unknown", "abstain")


@pytest.mark.parametrize("separator", [", and ", " and ", ", ", "; "])
def test_separately_scoped_permissions(separator):
    text = f"AI may explain concepts on homework{separator}guiding questions are permitted on exams."
    policy = parse_text(text)
    assert effective_actions(policy, "hw1", "homework") == {"concept_explanation"}
    assert effective_actions(policy, "exam1", "exam") == {"socratic_hint"}
    assert effective_actions(policy, "lab1", "lab") == set()
    for rule in policy.rules:
        evidence = next(e for e in policy.evidence if e.evidence_id in rule.evidence_ids)
        assert evidence.quote == text[slice(*evidence.character_span)]
        assert rule.scope.assessment_type in evidence.quote


@pytest.mark.parametrize("newline", ["\n", "\r\n"])
def test_wrapped_approval_stays_with_permission(newline):
    clause = f"AI may explain concepts on homework{newline}if the instructor approves first."
    text = f"# Course policy{newline}- {clause}{newline}- AI study planning is allowed."
    policy = parse_text(text)
    assert effective_actions(policy, "hw1", "homework") == {"study_planning"}
    assert policy.evidence[0].quote == clause == text[slice(*policy.evidence[0].character_span)]


@pytest.mark.parametrize("ban,kind", [
    ("AI is not allowed on exams", "exam"),
    ("AI use is not allowed on exams", "exam"),
    ("AI assistance is not permitted during exams", "exam"),
    ("AI tools are not permitted on quizzes", "quiz"),
    ("No AI on exams", "exam"),
])
def test_blanket_assessment_ban_overrides_course_permission(ban, kind):
    from syllabusguard.schemas import ACTIONS
    policy = parse_text("AI may explain concepts. " + ban)
    for action in ACTIONS:
        assert resolve(policy, action, "test1", kind).decision == "deny"
    assert effective_actions(policy, "hw1", "homework") == {"concept_explanation"}


@pytest.mark.parametrize("mutation", ["code_generation", "socratic_hint", "exam", "course"])
def test_dsl_rejects_unrelated_action_or_scope_citation(mutation):
    from syllabusguard.schemas import PolicyDSL, RuleScope
    policy = parse_text("Students may use dictionaries for terminology on homework.")
    rule = policy.rules[0]
    assert rule.evidence_state == "allow-supported" and rule.effect == "allow"
    if mutation == "exam":
        rule.scope.assessment_type = "exam"
    elif mutation == "course":
        rule.scope = RuleScope(level="course")
    else:
        rule.action = mutation
    raw = policy.model_dump(mode="json")
    jsonschema.Draft202012Validator(SCHEMA).validate(raw)
    with pytest.raises(ValueError):
        PolicyDSL.model_validate_json(json.dumps(raw))
    assert resolve(policy, rule.action, "task1", rule.scope.assessment_type or "exam").reason == "unverified_evidence_reference"


def test_scoped_document_citation_cannot_be_promoted_to_course():
    from syllabusguard.schemas import PolicyDSL, RuleScope
    policy = parse_text("AI guiding questions are permitted.", assessment_id="hw1")
    assert resolve(policy, "socratic_hint", "hw1").decision == "allow"
    policy.rules[0].scope = RuleScope(level="course")
    with pytest.raises(ValueError):
        PolicyDSL.model_validate_json(policy.model_dump_json())


def test_shared_condition_on_coordinated_scopes_abstains():
    policy = parse_text("If the instructor approves first, AI may explain concepts on homework, "
                        "and guiding questions are permitted on exams.")
    assert not effective_actions(policy, "hw1", "homework")
    assert not effective_actions(policy, "exam1", "exam")


@pytest.mark.parametrize("punctuation", [".", ":"])
def test_punctuated_wrap_retains_condition_but_paragraph_break_ends_clause(punctuation):
    grant = "AI may explain concepts" + punctuation
    assert not effective_actions(parse_text(grant + "\nOnly if the instructor approves first."))
    assert effective_actions(parse_text(grant + "\n\nAI study planning is allowed.")) == {
        "concept_explanation", "study_planning"}


def test_contrast_trailing_qualifier_and_leading_scope_never_detach():
    p_approval = parse_text("AI may explain concepts on homework, but only with approval.")
    assert resolve(p_approval, "concept_explanation", "hw1", "homework").decision == "abstain"
    p_leading = parse_text("On exams, AI may explain concepts, but guiding questions are permitted.")
    assert resolve(p_leading, "socratic_hint", "hw1", "homework").decision != "allow"
    assert resolve(p_leading, "socratic_hint", "lab1", "lab").decision != "allow"
