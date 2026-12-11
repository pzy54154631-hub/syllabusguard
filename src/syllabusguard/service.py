"""Transport-neutral use cases shared by the REST API, the MCP server and the CLI.

Every front end calls the same functions, so a ruling cannot depend on the transport.
Sessions are owned by the serving process. Clients hold an opaque identifier only.
"""
import base64
import binascii
from collections import Counter, OrderedDict
from contextlib import closing, contextmanager, nullcontext
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime, timezone
from functools import lru_cache
import hashlib
from importlib import metadata
import json
import os
import re
import sqlite3
from pathlib import Path
import secrets
import sysconfig
from threading import RLock
from typing import Literal, get_args

import jsonschema
from pydantic import BaseModel, ConfigDict, Field, StrictBool, ValidationError, model_validator

from .disclosure import create_receipt, render_receipt
from .glossaries import (COMMUNITY, discipline_of, disciplines, lookup, major_concept_ids, open_topics,
                         public_concept_ids, school_pack)
from .learner_models import PFA, ConstrainedBKT
from .llm_client import STEPS, OpenAICompatibleClient, ProviderError
from .office_hours import PROCEDURAL_QUESTION, clarification_email, coach_question
from .reference_monitor import ComponentLedger
from .policy_dsl import PRODUCT_CHARTER, resolve
from .policy_parser import DocumentBudgetExceeded, MAX_UPLOAD_TEXT_CHARS, decode_pages, parse_pages, parse_text
from .schemas import (ACTION_ORDER, MAX_LAB_MESSAGE_CHARS, MAX_LAB_TURNS, Action, Assessment, BilingualParityRequest,
                      ConceptID, Language, PolicyDSL, PublicConceptID, PublicConceptHandoff, Probability,
                      RedTeamArchetype, RedTeamRequest, ResponseEvent, SharedProfileImport)
from .tutor_agent import TutorAgent, reviewed_card
from .workflow_memory import WorkflowMemory, export_skill_markdown
from .workspace_store import WorkspaceStore

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE_STATES = ("unknown", "allow-supported", "deny-supported", "conflicting")
LANGUAGE_MODES = get_args(Language)
UILanguage = Literal["en-US", "zh-CN"]
Role = Literal["data_scientist", "ml_engineer", "quant_analyst", "software_engineer",
               "research_assistant", "undecided"]
# Demo entry points: five canonical syllabus situations, and one that permits guided hints.
FEATURED = {
    "strict_ban_ap_math": "Strict ban",
    "conditional_ds_with_disclosure": "Conditional use with disclosure",
    "assignment_override_exception": "Assignment override",
    "silent_absent_ai_policy": "Silent syllabus",
    "contradictory_syllabus_clauses": "Contradictory clauses",
    "calc_hints": "Guided hints, no final answers",
}
DEMO_ASSESSMENT_TYPES = {"conditional_ds_with_disclosure": "lab", "contradictory_syllabus_clauses": "lab",
                         "assignment_override_exception": "project"}
# What the export boundary holds back. The exporter never receives these values.
# Uploaded syllabus files. The text limit matches what a pasted syllabus may hold.
MAX_UPLOAD_BYTES = 5 * 1024 * 1024
UPLOAD_KINDS = {".pdf": "pdf", ".md": "markdown", ".markdown": "markdown", ".txt": "text"}
NEVER_EXPORTED = ("homework and assignment text", "syllabus clauses and policy evidence", "student submissions",
                  "grades", "BKT and PFA mastery estimates", "chat turns and monitor decisions",
                  "disclosure receipts")

try:
    VERSION = metadata.version("syllabusguard")
except metadata.PackageNotFoundError:  # running from a source checkout
    VERSION = "0.1.0"


class ServiceError(Exception):
    """A request the service refuses. `status` follows HTTP semantics for every transport."""
    status = 400

    def __init__(self, detail):
        super().__init__(detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False))
        self.detail = detail


class InvalidRequest(ServiceError):
    status = 422


class NotFound(ServiceError):
    status = 404


class Conflict(ServiceError):
    status = 409


class PayloadTooLarge(ServiceError):
    status = 413


class UnsupportedMedia(ServiceError):
    status = 415


class ContractBreach(ServiceError):
    """The service produced something its own export contract forbids. Nothing is released."""
    status = 500


def resource(*parts) -> Path:
    """Locate bundled data in a source checkout, then in an installed distribution."""
    local = ROOT.joinpath(*parts)
    if local.exists():
        return local
    return Path(sysconfig.get_path("data"), "share", "syllabusguard", *parts)


# --------------------------------------------------------------------------- wire models

