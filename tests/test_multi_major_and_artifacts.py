"""Multi-major coverage, policy-gated study artifacts, deployment manifests and the downstream skill."""
from contextlib import asynccontextmanager
import hashlib
import json
from pathlib import Path
import re

from fastapi.testclient import TestClient
import httpx
import jsonschema
import pytest

from syllabusguard.agent_runtime import detect_concept
from syllabusguard.api import create_app
from syllabusguard.glossaries import (concept_ids, lookup, major_concept_ids, public_concept_ids,
                                      tutor_concept_ids)
from syllabusguard.mcp_server import MCPServer
from syllabusguard.policy_dsl import resolve
from syllabusguard.policy_parser import parse_text
from syllabusguard.service import SessionStore
from syllabusguard.study_artifacts import detect_open_topic

ROOT = Path(__file__).resolve().parents[1]
PACK = json.loads((ROOT / "community/glossaries/multi_major_glossary.json").read_text(encoding="utf-8"))
SHOWCASE = json.loads((ROOT / "eval/datasets/policy_excerpts/multi_major_excerpts.json").read_text(encoding="utf-8"))
MAJORS = {"cs_systems", "econ_finance", "bio_chem", "engineering"}
DISCIPLINES = ["math_ds", "cs_systems", "econ_finance", "bio_chem", "engineering", "general"]
PLAN = ["policy_check", "concept_detect", "bilingual_lookup", "artifact"]
CJK = re.compile(r"[㐀-鿿]")
# The public Course2Skill contract must not move.
HANDOFF_SHA256 = "440005827991c33c6de5c537d8e06b0917d71ab51d2e7cc108f0ba9c81928d6c"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.delenv("SYLLABUSGUARD_MODEL", raising=False)
    return TestClient(create_app(SessionStore(ledger_path=tmp_path / "ledger.db")))


def session(client, **source):
    reply = client.post("/api/session", json={"learner_id": "student", **source})
    assert reply.status_code == 200, reply.text
    return reply.json()["session_id"]


def agent(client, sid, message, headers=None, **fields):
    reply = client.post("/api/agent/turn", headers=headers or {"X-LLM-Mode": "offline"},
                        json={"session_id": sid, "message": message, **fields})
    assert reply.status_code == 200, reply.text
    return reply.json()


# ------------------------------------------------------------------ catalog and contracts

