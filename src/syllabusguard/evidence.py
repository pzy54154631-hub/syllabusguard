"""Provenance and observable monitor decisions."""
from hashlib import sha256
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt

State = Literal["unknown", "allow-supported", "deny-supported", "conflicting"]
Authority = Literal["institution", "course_syllabus", "assessment_prompt", "instructor_clarification", "product_charter"]
Effect = Literal["allow", "deny", "abstain"]
Offset = Annotated[StrictInt, Field(ge=0)]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class EvidenceRecord(Record):
    evidence_id: str
    source_hash: str
    document_id: str


def source_namespace(authority, document_id, assessment_id, digest):
    return sha256(f"{authority}|{document_id}|{assessment_id}|{digest}".encode()).hexdigest()[:16]


class PolicyEvidence(EvidenceRecord):
    page: StrictInt | None = None
    character_span: tuple[Offset, Offset] | None = None
    quote: str
    effective_date: str | None = None
    authority: Authority
    extraction_status: State


class DecisionTrace(Record):
    request_text: str = ""
    action: str | None
    decision: Effect
    evidence_state: State
    evidence_ids: list[str]
    reason: str
    response: str
    components: list[str] = Field(default_factory=list)
    obligations: list[str] = Field(default_factory=list)
    clarification_email: str | None = None