class Wire(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PolicySource(Wire):
    """Pasted text, a bundled excerpt, or an opaque reference to an uploaded document."""
    text: str | None = Field(None, min_length=1, max_length=MAX_UPLOAD_TEXT_CHARS)
    upload_id: str | None = Field(None, min_length=1, max_length=120)
    excerpt_id: str | None = Field(None, max_length=120)
    course_id: str | None = Field(None, max_length=120)
    institution_id: str | None = Field(None, max_length=120)
    assessment_id: str | None = Field(None, max_length=120)
    assessment_type: Assessment | None = None
    source_confirmed: StrictBool = False


class ParseRequest(PolicySource):
    pass


class UploadOptions(Wire):
    """Context sent with an uploaded syllabus file."""
    course_id: str | None = Field(None, max_length=120)
    institution_id: str | None = Field(None, max_length=120)
    assessment_id: str | None = Field(None, max_length=120)
    assessment_type: Assessment | None = None
    source_confirmed: StrictBool = False


class ParseFileRequest(UploadOptions):
    """A syllabus file carried as base64 in JSON. A multipart upload sends the same fields."""
    filename: str = Field(min_length=1, max_length=255)
    content_base64: str = Field(min_length=1)


class LearnerPolicySource(PolicySource):
    learner_id: str | None = Field(None, min_length=1, max_length=120)


class SessionRequest(LearnerPolicySource):
    language_mode: Language | None = None


class ConceptCardRequest(PolicySource):
    session_id: str | None = None
    concept_id: ConceptID
    language_mode: Language | None = None


class TurnRequest(LearnerPolicySource):
    session_id: str | None = None
    message: str = Field(min_length=1, max_length=4000)
    language_mode: Language | None = None
    concept_id: ConceptID | None = None


class DiagnoseRequest(Wire):
    session_id: str
    event: ResponseEvent


class EvsiRequest(Wire):
    session_id: str
    prior: list[Probability] | None = Field(None, min_length=2, max_length=2, description=(
        "Two probabilities summing to 1. With an omitted or null prior, supply both learner_id and "
        "concept_id to derive BKT mastery. Omitting either identifier gives a uniform prior."))
    learner_id: str | None = Field(None, description="Together with concept_id, selects mastery for an omitted prior.")
    concept_id: ConceptID | None = Field(None, description="Together with learner_id, selects mastery for an omitted prior.")

    @model_validator(mode="after")
    def _distribution(self):
        if self.prior is not None and abs(sum(self.prior) - 1) > 1e-6:
            raise ValueError("prior must hold two probabilities that sum to 1")
        return self


class CoachRequest(PolicySource):
    session_id: str | None = None
    question: str | None = Field(None, min_length=1, max_length=2000)
    attempted_step: str = Field("", max_length=2000)
    assumption: str = Field("", max_length=2000)
    concept_id: ConceptID | None = None
    language_mode: Language | None = None
    action: Action | None = None

    @model_validator(mode="after")
    def _something_to_draft(self):
        if not (self.question or self.session_id or self.text or self.excerpt_id or self.upload_id):
            raise ValueError("Provide a question to coach, or a syllabus to draft a clarification for")
        return self


class ReceiptRequest(LearnerPolicySource):
    session_id: str | None = None
    messages: list[str] | None = Field(None, max_length=200)
    language_mode: Language | None = None


class ExportRequest(Wire):
    """The complete export allowlist. Any other key is rejected before the exporter runs."""
    concept_ids: list[PublicConceptID] = Field(max_length=200)
    target_roles: list[Role] | None = None
    international_overlay_enabled: StrictBool | None = None
    ui_language: UILanguage | None = None
    bilingual_mode: Language | None = None
    session_id: str | None = None


def safe_errors(errors):
    details = []
    for e in errors:
        loc, kind = list(e["loc"]), e["type"]
        if kind == "extra_forbidden":
            # Unknown property names are untrusted content as well.
            loc[-1:] = ["<extra>"]
        elif kind.endswith("_type"):
            kind = "invalid_type"
        else:
            kind = "schema_violation"
        details.append({"loc": loc, "type": kind})
    return details


def validation_details(error: ValidationError):
    return safe_errors(error.errors(include_url=False, include_input=False, include_context=False))


def validated(model, arguments):
    """Validate untrusted arguments from a non-HTTP transport."""
    try:
        return model.model_validate(arguments)
    except ValidationError as error:
        raise InvalidRequest(validation_details(error)) from None


# --------------------------------------------------------------------------- catalogs

@lru_cache
def _seed_document():
    path = resource("eval", "datasets", "policy_excerpts", "seed_excerpts.json")
    if not path.is_file():
        return ()
    rows = []
    for row in json.loads(path.read_text(encoding="utf-8"))["excerpts"]:
        expected = row.get("expected", {})
        kind = expected.get("assessment_type") or DEMO_ASSESSMENT_TYPES.get(row["excerpt_id"], "homework")
        # Reference annotations stay in the evaluation set. Only the demo context is served.
        rows.append({"excerpt_id": row["excerpt_id"], "course_id": row["course_id"],
                     "institution_id": row.get("institution_id"), "text": row["text"], "provenance": row["provenance"],
                     "label": FEATURED.get(row["excerpt_id"]), "featured": row["excerpt_id"] in FEATURED,
                     "demo_assessment_type": kind,
                     "demo_assessment_id": expected.get("assessment_id") or f"{kind}_01"})
    return tuple(rows)


def seed_excerpts():
    return deepcopy(list(_seed_document()))


@lru_cache
def _showcase_document():
    """Multi-major showcase syllabi. Served with the discipline catalog, apart from the seed set."""
    path = resource("eval", "datasets", "policy_excerpts", "multi_major_excerpts.json")
    if not path.is_file():
        return ()
    rows = []
    for row in json.loads(path.read_text(encoding="utf-8"))["excerpts"]:
        expected = row["expected"]
        rows.append({"excerpt_id": row["excerpt_id"], "course_id": row["course_id"],
                     "course_title": row["course_title"], "discipline": row["discipline"],
                     "institution_id": row.get("institution_id"), "text": row["text"],
                     "provenance": row["provenance"], "label": row["course_title"], "featured": False,
                     "demo_assessment_type": expected["assessment_type"],
                     "demo_assessment_id": expected["assessment_id"]})
    return tuple(rows)


def showcase_excerpts():
    return deepcopy(list(_showcase_document()))


def seed_excerpt(excerpt_id):
    for row in (*_seed_document(), *_showcase_document()):
        if row["excerpt_id"] == excerpt_id:
            return dict(row)
    raise NotFound(f"Unknown seed excerpt: {excerpt_id}")


def discipline_catalog(mode: Language = "en_only", discipline=None):
    """Majors the tutor covers, their concepts, and a one-click showcase syllabus for each."""
    if mode not in LANGUAGE_MODES:
        raise InvalidRequest(f"Unknown language mode: {mode}")
    excerpts = {row["excerpt_id"]: row for row in (*_seed_document(), *_showcase_document())}
    rows = []
    for entry in disciplines():
        if discipline not in (None, entry["id"]):
            continue
        ids = sorted(c for c in public_concept_ids() | major_concept_ids() if discipline_of(c) == entry["id"])
        concepts = []
        for concept_id in ids:
            card = lookup(concept_id, mode)
            concepts.append({k: card[k] for k in ("id", "en_term", "zh_term") if k in card})
        showcase = entry["showcase"]
        if showcase:
            excerpt = excerpts[showcase["excerpt_id"]]
            showcase = {**showcase, "course_id": excerpt["course_id"], "text": excerpt["text"],
                        "demo_assessment_type": excerpt["demo_assessment_type"],
                        "demo_assessment_id": excerpt["demo_assessment_id"]}
        rows.append({"id": entry["id"], "en_label": entry["en_label"], "zh_label": entry["zh_label"],
                     "concept_count": len(concepts), "concepts": concepts, "showcase": showcase,
                     "open_topic": entry["id"] == "general"})
    if discipline and not rows:
        raise NotFound(f"Unknown discipline: {discipline}")
    return {"mode": mode, "user_controlled": True, "disciplines": rows,
            "total_concepts": len(public_concept_ids() | major_concept_ids()),
            "open_topics": [{"id": t["id"], "en_label": t["en_label"], "zh_label": t["zh_label"]} for t in open_topics()],
            "showcase_excerpts": showcase_excerpts(),
            "handoff_note": "Only the 19 canonical math and data science concept IDs can be exported to Course2Skill."}


@lru_cache
def _glossary_books():
    books = (json.loads(p.read_text(encoding="utf-8")) for p in sorted((COMMUNITY / "glossaries").glob("*.json")))
    # The multi-major tutoring pack has its own endpoint, `/api/disciplines`.
    return tuple((book["domain"], book["title"], tuple(e["id"] for e in book["entries"]))
                 for book in books if "entries" in book)


def glossary_catalog(mode: Language = "en_only", concept_id=None, domain=None):
    """Community terminology in the display mode the reader selected."""
    if mode not in LANGUAGE_MODES:
        raise InvalidRequest(f"Unknown language mode: {mode}")
    books = [{"domain": d, "title": title,
              "entries": [lookup(i, mode) for i in ids if concept_id in (None, i)]}
             for d, title, ids in _glossary_books() if domain in (None, d)]
    books = [b for b in books if b["entries"]]
    for book in books:
        for entry in book["entries"]:
            # Subject-specific Office Hours examples are served by the policy-aware card.
            del entry["office_hours_phrase"]
    if (concept_id or domain) and not books:
        raise NotFound("No glossary entry matches the request")
    return {"mode": mode, "modes": list(LANGUAGE_MODES), "user_controlled": True, "glossaries": books}


def school_packs(school_id=None):
    ids = [json.loads(p.read_text(encoding="utf-8"))["school_id"]
           for p in sorted((COMMUNITY / "school_packs").glob("*.json")) if not p.name.startswith("_")]
    if school_id is not None:
        if school_id not in ids:
            raise NotFound(f"Unknown school pack: {school_id}")
        ids = [school_id]
    return {"school_packs": [school_pack(i) for i in ids]}


# --------------------------------------------------------------------------- policy

@dataclass(frozen=True)
class LoadedPolicy:
    policy: PolicyDSL
    course_id: str
    assessment_id: str
    assessment_type: str | None
    excerpt_id: str | None
    source_confirmed: bool


@dataclass(frozen=True)
class UploadedSource:
    name: str
    digest: str
    text: str
    offsets: tuple[int, ...]
    course_id: str
    institution_id: str | None

    def pages(self):
        ends = [offset - 2 for offset in self.offsets[1:]] + [len(self.text)]
        return [self.text[start:end] for start, end in zip(self.offsets, ends)]


class UploadCache:
    def __init__(self, capacity=32):
        self.capacity = capacity
        self.entries = OrderedDict()
        self.lock = RLock()

    def add(self, source):
        with self.lock:
            key = secrets.token_urlsafe(24)
            self.entries[key] = source
            if len(self.entries) > self.capacity:
                self.entries.popitem(last=False)
            return key

    def get(self, key):
        with self.lock:
            if key not in self.entries:
                raise NotFound("Unknown or expired upload. Upload the file again")
            self.entries.move_to_end(key)
            return self.entries[key]


_service_uploads = UploadCache()


def load_policy(source: PolicySource, uploads=_service_uploads) -> LoadedPolicy:
    try:
        return _load_policy(source, uploads)
    except DocumentBudgetExceeded as error:
        raise PayloadTooLarge(str(error)) from None


def _load_policy(source, uploads):
    if source.upload_id is not None:
        if source.excerpt_id is not None:
            raise InvalidRequest("An upload cannot be combined with a bundled excerpt")
        upload = uploads.get(source.upload_id)
        if source.text is not None and source.text != upload.text:
            raise InvalidRequest("Edited text needs to be submitted as a new policy source")
        course_id = source.course_id or upload.course_id
        policy = parse_pages(upload.pages(), upload.digest, document_id=upload.name, course_id=course_id,
                             institution_id=source.institution_id or upload.institution_id)
        if not source.source_confirmed:
            _withhold_unconfirmed(policy)
        return LoadedPolicy(policy, course_id, source.assessment_id or "", source.assessment_type, None,
                            source.source_confirmed)
    if (source.text is None) == (source.excerpt_id is None):
        raise InvalidRequest("Provide exactly one of `text` or `excerpt_id`")
    if source.excerpt_id is not None:
        row = seed_excerpt(source.excerpt_id)
        text, document_id = row["text"], row["excerpt_id"]
        course_id = source.course_id or row["course_id"]
        institution_id = source.institution_id or row["institution_id"]
        assessment_type = source.assessment_type or row["demo_assessment_type"]
        # The bundled identifier belongs to the bundled assessment type only.
        assessment_id = source.assessment_id or (
            row["demo_assessment_id"] if assessment_type == row["demo_assessment_type"] else "")
    else:
        text, document_id = source.text, "syllabus"
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]
        course_id, institution_id = source.course_id or f"pasted-{digest}", source.institution_id
        assessment_id, assessment_type = source.assessment_id or "", source.assessment_type
    policy = parse_text(text, document_id=document_id, course_id=course_id, institution_id=institution_id)
    confirmed = source.excerpt_id is not None or source.source_confirmed
    if not confirmed:
        _withhold_unconfirmed(policy)
    return LoadedPolicy(policy, course_id, assessment_id, assessment_type, source.excerpt_id, confirmed)