def test_pack_matches_schema_and_leaves_the_public_handoff_untouched():
    schema = json.loads((ROOT / "schemas/multi_major_glossary.schema.json").read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(PACK)
    concepts = PACK["concepts"]
    assert len(concepts) >= 25 and {c["discipline"] for c in concepts} == MAJORS
    assert all(sum(c["discipline"] == m for c in concepts) >= 6 for m in MAJORS)
    handoff = (ROOT / "schemas/public_concept_handoff.schema.json").read_bytes()
    assert hashlib.sha256(handoff).hexdigest() == HANDOFF_SHA256
    enum = json.loads(handoff)["properties"]["concept_ids"]["items"]["enum"]
    assert sorted(public_concept_ids()) == enum and len(enum) == 19 and len(concept_ids()) == 16
    assert not major_concept_ids() & public_concept_ids()
    assert len(tutor_concept_ids()) == 19 + len(concepts) >= 44


def test_disciplines_endpoint_lists_every_major_and_its_showcase(client):
    body = client.get("/api/disciplines").json()
    rows = {d["id"]: d for d in body["disciplines"]}
    assert list(rows) == DISCIPLINES and body["total_concepts"] == len(tutor_concept_ids())
    assert rows["math_ds"]["concept_count"] == 19 and all(rows[m]["concept_count"] >= 6 for m in MAJORS)
    assert rows["general"]["open_topic"] and rows["general"]["concept_count"] == 0
    assert {"history", "psychology", "philosophy", "any_topic"} <= {t["id"] for t in body["open_topics"]}
    assert all("zh_term" not in c for d in body["disciplines"] for c in d["concepts"])
    bridged = client.get("/api/disciplines", params={"mode": "bilingual_bridge", "discipline": "bio_chem"}).json()
    assert [d["id"] for d in bridged["disciplines"]] == ["bio_chem"]
    assert all(CJK.search(c["zh_term"]) for c in bridged["disciplines"][0]["concepts"])
    for d in body["disciplines"]:
        if d["showcase"]:
            assert d["showcase"]["concept_id"] in {c["id"] for c in d["concepts"]}
            assert detect_concept(d["showcase"]["sample_en"]) == detect_concept(d["showcase"]["sample_zh"]) \
                == d["showcase"]["concept_id"]
    assert client.get("/api/disciplines", params={"discipline": "astrology"}).status_code == 404
    assert client.get("/api/disciplines", params={"mode": "auto"}).status_code == 422
    # The existing catalogs keep their published sizes.
    assert sum(len(b["entries"]) for b in client.get("/api/glossaries").json()["glossaries"]) == 16
    assert client.get("/api/seed-excerpts").json()["count"] == 24


def test_health_endpoints(client):
    for path in ("/api/health", "/health"):
        reply = client.get(path)
        assert reply.status_code == 200 and reply.json()["status"] == "ok"


@pytest.mark.parametrize("row", SHOWCASE["excerpts"], ids=lambda r: r["excerpt_id"])
def test_showcase_syllabi_parse_to_their_annotations(row):
    policy = parse_text(row["text"], course_id=row["course_id"], document_id=row["excerpt_id"])
    expected = row["expected"]
    for action, state in expected["evidence_states"].items():
        assert resolve(policy, action, expected["assessment_id"], expected["assessment_type"]).state == state
    assert any("disclose_ai_use" in r.obligations for r in policy.rules) is expected["disclosure_required"]
    assert row["provenance"] == "synthetic_illustrative"


# ------------------------------------------------------------------ detection

def test_every_concept_is_detected_in_english_and_chinese():
    for concept in tutor_concept_ids():
        card = lookup(concept, "bilingual_bridge")
        assert detect_concept(card["en_term"]) == detect_concept(card["zh_term"]) == concept
    for entry in PACK["concepts"]:
        for alias in entry["aliases"]:
            assert detect_concept(f"Could you explain {alias}?") == entry["id"], alias


@pytest.mark.parametrize("message, concept, topic", [
    ("What is the difference between moral hazard and adverse selection?", "moral_hazard_adverse_selection", None),
    ("能解释一下奈奎斯特采样定理吗？", "signal_sampling_nyquist", None),
    ("为什么会发生死锁？", "concurrency_deadlock", None),
    ("Explain repeated sampling for a confidence interval", "confidence_interval", None),
    ("Should I normalize the direction vector first?", None, None),
    ("What caused the French Revolution?", None, "history"),
    ("这首诗歌的意象怎么理解？", None, "literature"),
    ("Is Kant's categorical imperative consistent?", None, "philosophy"),
])
def test_concepts_take_precedence_over_open_topics(message, concept, topic):
    assert detect_concept(message) == concept
    assert (None if concept else detect_open_topic(message)) == topic


# ------------------------------------------------------------------ agent turns and artifacts

@pytest.mark.parametrize("discipline", ["math_ds", "cs_systems", "econ_finance", "bio_chem", "engineering"])
def test_one_click_showcase_returns_plan_and_ready_artifact(client, discipline):
    showcase = next(d for d in PACK["disciplines"] if d["id"] == discipline)["showcase"]
    sid = session(client, excerpt_id=showcase["excerpt_id"], language_mode="en_only")
    turn = agent(client, sid, showcase["sample_en"], discipline=discipline, ui_language="en-US")
    assert turn["decision"] == "allow" and turn["verification_status"] == "offline_contextual_tutor"
    assert [s["id"] for s in turn["agent_plan"]] == PLAN and {s["status"] for s in turn["agent_plan"]} == {"done"}
    artifact = turn["study_artifact"]
    assert artifact["status"] == "ready" and artifact["concept_id"] == showcase["concept_id"]
    assert artifact["discipline"]["id"] == discipline and len(artifact["checkpoints"]) == 3
    assert artifact["practice_check"] and artifact["summary"]["us_notation_notes"]
    assert artifact["obligations"] == ["disclose_ai_use"] and artifact["filename"].endswith(".md")
    for heading in ("## Concept Summary & Notation Bridge", "## Socratic Checkpoints", "## Office Hours Script"):
        assert heading in artifact["markdown"]
    # English only: no Chinese study content, including the Markdown sheet. The discipline record
    # carries both interface labels and is not tutoring content.
    assert not CJK.search(json.dumps({k: v for k, v in artifact.items() if k != "discipline"}, ensure_ascii=False))
    # The chat reply ends with the concept's own reviewed checkpoint question.
    assert turn["response"].endswith(artifact["checkpoints"][0]["en"])


def test_bilingual_bridge_adds_chinese_only_where_permitted(client):
    sid = session(client, excerpt_id="econ3070_econometrics_finance", language_mode="bilingual_bridge")
    turn = agent(client, sid, "能解释一下什么样的工具变量才是有效的吗？", ui_language="zh-CN")
    artifact = turn["study_artifact"]
    assert artifact["summary"]["zh_term"] == "工具变量与两阶段最小二乘" and "cn_us_pedagogy_gap" in artifact["summary"]
    assert all(CJK.search(c["zh"]) for c in artifact["checkpoints"]) and "## 苏格拉底式检查点" in artifact["markdown"]

    banned = session(client, text="AI conceptual explanations are permitted for homework. Bilingual terminology is "
                     "prohibited.", source_confirmed=True, assessment_id="hw1", assessment_type="homework",
                     language_mode="bilingual_bridge")
    turn = agent(client, banned, "Explain Nash equilibrium", language_mode="bilingual_bridge")
    artifact = turn["study_artifact"]
    assert turn["decision"] == "allow" and "bilingual_terms" in artifact["withheld_by_policy"]
    assert not CJK.search(json.dumps({k: artifact[k] for k in ("summary", "checkpoints", "practice_check")},
                                     ensure_ascii=False))


def test_prohibited_turn_withholds_every_study_section(client):
    sid = session(client, excerpt_id="strict_ban_ap_math", language_mode="bilingual_bridge")
    turn = agent(client, sid, "Give me the final answer for the eigenvalues on problem 3")
    artifact = turn["study_artifact"]
    assert turn["decision"] == "deny" and artifact["status"] == "withheld"
    assert artifact["summary"] == {"term": artifact["title"]} and artifact["checkpoints"] == []
    assert artifact["practice_check"] is None and artifact["withheld_by_policy"] == ["study_content"]
    assert artifact["office_hours"]["question"] == artifact["office_hours"]["phrase"]
    assert [s["status"] for s in turn["agent_plan"]] == ["done", "done", "withheld", "withheld"]
    assert "## Socratic Checkpoints" not in artifact["markdown"]


def test_lattice_gates_each_section_of_an_allowed_turn(client):
    # Guiding questions are allowed. Concept explanations are not addressed, so they abstain.
    sid = session(client, text="AI guiding questions are permitted for homework.", source_confirmed=True,
                  assessment_id="hw1", assessment_type="homework")
    turn = agent(client, sid, "Give me a first step hint about the Nash equilibrium", discipline="econ_finance")
    artifact = turn["study_artifact"]
    assert turn["decision"] == "allow" and turn["action"] == "socratic_hint"
    assert artifact["status"] == "limited" and artifact["checkpoints"] == [] and artifact["practice_check"] is None
    assert {"notation_bridge", "checkpoints", "practice_check", "office_hours_example"} <= set(artifact["withheld_by_policy"])
    assert "us_notation_notes" not in artifact["summary"]
    assert turn["agent_plan"][-1]["status"] == "limited"


def test_open_topics_get_a_socratic_frame_from_any_syllabus(client):
    sid = session(client, excerpt_id="cs3100_algorithms_systems", language_mode="en_only")
    turn = agent(client, sid, "Could you explain what caused the French Revolution?", concept_id="p_value")
    artifact = turn["study_artifact"]
    assert turn["decision"] == "allow" and turn["concept_card"] is None
    assert artifact["kind"] == "open_topic" and artifact["topic_id"] == "history" and artifact["status"] == "ready"
    assert artifact["discipline"]["id"] == "general" and len(artifact["checkpoints"]) == 3
    assert "Open-topic study frame · History & Historical Argument" in turn["response"]
    assert turn["response"].endswith(artifact["checkpoints"][0]["en"]) and not CJK.search(turn["response"])
    # With "General / Any Major" picked, a preselected concept from another major is not applied.
    turn = agent(client, sid, "Could you explain the main idea of this week's reading?", concept_id="p_value",
                 discipline="general")
    assert turn["study_artifact"]["topic_id"] == "any_topic" and turn["concept_card"] is None
    receipt = client.post("/api/disclosure/receipt", json={"session_id": sid}).json()
    assert receipt["verifier_status"] == "no_leakage_detected_by_verifier_v1"


def test_multi_major_concepts_never_cross_the_handoff(client):
    reply = client.post("/api/handoff/export-concepts", json={"concept_ids": ["big_o_amortized"]})
    assert reply.status_code == 422
    assert client.post("/api/handoff/export-concepts", json={"concept_ids": ["p_value"]}).status_code == 200
    assert client.post("/api/agent/turn", json={"session_id": session(client, excerpt_id="cs3100_algorithms_systems"),
                       "message": "hi", "discipline": "astrology"}).status_code == 422


def test_live_provider_turn_on_a_multi_major_concept_is_verified(client, monkeypatch):
    requests = []
    safe = "Which sequence of operations are you averaging over?"

    @asynccontextmanager
    async def stream(_, method, url, **kw):
        requests.append(kw)
        yield httpx.Response(200, request=httpx.Request("POST", url), json={
            "choices": [{"message": {"content": safe}}], "usage": {"completion_tokens": 4}})
    monkeypatch.setattr(httpx.AsyncClient, "stream", stream)
    sid = session(client, excerpt_id="cs3100_algorithms_systems")
    headers = {"X-LLM-Base-URL": "http://127.0.0.1:11434/v1", "X-LLM-Model": "local/demo"}
    turn = agent(client, sid, "Explain amortized analysis", headers=headers, discipline="cs_systems")
    assert turn["mode"] == "live_llm" and turn["verification_status"] == "verified_llm" and turn["response"] == safe
    context = json.loads(requests[0]["json"]["messages"][1]["content"])
    assert context["concept"] == "big_o_amortized" and context["discipline"] == "cs_systems"
    assert turn["study_artifact"]["status"] == "ready"


def test_mcp_turn_accepts_multi_major_concepts():
    reply = MCPServer().handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
        "name": "evaluate_monitor_turn", "arguments": {"excerpt_id": "ebio2070_cell_biology", "assessment_id": "hw_03",
                                                        "message": "Explain enzyme kinetics", "concept_id": "michaelis_menten"}}})
    result = reply["result"]
    assert result["isError"] is False
    assert result["structuredContent"]["concept_card"]["term"] == "Michaelis-Menten Enzyme Kinetics"


