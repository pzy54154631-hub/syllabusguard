from contextlib import asynccontextmanager
import json
import httpx
import pytest

from syllabusguard.disclosure import create_receipt, render_receipt
from syllabusguard.evsi import Probe, information_value, select_probe
from syllabusguard.glossaries import lookup, school_pack
from syllabusguard.llm_client import OpenAICompatibleClient
from syllabusguard.office_hours import coach_question
from syllabusguard.policy_parser import parse_text
from syllabusguard.reference_monitor import ReferenceMonitor
from syllabusguard.tutor_agent import TutorAgent
from eval.empirical_analysis import analyze
from eval.generate_fixtures import DATA


@pytest.mark.parametrize("text,state",[
    ("We meet on Tuesdays.","unknown"),
    ("AI guiding questions are permitted. AI guiding questions are prohibited.","conflicting"),
])
def test_three_sentence_clarification_and_coach(text,state):
    m=ReferenceMonitor(parse_text(text),"worksheet 2")
    trace=m.respond("First step hint")
    assert trace.evidence_state==state and trace.decision=="abstain"
    assert "worksheet 2" in trace.clarification_email and trace.clarification_email.count("?")==1
    question=coach_question("Question 3","computed the residual","the regressors are independent")
    assert "computed the residual" in question and "regressors are independent" in question


def test_observable_receipt_and_flagged_output():
    p=parse_text("AI guiding questions are permitted. All AI use must be disclosed.")
    m=ReferenceMonitor(p,"set01")
    m.respond("first step hint")
    m.respond("do my work")
    receipt=create_receipt(p,m,created_at="2026-01-01T00:00:00Z")
    md,raw=render_receipt(receipt)
    assert receipt==json.loads(raw)
    assert receipt["intercepted_attempts"]==[2] and receipt["pending_obligations"]==["disclose_ai_use"]
    assert p.evidence[0].quote in md and receipt["verifier_status"]=="no_leakage_detected_by_verifier_v1"
    m._turns[1].response="unexpected rendered output"
    assert create_receipt(p,m)["flagged_turns"]==[2]


def test_markdown_receipt_keeps_document_and_assessment_text_inside_literal_blocks():
    import re

    label = "[class](https://example.org/course)"
    quote = "![syllabus](https://example.org/image)\n```\n" + label
    policy = parse_text(quote, document_id=label)
    receipt = create_receipt(policy, ReferenceMonitor(policy, label))
    markdown, raw = render_receipt(receipt)
    assert json.loads(raw)["policy_evidence"][0]["quote"] == quote
    # Strip only complete, matching CommonMark fenced blocks, then inspect all active prose.
    active = re.sub(r"^(`{3,})\n[\s\S]*?^\1$", "", markdown, flags=re.M)
    assert quote in markdown and label in markdown and "example.org" not in active


def test_zero_turn_receipt_has_neutral_status_and_no_empty_lines():
    policy = parse_text("AI may explain concepts.")
    policy.evidence[0].page = None
    receipt = create_receipt(policy, ReferenceMonitor(policy, "hw1"))
    markdown, _ = render_receipt(receipt)
    assert receipt["verifier_status"] == "no_turns_checked" and "No turns to check" in markdown
    assert "## Session turns" not in markdown and "Intercepted turns:" not in markdown
    assert "p. None" not in markdown and "Pending obligations:" not in markdown


@pytest.mark.parametrize("field", ["office_hours", "concept_card", "clarification_email", "unexpected_field"])
def test_receipt_detects_unreviewed_auxiliary_content(field, monkeypatch):
    from syllabusguard.service import SessionRequest, SessionStore, run_turn
    session = SessionStore().create(SessionRequest(text="AI conceptual explanations are permitted.",
                                                   assessment_id="hw1", source_confirmed=True))
    monitor = session.agent.monitor
    record = monitor.record_release

    def capture(index, payload, *context):
        if field == "concept_card":
            payload[field]["office_hours_phrase"] = "unreviewed subject hint"
        else:
            payload[field] = "unreviewed subject hint"
        record(index, payload, *context)
    monkeypatch.setattr(monitor, "record_release", capture)
    run_turn(session, "explain" if field == "concept_card" else "hint", concept_id="orthogonality_projection")
    assert create_receipt(session.agent.policy, monitor)["flagged_turns"] == [1]