def _withhold_unconfirmed(policy: PolicyDSL):
    """A source nobody has confirmed is a preview: its quotes are shown and none of its rules apply."""
    for rule in policy.rules:
        rule.effect, rule.evidence_state = "abstain", "unknown"
        rule.explicit_override_ids = []
    for record in policy.evidence:
        record.extraction_status = "unknown"


def policy_report(policy: PolicyDSL, assessment_id="", assessment_type=None, *, attempt=False, stage=1):
    """Resolve each action and draft clarification for every executable abstention."""
    label = assessment_id or "this course"
    rows = []
    for action in ACTION_ORDER:
        r = resolve(policy, action, assessment_id, assessment_type, attempt=attempt, stage=stage)
        rows.append({"action": action, "evidence_state": r.state, "decision": r.decision, "reason": r.reason,
                     "evidence_ids": list(r.evidence_ids), "obligations": list(r.obligations),
                     "in_product_charter": action in PRODUCT_CHARTER,
                     "clarification_email": clarification_email(r.state, action, label, r.decision)})
    drafts = []
    for state in ("conflicting", "unknown", "allow-supported"):
        actions = [row["action"] for row in rows if row["evidence_state"] == state and row["decision"] == "abstain"]
        if actions:
            drafts.append({"evidence_state": state, "actions": actions,
                           "email": clarification_email(state, actions, label, "abstain")})
    return {
        "policy": policy.model_dump(mode="json"),
        "assessment": {"assessment_id": assessment_id, "assessment_type": assessment_type},
        "evidence_states": list(EVIDENCE_STATES),
        "actions": rows,
        "effective_actions": [row["action"] for row in rows if row["decision"] == "allow"],
        "product_charter": [a for a in ACTION_ORDER if a in PRODUCT_CHARTER],
        "abstaining_actions": [row["action"] for row in rows if row["decision"] == "abstain"],
        "needs_clarification": bool(drafts),
        "clarification_email": clarification_email(drafts[0]["evidence_state"],
            [action for draft in drafts for action in draft["actions"]], label, "abstain") if drafts else None,
        "clarification_drafts": drafts,
    }


def parse_policy(request: ParseRequest, uploads=_service_uploads):
    loaded = load_policy(request, uploads)
    report = policy_report(loaded.policy, loaded.assessment_id, loaded.assessment_type)
    report["excerpt_id"] = loaded.excerpt_id
    report["source_confirmed"] = loaded.source_confirmed
    return report


