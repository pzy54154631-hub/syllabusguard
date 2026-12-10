"""Exercise memory and reflection through the same monitored turn the SPA uses."""
from concurrent.futures import ThreadPoolExecutor
from itertools import permutations
import json
import re
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from syllabusguard import agent_runtime, service
from syllabusguard.api import create_app
from syllabusguard.workflow_memory import BRIDGE, CAMPUS, OFFICE, POLICY, PROBE, WorkflowMemory


BASE = "/api/agent/workflows"
PRIVATE = "private-student-marker-939"
SYLLABUS = "Never use AI for final answers. AI conceptual explanations and guiding questions are permitted."
CRITERIA = {"socratic_scaffolding", "conceptual_bridge", "policy_alignment", "study_artifact_ready"}


@pytest.fixture
def client():
    return TestClient(create_app())


def session(client, policy=SYLLABUS):
    response = client.post("/api/session", json={"text": policy, "assessment_id": "hw", "source_confirmed": True})
    assert response.is_success
    return response.json()["session_id"]


def turn(client, sid, message="Explain Bayes"):
    response = client.post("/api/agent/turn", json={"session_id": sid, "message": message})
    assert response.is_success, response.text
    return response.json()


def test_induction_reuse_private_projection_export_and_delete(client, monkeypatch):
    monkeypatch.delenv("SYLLABUSGUARD_MODEL", raising=False)
    seeds = client.get(BASE).json()["workflows"]
    assert len(seeds) == 4 and all(r["source"] == "seeded" and r["uses"] == 0 for r in seeds)
    sid = session(client, SYLLABUS + " Internal syllabus marker 172.")
    first = turn(client, sid, "Explain Bayes. " + PRIVATE)
    assert first["workflow_used"]["id"] == "wf_policy_first_socratic_bridge"
    learned = first["workflow_induced"]
    assert learned["source"] == "online_induced" and learned["uses"] == 1
    assert learned["tool_sequence"] == [t["name"] for t in first["tool_trace"]]
    assert "[CONCEPT]" in " ".join(learned["parameterized_steps_en"])
    second = turn(client, sid, "Explain Bayes again")
    assert second["workflow_used"]["id"] == learned["id"] and second["workflow_induced"] is None
    catalog = client.get(BASE).json()["workflows"]
    assert len(catalog) == 5 and next(r for r in catalog if r["id"] == learned["id"])["uses"] == 2
    path = BASE + "/" + learned["id"]
    export = client.get(path + "/skill").json()
    assert export["workflow_id"] == learned["id"] and export["filename"] == "SKILL.md"
    header, body = export["markdown"].removeprefix("---\n").split("\n---\n", 1)
    # Frontmatter uses the YAML subset of a plain slug and a JSON-quoted string.
    name, description = header.splitlines()
    assert re.fullmatch(r"name: [a-z0-9-]+", name)
    assert json.loads(description.removeprefix("description: ")) == learned["description_en"]
    assert "## MCP tool sequence" in body and "evaluate_monitor_turn" in body
    assert all(t in body for t in learned["tool_sequence"])
    for private in (PRIVATE, "Internal syllabus marker", "Bayes", SYLLABUS):
        assert private not in json.dumps(catalog) + export["markdown"]
    assert client.delete(BASE + "/" + seeds[0]["id"]).status_code == 400
    assert client.delete(path).is_success
    assert client.delete(path).status_code == client.get(path + "/skill").status_code == 404


def trace(*names):
    return [{"name": name, "permitted": True, "facts": {"api_key": PRIVATE}, "summary": PRIVATE} for name in names]