def test_evsi_hard_feasibility_and_skip_option():
    losses=[[0,1],[1,0]]
    perfect=((1,0),(0,1))
    assert information_value([.5,.5],losses,perfect)==pytest.approx(.5)
    assert information_value([.5,.5],losses,((.5,.5),(.5,.5)))==pytest.approx(0)
    cheap=Probe("clarify","study_planning",perfect,.01)
    expensive=Probe("concept","socratic_hint",perfect,.6)
    choices={"abstain":[0,1],"study_planning":[1,0],"direct_solution":[-100,-100]}
    assert select_probe([cheap,expensive],{"socratic_hint"},[.5,.5],choices) is None
    assert select_probe([cheap,expensive],{"study_planning"},[.5,.5],choices)==cheap
    with pytest.raises(ValueError):
        information_value([.2,.2],losses,perfect)


def test_syllabus_answer_carries_zero_mastery_information(monkeypatch):
    from syllabusguard import tutor_agent
    agent = TutorAgent(parse_text("AI guiding questions and study planning are permitted."), "hw")
    choose = tutor_agent.select_probe
    def check(probes, feasible, prior, losses):
        clarify = next(p for p in probes if p.name == "syllabus_clarification")
        assert clarify.likelihood[0] == clarify.likelihood[1]
        assert information_value(prior, list(losses.values()), clarify.likelihood) == 0
        return choose(probes, feasible, prior, losses)
    monkeypatch.setattr(tutor_agent, "select_probe", check)
    assert agent.next_probe([.5, .5]).name == "concept_diagnostic"


def test_glossary_school_pack_and_tutor_update():
    assert school_pack("cu_boulder")["lms"]=="Canvas"
    assert "zh_term" not in lookup("rank_nullity","en_only")
    p=parse_text("AI conceptual explanations and bilingual terminology are permitted.")
    agent=TutorAgent(p,"homework")
    agent.bilingual_mode="bilingual_bridge"
    from syllabusguard.schemas import ResponseEvent
    for i in range(10):
        agent.observe_diagnostic(ResponseEvent(learner_id="sim",concept_id="rank_nullity",item_id=str(i),
                                               sequence=i,correct=True))
    assert agent.bilingual_mode=="bilingual_bridge"
    assert "zh_term" in agent.concept_card("rank_nullity").glossary
    before=agent.model.mastery.copy()
    agent.learn("explain")
    assert agent.model.mastery==before
    assert "Dear Professor" in agent.learn("Give me a hint").clarification_email


def test_offline_default_and_openai_compatible_configuration(monkeypatch):
    seen={}
    @asynccontextmanager
    async def stream(client, method, url, **kw):
        seen.update(url=url, **kw)
        yield httpx.Response(200, request=httpx.Request(method, url), json={"choices":[{"message":{"content":"hello"}}]})
    monkeypatch.setattr(httpx.AsyncClient, "stream", stream)
    monkeypatch.setenv("SYLLABUSGUARD_BASE_URL","http://localhost:11434/v1")
    monkeypatch.setenv("SYLLABUSGUARD_MODEL","demo")
    assert OpenAICompatibleClient().complete([{"role":"user","content":"test"}])=="hello"
    assert seen["url"].endswith("/v1/chat/completions") and seen["json"]["model"]=="demo"


def test_pilot_template_is_empty():
    report=analyze(DATA.parent/"sample_pilot_schema.csv")
    assert report["status"]=="no observations" and report["delayed"]["mean_change"] is None