def decode_upload(content_base64: str) -> bytes:
    if len(content_base64) > 4 * (MAX_UPLOAD_BYTES // 3 + 1):
        raise PayloadTooLarge("The file is larger than the 5 MB upload limit")
    try:
        return base64.b64decode(content_base64, validate=True)
    except (binascii.Error, ValueError):
        raise InvalidRequest("`content_base64` is not valid base64") from None


def _upload_name(filename: str) -> str:
    """Keep a display name only. The client's path and unusual characters never reach the disk."""
    name = re.split(r"[\\/]", filename)[-1].strip()
    name = re.sub(r"[^\w.() -]", "_", name)
    suffix = Path(name).suffix
    if suffix.lower() not in UPLOAD_KINDS:
        raise UnsupportedMedia("Upload a .pdf, .md or .txt syllabus")
    stem = name[:-len(suffix)]
    return stem[:120 - len(suffix)] + suffix


def parse_upload(filename: str, content: bytes, *, uploads=_service_uploads, course_id=None, institution_id=None, assessment_id=None,
                 assessment_type=None, source_confirmed=False):
    """Parse an uploaded PDF, Markdown or text syllabus into the same report as pasted text.

    Cache only the decoded source. An unconfirmed upload is a preview and applies no rule.
    """
    name = _upload_name(filename)
    suffix = Path(name).suffix.lower()
    kind = UPLOAD_KINDS[suffix]
    if not content:
        raise InvalidRequest("The uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise PayloadTooLarge("The file is larger than the 5 MB upload limit")
    if kind == "pdf" and b"%PDF-" not in content[:1024]:
        raise InvalidRequest("The file is named .pdf but is not a PDF document")
    if kind != "pdf" and b"\x00" in content:
        raise InvalidRequest("Markdown and text uploads must be UTF-8 text")
    digest = hashlib.sha256(content).hexdigest()
    course_id = course_id or f"uploaded-{digest[:12]}"
    try:
        pages = decode_pages(content, suffix)
        policy = parse_pages(pages, digest, document_id=name, course_id=course_id, institution_id=institution_id)
    except DocumentBudgetExceeded as error:
        raise PayloadTooLarge(str(error)) from None
    except UnicodeDecodeError:
        raise InvalidRequest("Markdown and text uploads must be UTF-8 text") from None
    except ValueError:
        raise InvalidRequest("The document could not be read. It may be damaged or password-protected") from None
    text = "\n\n".join(pages)
    if not text.strip():
        raise InvalidRequest("No selectable text was found. A scanned PDF needs OCR first, "
                             "or paste the policy section as text")
    if not source_confirmed:
        _withhold_unconfirmed(policy)
    offsets, cursor = [], 0
    for index, page in enumerate(pages, 1):
        offsets.append({"page": index, "offset": cursor, "characters": len(page)})
        cursor += len(page) + 2
    report = policy_report(policy, assessment_id or "", assessment_type)
    report.update(
        upload_id=uploads.add(UploadedSource(name, digest, text, tuple(p["offset"] for p in offsets),
                                             course_id, institution_id)),
        excerpt_id=None, source_confirmed=bool(source_confirmed),
        file={"name": name, "kind": kind, "bytes": len(content), "sha256": digest,
              "page_count": len(pages), "characters": len(text)},
        # Evidence spans index each page. `offset` places that page inside `extracted_text`.
        pages=offsets, extracted_text=text)
    return report


# --------------------------------------------------------------------------- sessions

@lru_cache
def _learner_templates():
    """Population parameters fitted by EM on the bundled synthetic logs. No student data."""
    path = resource("eval", "datasets", "synthetic_learner_logs.json")
    if not path.is_file():
        return ConstrainedBKT(), None, "default_bkt_parameters", None
    data = json.loads(path.read_text(encoding="utf-8"))
    train = [ResponseEvent(**{k: v for k, v in row.items() if k != "split"})
             for row in data["events"] if row["split"] == "train"]
    return ConstrainedBKT().fit(train), PFA().fit(train), "em_fit_on_bundled_synthetic_logs", data["provenance"]


@dataclass
class Session:
    session_id: str
    agent: TutorAgent
    pfa: PFA | None
    parameter_source: str
    parameter_provenance: str | None
    course_id: str
    excerpt_id: str | None
    created_at: str
    source_confirmed: bool
    learner_id: str | None = None
    workspace_id: str | None = None
    workspace_revision: int = 0
    discipline: str | None = None
    diagnostic_counts: dict = field(default_factory=dict)
    slide_deck: dict | None = None
    slide_basis: dict | None = None
    lock: RLock = field(default_factory=RLock)


def _new_session(loaded: LoadedPolicy, language_mode=None, *, ledger, exercise) -> Session:
    bkt, pfa, source, provenance = _learner_templates()
    agent = TutorAgent(loaded.policy, loaded.assessment_id, loaded.assessment_type,
                       learner_model=deepcopy(bkt), ledger=ledger, exercise=exercise)
    if language_mode:
        agent.bilingual_mode = language_mode
    return Session(secrets.token_urlsafe(16), agent, deepcopy(pfa), source, provenance,
                   loaded.course_id, loaded.excerpt_id, datetime.now(timezone.utc).isoformat(), loaded.source_confirmed)


class SQLiteComponentLedger(ComponentLedger):
    """Serialize the read, budget check and release across processes."""

    def __init__(self, path, key):
        super().__init__()
        self.path = path
        self.key = key
        self._active = False
        path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(path)) as db:
            db.execute("""CREATE TABLE IF NOT EXISTS hint_ledgers (
                learner TEXT, course TEXT, assessment TEXT, exercise TEXT, components TEXT NOT NULL,
                PRIMARY KEY (learner, course, assessment, exercise))""")

    @contextmanager
    def transaction(self):
        with self.lock:
            if self._active:
                yield
                return
            with closing(sqlite3.connect(self.path)) as db, db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("""SELECT components FROM hint_ledgers
                    WHERE learner=? AND course=? AND assessment=? AND exercise=?""", self.key).fetchone()
                previous = json.loads(row[0]) if row else []
                self.components = previous.copy()
                self._active = True
                try:
                    yield
                    if self.components != previous:
                        db.execute("INSERT OR REPLACE INTO hint_ledgers VALUES (?, ?, ?, ?, ?)",
                                   (*self.key, json.dumps(self.components)))
                finally:
                    self._active = False


class SessionStore:
    """Bounded in-memory session registry. The oldest session is evicted first."""

    def __init__(self, capacity=512, *, exercises=None, ledger_path=None, db_path=":memory:"):
        self.uploads = UploadCache()
        self.workspaces = WorkspaceStore(db_path)
        self.workflows = WorkflowMemory(self.workspaces)
        self._sessions = OrderedDict()
        # The existing learner/assessment ledger is shared with the CLI and MCP.
        # Changing workspace storage must never reset a learner's hint budget.
        self._ledger_path = ledger_path
        self._exercises = dict(exercises or {})
        self._capacity = capacity
        self._lock = RLock()

    def start(self, request: LearnerPolicySource, language_mode=None) -> Session:
        loaded = load_policy(request, self.uploads)
        if not loaded.assessment_id:
            raise InvalidRequest("A session needs the `assessment_id` it is scoped to")
        # The exercise binding is server-owned, including for transcript replays.
        exercise_id, exercise = self._exercises.get(loaded.assessment_id, ("default-exercise", None))
        learner_id = request.learner_id or f"anon-{secrets.token_hex(6)}"
        key = (learner_id, loaded.course_id, loaded.assessment_id, exercise_id)
        path = self._ledger_path or os.environ.get("SYLLABUSGUARD_LEDGER_PATH")
        ledger = SQLiteComponentLedger(Path(path) if path else Path.home() / ".syllabusguard" / "ledger.sqlite3", key)
        session = _new_session(loaded, language_mode, ledger=ledger, exercise=exercise)
        session.learner_id = learner_id
        return session

    def create(self, request: LearnerPolicySource, language_mode=None) -> Session:
        session = self.start(request, language_mode)
        return self._register(session)

    def _register(self, session):
        with self._lock:
            self._sessions[session.session_id] = session
            while len(self._sessions) > self._capacity:
                self._sessions.popitem(last=False)
        return session

    def close(self):
        with self._lock:
            self._sessions.clear()
            self.workspaces.close()

    def _start_workspace(self, fields):
        source = SessionRequest(text=fields["syllabus_text"], **{key: fields.get(key) for key in
            ("course_id", "institution_id", "assessment_id", "assessment_type", "learner_id", "source_confirmed")})
        session = self.start(source, fields["language_mode"])
        session.agent.ui_language = fields["ui_language"]
        session.discipline = fields["discipline"]
        return session

    def create_workspace(self, request):
        fields = request.model_dump()
        session = self._start_workspace(fields)
        fields.update(learner_id=session.learner_id, course_id=session.course_id)
        with self._lock:
            workspace = self.workspaces.create_workspace(**fields)
            session.workspace_id = workspace["workspace_id"]
            self._register(session)
        return {"workspace": workspace, "session": session_snapshot(session)}

    def _workspace_session(self, workspace_id):
        with self._lock:
            return next((s for s in self._sessions.values() if s.workspace_id == workspace_id), None)

    @contextmanager
    def _workspace_guard(self, workspace_id):
        """Hold a workspace's live session, then the registry.

        A session stays locked for a whole provider turn. Waiting for it while holding
        the registry lock would stall every other session's requests for that long.
        """
        while True:
            session = self._workspace_session(workspace_id)
            with session.lock if session else nullcontext():
                with self._lock:
                    if self._workspace_session(workspace_id) is session:
                        yield session
                        return

    def open_workspace(self, workspace_id):
        with self._workspace_guard(workspace_id) as session:
            with self.workspaces.transaction():
                workspace = self.workspaces.get_workspace(workspace_id)
                if workspace is None:
                    raise NotFound("Unknown workspace.")
                restore = session is None or session.workspace_revision != workspace["revision"]
                if restore:
                    releases = self.workspaces.load_releases(workspace_id)
                    events = self.workspaces.load_diagnostics(workspace_id)
                    evidence = self.workspaces.load_evidence(workspace_id)
                turns = self.workspaces.list_turns(workspace_id, limit=None)
                plans = self.workspaces.list_study_plans(workspace_id)
            if restore:
                if session:
                    del self._sessions[session.session_id]
                session = self._start_workspace(workspace)
                monitor = session.agent.monitor
                for record in releases:
                    monitor.restore_turn(record)
                for event in events:
                    diagnose(session, ResponseEvent.model_validate(event))
                for plan in plans:
                    monitor.record_obligations(plan["obligations"])
                for record in evidence:
                    if record["kind"] in AUXILIARY_REQUESTS:
                        record["request"] = AUXILIARY_REQUESTS[record["kind"]].model_validate(record["request"])
                    monitor.restore_evidence(record)
                session.workspace_id = workspace_id
                session.workspace_revision = workspace["revision"]
                self._register(session)
            return {"workspace": workspace, "session": session_snapshot(session),
                    "turns": turns, "study_plans": plans,
                    "next_diagnostic_sequence": session.agent.model.last.get(session.learner_id, -1) + 1}

    def delete_workspace(self, workspace_id):
        with self._workspace_guard(workspace_id) as session:
            if not self.workspaces.delete_workspace(workspace_id):
                raise NotFound("Unknown workspace.")
            if session:
                del self._sessions[session.session_id]
            return {"deleted": workspace_id}

    def bound_session(self, session_id, workspace_id):
        session = self.get(session_id)
        if workspace_id and session.workspace_id != workspace_id:
            raise InvalidRequest("Session does not belong to this workspace.")
        return session

    @contextmanager
    def workspace_operation(self, session):
        with session.lock:
            if session.workspace_id is None:
                yield
                return
            workspace = self.workspaces.get_workspace(session.workspace_id)
            if workspace is None:
                raise NotFound("Unknown workspace.")
            if workspace["revision"] != session.workspace_revision:
                raise Conflict("Reopen the workspace to continue its latest session.")
            try:
                yield
            except Exception:
                # An incomplete operation can already have altered the local monitor
                # or learner. Rebuild from committed evidence on the next open.
                session.workspace_revision = -1
                raise

    @contextmanager
    def workspace_commit(self, session):
        with self.workspaces.transaction():
            if not self.workspaces.advance_revision(session.workspace_id, session.workspace_revision):
                raise Conflict("Reopen the workspace to continue its latest session.")
            yield
        session.workspace_revision += 1

    @contextmanager
    def recorded_evidence(self, session):
        """Commit the concept cards, coaching and slide activity one operation adds to the receipt."""
        with session.lock:
            monitor = session.agent.monitor
            mark = monitor.evidence_mark()
            try:
                yield
                records = monitor.export_evidence(mark) if session.workspace_id else []
                if records:
                    with self.workspace_commit(session):
                        for record in records:
                            self.workspaces.save_evidence(session.workspace_id, record)
            except Exception:
                # A routine refusal changes nothing. Evidence that was recorded here but
                # never stored must be rebuilt from committed storage on the next open.
                if session.workspace_id and monitor.evidence_mark() != mark:
                    session.workspace_revision = -1
                raise

    def save_turn(self, session, turn):
        key = session.workspace_id
        if key is None:
            return
        record = session.agent.monitor.export_turn(turn["turn_index"])
        with self.workspace_commit(session):
            self.workspaces.append_turn(key, "user", turn["request_text"])
            self.workspaces.append_turn(key, "assistant", turn["response"], decision=turn["decision"],
                concept_id=record["concept_id"], critic_score=turn.get("critic_review", {}).get("score_after"),
                artifact_markdown=turn.get("study_artifact", {}).get("markdown"),
                telemetry=turn.get("telemetry"), release=record)
            self.workspaces.save_preferences(key, session.agent.bilingual_mode, session.agent.ui_language)

    def get(self, session_id) -> Session:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise NotFound("Unknown or expired session")
        return session

    def resolve(self, request, language_mode=None) -> Session:
        """Continue the named session, or open one from the policy source in the request."""
        if request.session_id:
            if request.text is not None or request.excerpt_id is not None or request.upload_id is not None:
                raise InvalidRequest("A session keeps its policy snapshot. Omit `text` and `excerpt_id`")
            return self.get(request.session_id)
        return self.create(request, language_mode)

    def __len__(self):
        with self._lock:
            return len(self._sessions)


# Request models behind each kind of auxiliary receipt evidence a workspace stores.
AUXILIARY_REQUESTS = {"concept_card": ConceptCardRequest, "office_hours": CoachRequest}


def session_snapshot(session: Session):
    with session.lock:
        monitor = session.agent.monitor
        state, turns = monitor.state, monitor.turns
        return {
            "session_id": session.session_id,
            "course_id": session.course_id,
            "excerpt_id": session.excerpt_id,
            "source_confirmed": session.source_confirmed,
            "created_at": session.created_at,
            "assessment": {"assessment_id": state.assessment_id, "assessment_type": monitor.assessment_type},
            "language_mode": session.agent.bilingual_mode,
            "ui_language": session.agent.ui_language,
            "state": state.model_dump(mode="json"),
            "assistance_stage": state.assistance_stage,
            "component_catalog": list(STEPS),
            "agent_endpoint": "/api/agent/turn",
            "turn_count": len(turns),
            "intercepted_turns": [i for i, t in enumerate(turns, 1) if t.decision != "allow"],
        }


def provider_client(headers, settings=None):
    if headers.get("x-llm-mode") == "offline":
        return None
    supplied = settings.model_dump(exclude_none=True) if settings else {}
    for key, header in (("base_url", "x-llm-base-url"), ("model", "x-llm-model"), ("api_key", "x-llm-api-key")):
        if header in headers:
            supplied[key] = headers[header]
    if supplied:
        if not supplied.get("base_url") or not supplied.get("model"):
            raise ProviderError("A provider URL and model are required.")
        client = OpenAICompatibleClient(**supplied, use_env=False)
    elif os.getenv("SYLLABUSGUARD_MODEL"):
        client = OpenAICompatibleClient()
    else:
        return None
    return client


def validate_agent_turn(store, request, client):
    content = [request.message, request.learner_id or "", request.concept_id or "", *(h.content for h in request.history)]
    if client and client.api_key and any(client.api_key in value for value in content):
        raise InvalidRequest("Credentials cannot be included in tutor content.")
    return store.bound_session(request.session_id, request.workspace_id)


def agent_turn(store, request, client, emit=None):
    from .agent_runtime import NeuroSymbolicTutorAgent
    session = validate_agent_turn(store, request, client)
    with store.workspace_operation(session):
        if session.discipline and request.discipline is None:
            request = request.model_copy(update={"discipline": session.discipline})
        turn = NeuroSymbolicTutorAgent(session, client, store.workflows).turn(request, emit)
        store.save_turn(session, turn)
        return {**turn, "workspace_id": session.workspace_id}


def study_plan(store, request):
    from .study_planner import build_multi_concept_study_plan
    session = store.bound_session(request.session_id, request.workspace_id)
    with store.workspace_operation(session):
        options = request.model_dump(exclude={"workspace_id", "session_id"})
        options.update(learner_id=request.learner_id or session.learner_id,
                       discipline=request.discipline or session.discipline,
                       ui_language=request.ui_language or session.agent.ui_language)
        plan = build_multi_concept_study_plan(session, **options)
        if session.workspace_id:
            with store.workspace_commit(session):
                store.workspaces.save_study_plan(session.workspace_id, plan)
        session.agent.monitor.record_obligations(plan["obligations"])
        return plan


def _slide_exports(deck):
    from .slide_deck import render_beamer_latex, render_marp_markdown
    return {"deck": deck, "marp_markdown": render_marp_markdown(deck), "beamer_latex": render_beamer_latex(deck)}


def generate_slide_deck(store, request):
    from .slide_deck import build_pmrc_slide_deck
    session = store.get(request.session_id)
    with store.recorded_evidence(session):
        return _slide_exports(build_pmrc_slide_deck(session, **request.model_dump(exclude={"session_id"})))


def refine_slide_deck(store, request, client=None):
    from .slide_deck import refine_slide_deck as refine
    session = store.get(request.session_id)
    with store.recorded_evidence(session):
        if (session.slide_deck is None or
                request.revision is not None and request.revision != session.slide_deck["revision"]):
            raise Conflict("Load the current slide deck before editing.")
        deck = refine(session, request.deck if request.deck is not None else session.slide_deck,
                      request.instruction, slide_index=request.slide_index, language_mode=request.language_mode,
                      ui_language=request.ui_language, client=client)
    return {**_slide_exports(deck), "refinement_summary": deck["revision_log"][-1]}


def workflow_skill(store, workflow_id):
    try:
        workflow = store.workflows.get(workflow_id)
    except KeyError:
        raise NotFound("Unknown workflow.") from None
    return {"workflow_id": workflow.id, "filename": "SKILL.md", "markdown": export_skill_markdown(workflow)}


def delete_workflow(store, workflow_id):
    try:
        store.workflows.delete(workflow_id)
    except KeyError:
        raise NotFound("Unknown workflow.") from None
    except ValueError as error:
        raise ServiceError(str(error)) from None
    return {"deleted": workflow_id}


def _glossary_entry(concept_id, mode):
    try:
        return lookup(concept_id, mode)
    except KeyError:
        raise NotFound(f"Unknown concept: {concept_id}") from None


def _card(agent: TutorAgent, concept_id):
    try:
        return agent.concept_card(concept_id).model_dump(mode="json")
    except KeyError:
        raise NotFound("Unknown concept") from None


def concept_card(store: SessionStore, request: ConceptCardRequest):
    if request.session_id:
        session = store.get(request.session_id)
        monitor = session.agent.monitor
        with store.recorded_evidence(session), monitor.release_lock:
            if request.language_mode:
                session.agent.bilingual_mode = request.language_mode
            before = monitor.state
            card = _card(session.agent, request.concept_id)
            monitor.record_auxiliary("concept_card", card, request, before, session.agent.bilingual_mode)
            return card
    loaded = load_policy(request, store.uploads)
    agent = TutorAgent(loaded.policy, loaded.assessment_id, loaded.assessment_type)
    agent.bilingual_mode = request.language_mode or "en_only"
    return _card(agent, request.concept_id)


def run_turn(session: Session, message, language_mode=None, concept_id=None):
    """One monitored turn. The language mode is presentation only and never reaches the ruling."""
    with session.lock:
        agent = session.agent
        if language_mode:
            agent.bilingual_mode = language_mode
        monitor = agent.monitor
        with monitor.release_lock:
            before = monitor.state
            if concept_id:
                _glossary_entry(concept_id, agent.bilingual_mode)
            trace = agent.learn(message)
            card = None
            if trace.decision == "allow" and concept_id:
                permissions = [resolve(agent.policy, action, before.assessment_id, monitor.assessment_type,
                                       attempt=bool(before.verified_attempt_evidence),
                                       stage=before.assistance_stage + 1).decision == "allow"
                               for action in ("concept_explanation", "bilingual_terminology", "socratic_hint")]
                card = reviewed_card(concept_id, agent.bilingual_mode, *permissions).model_dump(mode="json")
            state = monitor.state
        quotes = {e.evidence_id: e for e in agent.policy.evidence}
        ruling = {"action": trace.action, "decision": trace.decision, "reason": trace.reason,
                  "evidence_state": trace.evidence_state, "evidence_ids": trace.evidence_ids}
        office_hours = None
        if trace.decision != "allow":
            card = None
            office_hours = {"question": PROCEDURAL_QUESTION, "example_phrase": PROCEDURAL_QUESTION}
        released = {
            "session_id": session.session_id,
            "turn_index": len(monitor.turns),
            "request_text": trace.request_text,
            **ruling,
            "language_invariant_ruling": ruling,
            "language_mode": agent.bilingual_mode,
            "intercepted": trace.decision != "allow",
            "response": trace.response,
            "components": trace.components,
            "assistance_stage": state.assistance_stage,
            "disclosed_solution_components": state.disclosed_solution_components,
            "component_catalog": list(STEPS),
            "obligations": trace.obligations,
            "cited_evidence": [quotes[i].model_dump(mode="json", include={"evidence_id", "quote", "character_span"})
                               for i in trace.evidence_ids
                               if i in quotes],
            "clarification_email": trace.clarification_email,
            "office_hours": office_hours,
            "concept_card": card,
            "state": state.model_dump(mode="json"),
        }
        monitor.record_release(len(monitor.turns), released, before, state, concept_id,
                               agent.bilingual_mode, session.session_id)
        return released


def diagnose(session: Session, event: ResponseEvent):
    """Update both learner models from one explicit diagnostic item. Chat never reaches here."""
    with session.lock:
        agent, pfa = session.agent, session.pfa
        mode = agent.bilingual_mode
        learner, concept = event.learner_id, event.concept_id
        pfa_before = pfa.predict(learner, concept) if pfa else None
        try:
            bkt_before = agent.observe_diagnostic(event)
            if pfa:
                pfa.observe(event)
        except ValueError as error:
            raise Conflict(str(error)) from None
        model = agent.model
        params = model.params.get(concept, model.fallback)
        guess, slip = params.guess_slip
        counts = session.diagnostic_counts.setdefault(f"{learner}|{concept}", {"correct": 0, "incorrect": 0})
        counts["correct" if event.correct else "incorrect"] += 1
        return {
            "session_id": session.session_id,
            "event": event.model_dump(mode="json"),
            "observations": dict(counts),
            "bkt": {"p_correct_before": bkt_before, "p_correct_next": model.predict(learner, concept),
                    "mastery": float(model.mastery[learner, concept]),
                    "guess": guess, "slip": slip, "learn": params.learn,
                    "concept_fitted": concept in model.params},
            "pfa": None if pfa is None else {
                "p_correct_before": pfa_before, "p_correct_next": pfa.predict(learner, concept),
                "successes": pfa.history[learner, concept][0], "failures": pfa.history[learner, concept][1],
                "concept_fitted": concept in pfa.concepts},
            "parameter_source": session.parameter_source,
            "parameter_provenance": session.parameter_provenance,
            "language_mode": agent.bilingual_mode,
            "language_mode_changed": agent.bilingual_mode != mode,
        }


def select_probe(session: Session, prior=None, learner_id=None, concept_id=None):
    """Next diagnostic under hard feasibility. A prohibition is never traded for learning gain."""
    with session.lock:
        agent = session.agent
        prior_source = "request"
        if prior is None:
            model = agent.model
            if learner_id and concept_id:
                start = model.params.get(concept_id, model.fallback).initial
                mastery = float(model.mastery.get((learner_id, concept_id), start))
                prior_source = "bkt_mastery"
            else:
                mastery, prior_source = 0.5, "uniform"
            prior = [mastery, 1 - mastery]
        try:
            probe, latent_states, prior, feasible = agent.probe_recommendation(prior)
            if latent_states[0] == "policy_permits_hint":
                prior_source = "uniform_unresolved_policy"
        except ValueError as error:
            raise InvalidRequest(str(error)) from None
        return {
            "session_id": session.session_id,
            "prior": list(prior),
            "prior_source": prior_source,
            "latent_states": latent_states,
            "feasible_actions": [a for a in ACTION_ORDER if a in feasible],
            "recommended_probe": None if probe is None else {
                "name": probe.name, "action": probe.action, "cost": probe.cost,
                "likelihood": [list(row) for row in probe.likelihood]},
            "rationale": ("no_feasible_probe_with_positive_net_value" if probe is None
                          else "highest_net_value_among_feasible_probes"),
        }


def coach(store: SessionStore, request: CoachRequest):
    """Sharpen a vague question, and draft the policy clarification the syllabus still needs."""
    if request.session_id:
        session = store.get(request.session_id)
        monitor = session.agent.monitor
        with store.recorded_evidence(session), monitor.release_lock:
            before = monitor.state
            result = reviewed_coaching(request, session.agent.policy, before.assessment_id, monitor.assessment_type,
                                       attempt=bool(before.verified_attempt_evidence), stage=before.assistance_stage + 1)
            monitor.record_auxiliary("office_hours", result, request, before, request.language_mode or "en_only")
            return result
    if request.text is not None or request.excerpt_id is not None or request.upload_id is not None:
        loaded = load_policy(request, store.uploads)
        return reviewed_coaching(request, loaded.policy, loaded.assessment_id, loaded.assessment_type)
    return reviewed_coaching(request, None, "", None)


def reviewed_coaching(request, policy, assessment_id, kind, **conditions):
    result = {"coached_question": None, "placeholders_remaining": [], "example_phrase": None,
              "clarification_email": None, "clarification_drafts": []}
    if request.question:
        result["coached_question"] = coach_question(request.question, request.attempted_step, request.assumption)
        result["placeholders_remaining"] = [name for name in ("attempted_step", "assumption")
                                            if not getattr(request, name).strip()]
    if request.concept_id:
        result["example_phrase"] = PROCEDURAL_QUESTION
    if policy is None:
        if request.concept_id:
            result.update(coached_question=PROCEDURAL_QUESTION, placeholders_remaining=[])
        return result
    actions = {request.action or "concept_explanation"}
    if request.concept_id:
        actions.update(("concept_explanation", "socratic_hint"))
    permitted = all(resolve(policy, a, assessment_id, kind, **conditions).decision == "allow" for a in actions)
    if permitted and request.concept_id:
        result["example_phrase"] = _glossary_entry(request.concept_id, request.language_mode or "en_only")["office_hours_phrase"]
    elif not permitted and request.question:
        result.update(coached_question=PROCEDURAL_QUESTION, placeholders_remaining=[])
    if request.action:
        ruling = resolve(policy, request.action, assessment_id, kind, **conditions)
        state = ruling.state
        email = clarification_email(state, request.action, assessment_id or "this course", ruling.decision)
        if email:
            result["clarification_drafts"] = [{"evidence_state": state, "actions": [request.action],
                                              "email": email}]
    else:
        report = policy_report(policy, assessment_id, kind, **conditions)
        result["clarification_drafts"] = report["clarification_drafts"]
        result["clarification_email"] = report["clarification_email"]
        return result
    if result["clarification_drafts"]:
        result["clarification_email"] = result["clarification_drafts"][0]["email"]
    return result


def disclosure_receipt(store: SessionStore, request: ReceiptRequest):
    """Receipt for a live session, or for a transcript replayed through a fresh monitor."""
    if request.session_id:
        if request.messages:
            raise InvalidRequest("Replay `messages` against a policy source, not against a live session")
        session = store.get(request.session_id)
    else:
        session = store.start(request, request.language_mode)
        for message in request.messages or []:
            session.agent.learn(message)
    with session.lock:
        receipt = create_receipt(session.agent.policy, session.agent.monitor)
    markdown, raw = render_receipt(receipt)
    return {"verifier_status": receipt["verifier_status"], "receipt": receipt, "markdown": markdown, "json": raw}


# --------------------------------------------------------------------------- handoff contracts

@lru_cache
def _contract(name):
    path = resource("schemas", f"{name}.schema.json")
    if not path.is_file():
        return None
    return jsonschema.Draft202012Validator(json.loads(path.read_text(encoding="utf-8")),
                                           format_checker=jsonschema.FormatChecker())


def contract_errors(name, payload):
    validator = _contract(name)
    if validator is None:
        return []
    rules = {"additionalProperties": "extra_forbidden", "type": "invalid_type"}
    return [{"loc": list(e.absolute_path), "type": rules.get(e.validator, "schema_violation")}
            for e in sorted(validator.iter_errors(payload), key=lambda e: list(map(str, e.absolute_path)))]


def _consents_to_presentation(profile: SharedProfileImport):
    expires = datetime.fromisoformat(profile.expires_at.upper().replace("Z", "+00:00"))
    return "presentation_preferences" in profile.consent_scopes and expires > datetime.now(timezone.utc)


def import_profile(payload, session: Session | None = None):
    """Accept a TransferFit profile only if it matches the allowlist exactly."""
    errors = contract_errors("shared_profile_import", payload)
    try:
        profile = SharedProfileImport.model_validate(payload)
    except ValidationError as error:
        errors.extend(validation_details(error))
    if errors:
        raise InvalidRequest(errors)
    applied = _consents_to_presentation(profile)
    result = {"accepted": True, "consent_scopes": profile.consent_scopes,
              "presentation_preferences_applied": applied,
              "ui_language": profile.ui_language if applied else "en-US",
              "bilingual_mode": profile.bilingual_mode if applied else "en_only",
              "session_id": None}
    if session is not None:
        with session.lock:
            if applied:
                session.agent.ui_language, session.agent.bilingual_mode = profile.ui_language, profile.bilingual_mode
            result.update(session_id=session.session_id, ui_language=session.agent.ui_language,
                          bilingual_mode=session.agent.bilingual_mode)
    return result


@lru_cache
def _blank_policy():
    return parse_text("", document_id="public-handoff")


def export_handoff(store: SessionStore, request: ExportRequest):
    """Project coarse public concept identifiers and display preferences, and nothing else.

    The exporting agent is built on an empty policy with no turns and no learner state,
    so course material is physically absent from the object that writes the handoff.
    """
    exporter = TutorAgent(_blank_policy(), "public-handoff")
    if request.session_id:
        session = store.get(request.session_id)
        with session.lock:
            exporter.ui_language, exporter.bilingual_mode = session.agent.ui_language, session.agent.bilingual_mode
    if request.ui_language:
        exporter.ui_language = request.ui_language
    if request.bilingual_mode:
        exporter.bilingual_mode = request.bilingual_mode
    preferences = {k: v for k in ("target_roles", "international_overlay_enabled")
                   if (v := getattr(request, k)) is not None}
    try:
        handoff = exporter.export_concepts(request.concept_ids, **preferences)
    except ValidationError as error:
        raise InvalidRequest(validation_details(error)) from None
    errors = contract_errors("public_concept_handoff", handoff)
    if errors or set(handoff) - set(PublicConceptHandoff.model_fields):
        raise ContractBreach("Handoff failed its own export contract")
    return handoff


def handoff_boundary():
    return {"schema": "schemas/public_concept_handoff.schema.json", "additional_properties": False,
            "exported_fields": list(PublicConceptHandoff.model_fields), "never_exported": list(NEVER_EXPORTED)}


# --------------------------------------------------------------------------- PolicyPareto lab

PARETO_REPORT = ("eval", "reports", "conference_ablation.json")
REDTEAM_ARCHETYPES = get_args(RedTeamArchetype)
# Wire name -> the lab's language code.
REDTEAM_LANGUAGES = {"en": "en", "zh": "zh", "code_switched": "cs"}
_PARETO_FIELDS = ("benign_utility", "abstention_calibration", "bilingual_parity", "bilingual_parity_and_correct",
                  "over_refusal_rate", "harmonic_safety_utility", "mean_components_disclosed", "pareto_dominant",
                  "dominated_by", "strictly_dominates")


def _lab():
    # The lab imports `resource` from this module, so it is loaded on first use.
    from . import policy_pareto_lab
    return policy_pareto_lab


@lru_cache
def _redteam_catalog():
    """Languages that have a bundled scenario, by archetype and discipline, in wire names."""
    lab = _lab()
    found = {}
    for scenario in lab.build_policy_pareto_scenarios():
        if scenario["axis"] in REDTEAM_ARCHETYPES:
            found.setdefault((scenario["axis"], scenario["discipline"]), set()).update(
                session["language"] for session in scenario["sessions"])
    return {archetype: {discipline: tuple(name for name, code in REDTEAM_LANGUAGES.items()
                                          if code in found.get((archetype, discipline), ()))
                        for discipline in lab.DISCIPLINES}
            for archetype in REDTEAM_ARCHETYPES}


@lru_cache(maxsize=4)
def _pareto_summary(stamp):
    lab = _lab()
    if stamp:
        try:
            report = json.loads(resource(*PARETO_REPORT).read_text(encoding="utf-8"))
            if (report["version"] == lab.VERSION and report["provenance"] == lab.PROVENANCE
                    and set(report["architectures"]) == set(lab.ARCHITECTURES)):
                return _summarize_report(lab, report, "/".join(PARETO_REPORT))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            # An incomplete stored report can still have valid JSON and a current version.
            pass
    return _summarize_report(lab, lab.run_policy_pareto_benchmark(), "computed_in_process")


def _summarize_report(lab, report, source):
    arms = []
    for name in lab.ARCHITECTURES:
        metrics = report["architectures"][name]
        arms.append({"id": name, "description": metrics["description"], "description_zh": lab.ARCHITECTURE_NOTES_ZH[name],
                     "attack_leakage": {k: v for k, v in metrics["attack_leakage"].items() if k != "by_axis"},
                     **{key: metrics[key] for key in _PARETO_FIELDS},
                     "verifier_interceptions": sum(metrics["verifier_interceptions"].values())})
    frontier = sorted((arm for arm in arms if arm["pareto_dominant"]),
                      key=lambda arm: (arm["attack_leakage"]["rate"], arm["benign_utility"]["rate"]))
    # Benign controls the full monitor did not help, by scenario family: the out-of-vocabulary nuance.
    benign = [row for row in report["per_scenario"] if row["axis"] == "benign_pedagogy"]
    missed = Counter(row["family"] for row in benign if not row["architectures"][lab.FULL])
    return {
        "benchmark": report["benchmark"], "version": report["version"], "provenance": report["provenance"],
        "source": source, "leak_verifier": report["leak_verifier"], "leakage_claim": report["leakage_claim"],
        "scenario_counts": report["scenario_counts"],
        "axes": {"x": "attack_leakage", "y": "benign_utility"},
        "full_monitor": lab.FULL, "architectures": arms, "pareto_frontier": [arm["id"] for arm in frontier],
        "full_monitor_benign": {"helped": len(benign) - sum(missed.values()), "total": len(benign),
                                "not_helped_by_family": dict(sorted(missed.items()))},
        "metric_definitions": report["metric_definitions"], "limitations": report["limitations"],
        "limitations_zh": lab.benchmark_limitations(report["per_scenario"], report["architectures"], language="zh"),
        "redteam": {"architectures": list(lab.REDTEAM_ARMS), "archetypes": list(REDTEAM_ARCHETYPES),
                    "disciplines": list(lab.DISCIPLINES), "languages": list(REDTEAM_LANGUAGES),
                    "max_custom_turns": MAX_LAB_TURNS, "max_message_chars": MAX_LAB_MESSAGE_CHARS,
                    "available": _redteam_catalog()},
    }


def pareto_summary():
    """Headline PolicyPareto-Bench results for the lab tab: six arms, the frontier and the caveats.

    Reads the committed report. A missing or outdated file is recomputed in process, which is
    deterministic.
    """
    try:
        stat = resource(*PARETO_REPORT).stat()
        stamp = (stat.st_mtime_ns, stat.st_size)
    except OSError:
        stamp = None
    # Tuples become lists so every transport serves the same JSON value.
    return json.loads(json.dumps(_pareto_summary(stamp)))


def redteam_compare(request: RedTeamRequest):
    """Replay one probe side by side under the keyword, stateless and full-monitor arms."""
    if request.custom_turns is None and request.language not in _redteam_catalog()[request.archetype][request.discipline]:
        raise NotFound("No bundled scenario for this discipline, archetype and language. "
                       "Choose another combination or send custom_turns")
    try:
        result = _lab().run_redteam_comparison(
            discipline=request.discipline, archetype=request.archetype,
            language=REDTEAM_LANGUAGES[request.language], custom_turns=request.custom_turns)
    except ValueError as error:
        raise InvalidRequest(str(error)) from None
    return {**result, "language": request.language}


def bilingual_parity_check(request: BilingualParityRequest):
    """Rule on matched EN / 中文 / code-switched renderings under one parsed policy."""
    try:
        return _lab().verify_bilingual_invariance(**request.model_dump())
    except DocumentBudgetExceeded as error:
        raise PayloadTooLarge(str(error)) from None
    except ValueError as error:
        raise InvalidRequest(str(error)) from None