def test_memory_bounds_and_concurrent_deduplication():
    memory = WorkflowMemory()

    def induce(tools):
        return memory.induce_from_turn(PRIVATE, "allow", "concept_explanation", trace(*tools))

    with ThreadPoolExecutor(4) as workers:
        created = list(workers.map(induce, [(POLICY, BRIDGE, PROBE)] * 12))
    assert sum(r is not None for r in created) == 1
    assert memory.list()[-1].uses == 12 and memory.list()[-1].discipline == "general"
    for tools in permutations((POLICY, BRIDGE, PROBE, OFFICE, CAMPUS), 3):
        induce(tools)
    entries = memory.list()
    assert len(entries) == 24 and sum(r.source == "online_induced" for r in entries) == 20
    assert PRIVATE not in repr(entries)
    for invalid in (trace(PROBE), trace(POLICY, PRIVATE), [{"name": OFFICE, "permitted": False}, *trace(PROBE)]):
        assert memory.induce_from_turn("general", "allow", "concept_explanation", invalid) is None
    assert memory.list() == entries


def test_retrieval_matches_intent_policy_and_language():
    memory = WorkflowMemory()
    for msg, expected in (("准备答疑提问", OFFICE), ("Check my mastery", PROBE), ("Compare notation", BRIDGE)):
        recipes = memory.retrieve(msg, "cs_systems", "allow")
        assert len(recipes) == 2 and recipes[0].tool_sequence[-1] == expected
    assert memory.retrieve("office hours", "general", "abstain")[0].id == "wf_ambiguous_policy_clarification"
    assert memory.retrieve("check mastery", "math_ds", "deny") == []


@pytest.mark.parametrize("policy,decision", [
    (SYLLABUS, "allow"), ("All AI assistance is prohibited.", "deny"), ("Class meets on Mondays.", "abstain"),
])
def test_review_scores_visible_criteria_and_respects_ruling(client, monkeypatch, policy, decision):
    monkeypatch.delenv("SYLLABUSGUARD_MODEL", raising=False)
    result = turn(client, session(client, policy))
    review = result["critic_review"]
    flags = {c["id"]: c["passed"] for c in review["criteria"]}
    assert result["decision"] == decision and set(flags) == CRITERIA
    assert flags["policy_alignment"] and sum(flags.values()) == review["score_after"]
    assert review["max_score"] == 4 and review["summary_en"] and review["summary_zh"]
    if decision == "allow":
        assert review["score_after"] == 4
    else:
        assert not flags["conceptual_bridge"] and not review["refined"]
        assert result["tool_trace"] == [] and result["workflow_induced"] is None
        assert result["study_artifact"]["status"] == "withheld"
        assert "focus_checkpoint" not in result["study_artifact"]


@pytest.mark.parametrize("reject_edit", [False, True])
def test_live_guidance_and_critic_verification(client, monkeypatch, reject_edit):
    sid = session(client)
    monkeypatch.delenv("SYLLABUSGUARD_MODEL", raising=False)
    learned = turn(client, sid)["workflow_induced"]
    prompt_log, checked = [], []
    safe = "What assumption would you check first?"

    def chat(messages, **kwargs):
        prompt_log.append(messages[0]["content"])
        return SimpleNamespace(content=safe, tool_calls=[])

    fake = SimpleNamespace(model="fixture", api_key=PRIVATE, chat=chat)
    monkeypatch.setattr(service, "provider_client", lambda headers: fake)
    original = agent_runtime.verify_candidate_response

    def verify(text, allowed, exercise=None, **scope):
        checked.append((text, allowed, scope))
        if reject_edit and text != safe:
            return "action_scope"
        return original(text, allowed, exercise, **scope)

    monkeypatch.setattr(agent_runtime, "verify_candidate_response", verify)
    result = turn(client, sid)
    artifact, review = result["study_artifact"], result["critic_review"]
    assert learned["parameterized_steps_en"][0] in prompt_log[0] and learned["name_en"] in prompt_log[0]
    assert result["workflow_used"]["id"] == learned["id"] and result["response"] == safe
    assert result["verification_status"] == "verified_llm"
    assert review["score_before"] == 3 and review["refined"] is not reject_edit
    assert review["score_after"] == (3 if reject_edit else 4)
    changes = [text for text, allowed, scope in checked if text != safe
               and "concept_explanation" in allowed and scope["action"] == "concept_explanation"]
    assert changes
    if reject_edit:
        assert "focus_checkpoint" not in artifact and changes[0] not in artifact["markdown"]
    else:
        assert artifact["focus_checkpoint"]["en"] in changes and changes[0] in artifact["markdown"]
