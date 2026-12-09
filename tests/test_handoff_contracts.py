import json
from pathlib import Path

import jsonschema
import pytest
from pydantic import ValidationError

from syllabusguard.policy_parser import parse_text
from syllabusguard.schemas import PublicConceptHandoff, SharedProfileImport
from syllabusguard.tutor_agent import TutorAgent

ROOT=Path(__file__).resolve().parents[1]
PREFS=dict(schema_version="1.0.0",created_at="2025-01-01T10:00:00Z",ui_language="zh-CN",
           bilingual_mode="bilingual_bridge")
PROFILE=dict(**PREFS,expires_at="2099-01-01T10:00:00Z",consent_scopes=["presentation_preferences"])
HANDOFF=dict(**PREFS,concept_ids=["p_value"])


@pytest.mark.parametrize("key",["gpa","traits","big_five","self_regulation","archetype","budget","finances",
                                "visa","school_list","simulation_results"])
def test_import_rejects_private_data(key):
    with pytest.raises(ValidationError):
        SharedProfileImport(**PROFILE,**{key:1})


@pytest.mark.parametrize("key",["homework","syllabus_clauses","submissions","grades","bkt_priors",
                                "mastery_prior","p_lt","assignment_text","syllabus_text"])
def test_handoff_forbids_classroom_context(key):
    with pytest.raises(ValidationError):
        PublicConceptHandoff(**HANDOFF,**{key:"private"})


def test_models_validate_against_wire_schemas():
    for name,model,payload in [("shared_profile_import",SharedProfileImport,PROFILE),
                               ("public_concept_handoff",PublicConceptHandoff,HANDOFF)]:
        schema=json.loads((ROOT/f"schemas/{name}.schema.json").read_text(encoding="utf-8"))
        assert set(model.model_fields)==set(schema["properties"])
        jsonschema.Draft202012Validator(schema, format_checker=jsonschema.FormatChecker()).validate(
            model(**payload).model_dump(mode="json"))
        for field in schema["required"]:
            with pytest.raises(ValidationError):
                model(**{k:v for k,v in payload.items() if k!=field})


def test_public_handoff_schema_matches_agreed_companion_bytes():
    from hashlib import sha256
    schema = (ROOT / "schemas/public_concept_handoff.schema.json").read_bytes()
    # The schema is shared across operating systems with LF wire bytes.
    assert sha256(schema.replace(b"\r\n", b"\n")).hexdigest() == "440005827991c33c6de5c537d8e06b0917d71ab51d2e7cc108f0ba9c81928d6c"


@pytest.mark.parametrize("extra",[{"weekly_study_hours":"20"},{"weekly_study_hours":True},{"target_term":None},
                                  {"planned_courses":[{"code":"X","title":"Y","status":"planned","grade":4}]}])
def test_optional_and_nested_types(extra):
    with pytest.raises(ValidationError):
        SharedProfileImport(**PROFILE,**extra)


def test_export_physical_projection_and_coarse_id_registry():
    a=TutorAgent(parse_text("Classified section: draft outline."),"private-assessment",profile=PROFILE)
    a.learn("My homework contains private material")
    handoff=a.export_concepts(["p_value"],target_roles=["data_scientist"],international_overlay_enabled=True)
    assert set(handoff)==set(PublicConceptHandoff.model_fields)
    assert handoff["bilingual_mode"]=="bilingual_bridge" and "private" not in json.dumps(handoff)
    with pytest.raises(ValueError):
        a.export_concepts(["secret_homework_looks_like_an_id"])
    with pytest.raises(ValueError):
        a.export_concepts(["p_value"],grades=[4])


def test_public_export_accepts_exactly_the_glossary_and_canonical_ids():
    from syllabusguard.glossaries import concept_ids
    public = sorted(concept_ids() | {"hypothesis_testing_power", "svd_conditioning_projection",
                                     "gradients_taylor_approximation"})
    assert len(public) == 19
    assert TutorAgent(parse_text(""), "hw").export_concepts(public)["concept_ids"] == public
    with pytest.raises(ValidationError):
        PublicConceptHandoff(**{**HANDOFF, "concept_ids": ["unregistered_concept"]})


@pytest.mark.parametrize("contract,invalid", [
    ("import", {"bilingual_mode": "sentinel"}), ("import", {"planned_courses": [{"code": "X", "title": "Y",
                                                                                  "status": "sentinel"}]}),
    ("import", {"sentinel": "sentinel"}), ("export", {"target_roles": ["sentinel"]}),
    ("export", {"concept_ids": ["sentinel"]}), ("export", {"sentinel": "sentinel"}),
])
def test_rejected_handoff_never_echoes_values_in_rest_or_rpc(contract, invalid):
    from fastapi.testclient import TestClient
    from syllabusguard.api import create_app
    from syllabusguard.mcp_server import MCPServer

    secret = "audit_private_value_49075"
    invalid = json.loads(json.dumps(invalid).replace("sentinel", secret))
    if contract == "import":
        payload = {**PROFILE, **invalid}
        route, tool, args = "import-profile", "import_shared_profile", {"profile": payload}
    else:
        payload = {"concept_ids": ["p_value"], **invalid}
        route, tool, args = "export-concepts", "export_public_concept_handoff", payload
    http = TestClient(create_app()).post("/api/handoff/" + route, json=payload)
    rpc = MCPServer().handle_line(json.dumps({"jsonrpc": "2.0", "method": "tools/call", "id": 9,
                                             "params": {"name": tool, "arguments": args}}))
    assert http.status_code == 422 and secret not in http.text
    assert secret not in rpc and json.loads(rpc)["result"]["isError"]
    for errors in (http.json()["detail"], json.loads(rpc)["result"]["structuredContent"]["error"]):
        assert errors and all(set(e) == {"loc", "type"} for e in errors)
        assert all(e["type"] in {"extra_forbidden", "invalid_type", "schema_violation"} for e in errors)