# ------------------------------------------------------------------ deployment and downstream skill

def test_deployment_manifests():
    docker = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.11-slim" in docker and "EXPOSE 8000" in docker and "/api/health" in docker
    assert "uvicorn syllabusguard.api:app --host 0.0.0.0 --port ${PORT:-8000}" in docker
    assert "healthCheckPath: /api/health" in (ROOT / "render.yaml").read_text(encoding="utf-8")
    railway = json.loads((ROOT / "railway.json").read_text(encoding="utf-8"))
    assert railway["build"]["builder"] == "DOCKERFILE" and railway["deploy"]["healthcheckPath"] == "/api/health"
    env = (ROOT / ".env.example").read_text(encoding="utf-8")
    for needle in ("deepseek-flash", "dashscope", "moonshot", "bigmodel", "api.openai.com", "openrouter",
                   "generativelanguage", "11434", "SYLLABUSGUARD_BASE_URL", "SYLLABUSGUARD_MODEL",
                   "SYLLABUSGUARD_API_KEY"):
        assert needle in env, needle
    assert not re.search(r"^SYLLABUSGUARD_API_KEY=\S", env, re.M)


def test_agent_skill_package():
    skill = ROOT / "skills/syllabusguard-tutor"
    text = (skill / "SKILL.md").read_text(encoding="utf-8")
    front = text.split("---\n")[1]
    assert re.search(r"^name: syllabusguard-tutor$", front, re.M) and "description:" in front
    description = front.split("description:")[1].split("\ncompatibility:")[0]
    assert 0 < len(" ".join(description.split())) <= 1024
    compatibility = re.search(r"^compatibility: \[(.+)\]$", front, re.M).group(1)
    assert {"claude-code", "cursor", "codex", "gemini-cli", "antigravity", "openclaw"} == {
        c.strip() for c in compatibility.split(",")}
    for tool in ("parse_syllabus_policy", "evaluate_monitor_turn", "generate_disclosure_receipt", "/api/agent/turn",
                 "study_artifact", "python -m syllabusguard.mcp_server"):
        assert tool in text, tool
    server = json.loads((skill / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]["syllabusguard"]
    assert server["command"] == "python" and server["args"] == ["-m", "syllabusguard.mcp_server"]
    tools = MCPServer().handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]
    assert len(tools) == 9 and all(t["name"] in text for t in tools)