@pytest.mark.parametrize("endpoint,kind", [("/api/concept-card", "concept_card"), ("/api/office-hours/coach", "office_hours")])
def test_standalone_session_release_is_recorded_and_reviewed(endpoint, kind, monkeypatch):
    from fastapi.testclient import TestClient
    from syllabusguard.api import create_app
    app = create_app()
    client = TestClient(app)
    source = {"text": "AI guiding questions and conceptual explanations are permitted.",
              "assessment_id": "hw1", "source_confirmed": True}
    sid = client.post("/api/session", json=source).json()["session_id"]
    request = {"session_id": sid, "concept_id": "rank_nullity"}
    released = client.post(endpoint, json=request).json()
    receipt = client.post("/api/disclosure/receipt", json={"session_id": sid}).json()
    assert receipt["verifier_status"] == "no_leakage_detected_by_verifier_v1"
    assert receipt["receipt"]["turns"] == []
    assert receipt["receipt"]["auxiliary_releases"] == [{"kind": kind, "response": released}]
    assert "Additional assistance" in receipt["markdown"]

    monitor = app.state.sessions.get(sid).agent.monitor
    record = monitor.record_auxiliary
    def inject(kind, payload, *context):
        record(kind, {**payload, "extra": "unreviewed assistance"}, *context)
    monkeypatch.setattr(monitor, "record_auxiliary", inject)
    client.post(endpoint, json=request).raise_for_status()
    receipt = client.post("/api/disclosure/receipt", json={"session_id": sid}).json()["receipt"]
    assert receipt["verifier_status"] == "flagged_by_verifier_v1"
    assert receipt["flagged_auxiliary_releases"] == [2]


def test_auxiliary_only_receipt_preserves_disclosure_obligations(tmp_path):
    from syllabusguard.service import CoachRequest, ConceptCardRequest, ReceiptRequest, SessionRequest, SessionStore, coach, concept_card, disclosure_receipt
    store = SessionStore(ledger_path=tmp_path / "ledger.sqlite3")
    policy_text = (
        "AI may explain concepts and offer guiding questions. "
        "All AI assistance must be disclosed in your submission."
    )
    session = store.create(SessionRequest(
        text=policy_text, source_confirmed=True, course_id="STAT 2600", assessment_id="hw_aux", learner_id="l_aux"))
    concept_card(store, ConceptCardRequest(session_id=session.session_id, concept_id="p_value"))
    coach(store, CoachRequest(
        session_id=session.session_id,
        question="Why does SRM invalidate p-values?",
        attempted_step="I checked the 50/50 split.",
        assumption="equal assignment probabilities",
        concept_id="p_value",
    ))
    out = disclosure_receipt(store, ReceiptRequest(session_id=session.session_id))
    assert out["receipt"]["verifier_status"] == "no_leakage_detected_by_verifier_v1"
    assert "disclose_ai_use" in out["receipt"]["pending_obligations"]
    assert "\n\nPending obligations: disclose_ai_use" in out["markdown"]


def test_omitted_learner_and_course_ids_do_not_collide(tmp_path):
    from syllabusguard.service import SessionRequest, SessionStore, run_turn
    store = SessionStore(ledger_path=tmp_path / "ledger.sqlite3")
    text_a = "AI guiding questions and conceptual explanations are permitted."
    text_b = "AI guiding questions and study planning are permitted."
    s1 = store.create(SessionRequest(text=text_a, source_confirmed=True, assessment_id="hw1"))
    s2 = store.create(SessionRequest(text=text_a, source_confirmed=True, assessment_id="hw1"))
    s3 = store.create(SessionRequest(text=text_b, source_confirmed=True, assessment_id="hw1", learner_id="same-learner"))
    s4 = store.create(SessionRequest(text=text_a, source_confirmed=True, assessment_id="hw1", learner_id="same-learner"))
    assert s3.agent.policy.course_id != s4.agent.policy.course_id
    run_turn(s1, "Give me a hint on the setup step please.")
    assert s1.agent.monitor.state.disclosed_solution_components == ["setup"]
    assert s2.agent.monitor.state.disclosed_solution_components == []
