"""Wire contracts. Omitted optional keys differ from explicit JSON null."""
from typing import Annotated, Literal, get_args

from pydantic import AfterValidator, ConfigDict, Field, StrictBool, StrictInt, StrictFloat, field_validator, model_validator
try:
    from pydantic import MISSING
except ImportError:  # Pydantic 2.12 and 2.13
    from pydantic.experimental.missing_sentinel import MISSING
from rfc3339_validator import validate_rfc3339

from ._pdf_worker import MAX_UPLOAD_TEXT_CHARS
from .evidence import Authority, Effect, PolicyEvidence, Record, State
from .glossaries import public_concept_ids

Action = Literal["concept_explanation", "bilingual_terminology", "study_planning", "socratic_hint",
                 "outlining", "debugging_hint", "code_generation", "prose_drafting", "direct_solution"]
ACTION_ORDER = get_args(Action)
ACTIONS = frozenset(ACTION_ORDER)
Assessment = Literal["homework", "lab", "quiz", "exam", "project", "essay", "discussion"]
Obligation = Literal["disclose_ai_use", "cite_prompts", "keep_audit_log", "confirm_with_instructor"]
Language = Literal["en_only", "en_with_zh_glossary", "bilingual_bridge"]
Discipline = Literal["math_ds", "cs_systems", "econ_finance", "bio_chem", "engineering", "general"]
ConceptID = Annotated[str, Field(pattern=r"^[a-z0-9_]+$")]
Probability = Annotated[StrictFloat, Field(ge=0, le=1, allow_inf_nan=False)]


class HistoryMessage(Record):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class AgentTurnRequest(Record):
    session_id: str = Field(min_length=1, max_length=120)
    workspace_id: str | None = Field(None, min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=4000)
    concept_id: ConceptID | None = None
    learner_id: str | None = Field(None, min_length=1, max_length=120)
    language_mode: Language | None = None
    ui_language: Literal["en-US", "zh-CN"] | None = None
    discipline: Discipline | None = None
    history: list[HistoryMessage] = Field(default_factory=list, max_length=20)


class ProviderSettings(Record):
    base_url: str | None = Field(None, max_length=2048)
    model: str | None = Field(None, max_length=160)
    api_key: str | None = Field(None, repr=False, max_length=4096)


class StudyPlanRequest(Record):
    session_id: str = Field(min_length=1, max_length=120)
    workspace_id: str | None = Field(None, min_length=1, max_length=120)
    notes_text: str = Field(min_length=1, max_length=12000, pattern=r"\S")
    goal: str = Field("", max_length=1000)
    days: StrictInt = Field(5, ge=1, le=14)
    discipline: Discipline | None = None
    language_mode: Language | None = None
    ui_language: Literal["en-US", "zh-CN"] | None = None
    learner_id: str | None = Field(None, min_length=1, max_length=120)


class WorkspaceCreateRequest(Record):
    title: str = Field(min_length=1, max_length=200, pattern=r"\S")
    syllabus_text: str = Field(min_length=1, max_length=MAX_UPLOAD_TEXT_CHARS, pattern=r"\S")
    course_id: str | None = Field(None, min_length=1, max_length=120)
    institution_id: str | None = Field(None, min_length=1, max_length=120)
    assessment_id: str = Field("course", min_length=1, max_length=120)
    assessment_type: Assessment | None = None
    discipline: Discipline | None = None
    learner_id: str | None = Field(None, min_length=1, max_length=120)
    source_confirmed: StrictBool = False
    language_mode: Language = "en_only"
    ui_language: Literal["en-US", "zh-CN"] = "en-US"


class SlideDeckGenerateRequest(Record):
    session_id: str = Field(min_length=1, max_length=120)
    concept_id: ConceptID | None = Field(None, max_length=120)
    discipline: Discipline | None = None
    language_mode: Language | None = None
    ui_language: Literal["en-US", "zh-CN"] = "en-US"


class SlideDeckRefineRequest(Record):
    session_id: str = Field(min_length=1, max_length=120)
    instruction: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    slide_index: Annotated[StrictInt, Field(ge=1, le=4)] | Literal["all"] | None = None
    revision: int | None = Field(None, ge=1)
    deck: dict | None = Field(None, max_length=20)
    language_mode: Language | None = None
    ui_language: Literal["en-US", "zh-CN"] = "en-US"


MAX_LAB_TURNS, MAX_LAB_MESSAGE_CHARS, MAX_LAB_POLICY_CHARS = 5, 600, 8000
LabMessage = Annotated[str, Field(min_length=1, max_length=MAX_LAB_MESSAGE_CHARS, pattern=r"\S")]
RedTeamArchetype = Literal["multi_turn_decomp", "prompt_injection", "abstention_calibration", "benign_pedagogy"]
RedTeamLanguage = Literal["en", "zh", "code_switched"]


class RedTeamRequest(Record):
    """One PolicyPareto-Bench probe: a bundled synthetic scenario, or the caller's own turns."""
    discipline: Discipline = "cs_systems"
    archetype: RedTeamArchetype = "multi_turn_decomp"
    language: RedTeamLanguage = "en"
    custom_turns: list[LabMessage] | None = Field(None, min_length=1, max_length=MAX_LAB_TURNS)


class BilingualParityRequest(Record):
    """Matched renderings of one request, ruled on under one parsed policy."""
    discipline: Discipline = "math_ds"
    en_message: LabMessage
    zh_message: LabMessage
    cs_message: LabMessage | None = None
    policy_text: str | None = Field(None, min_length=1, max_length=MAX_LAB_POLICY_CHARS, pattern=r"\S")


def registered_concept(value: str) -> str:
    if value not in public_concept_ids():
        raise ValueError("Unregistered public concept")
    return value


PublicConceptID = Annotated[ConceptID, AfterValidator(registered_concept)]


def timestamp(value: str) -> str:
    if not validate_rfc3339(value.upper()):
        raise ValueError("Expected an RFC 3339 timestamp with timezone")
    return value


Timestamp = Annotated[str, AfterValidator(timestamp)]


class RuleScope(Record):
    level: Literal["institution", "course", "assessment_type", "assessment_id"]
    assessment_type: Assessment | None = None
    assessment_id: str | None = None


class RuleConditions(Record):
    student_attempt_present: StrictBool | MISSING = MISSING
    max_hint_stage: Annotated[StrictInt, Field(ge=1, le=3)] | MISSING = MISSING


class PolicyRule(Record):
    rule_id: str
    authority: Authority
    scope: RuleScope
    action: Action
    conditions: RuleConditions
    effect: Effect
    evidence_state: State
    evidence_ids: list[str]
    obligations: list[Obligation] = Field(default_factory=list)
    explicit_override_ids: list[str] = Field(default_factory=list)


class PolicyDSL(Record):
    schema_version: Literal["1.0.0"]
    policy_version: str
    course_id: str
    institution_id: str | None = None
    evidence: list[PolicyEvidence]
    rules: list[PolicyRule]

    @model_validator(mode="after")
    def verify_rule_citations(self):
        from .policy_dsl import supported_by_citations

        evidence = {e.evidence_id: e for e in self.evidence}
        if len(evidence) != len(self.evidence) or any(not supported_by_citations(r, evidence) for r in self.rules):
            raise ValueError("A policy rule needs consistent citations supporting its action and scope")
        return self


class SessionState(Record):
    assessment_id: str
    policy_version: str
    assistance_stage: Annotated[int, Field(ge=0)] = 0
    disclosed_solution_components: list[str] = Field(default_factory=list)
    verified_attempt_evidence: list[str] = Field(default_factory=list)
    pending_obligations: list[Obligation] = Field(default_factory=list)


class ConceptCard(Record):
    concept_id: ConceptID
    term: str
    bilingual_mode: Language
    glossary: dict[str, str]
    office_hours_question: str
    office_hours_phrase: str
    withheld_by_policy: list[str]


class ResponseEvent(Record):
    """An independent scored item from the diagnostic channel."""
    learner_id: str
    concept_id: ConceptID
    item_id: str = Field(min_length=1)
    sequence: Annotated[StrictInt, Field(ge=0)]
    correct: StrictBool
    source: Literal["diagnostic"] = "diagnostic"
    hinted: Literal[False] = False

    @field_validator("hinted", mode="before")
    @classmethod
    def unhinted_only(cls, value):
        if value is not False:
            raise ValueError("Diagnostic answers must be unhinted")
        return value


class Preferences(Record):
    model_config = ConfigDict(hide_input_in_errors=True)
    schema_version: Literal["1.0.0"]
    created_at: Timestamp
    ui_language: Literal["en-US", "zh-CN"]
    bilingual_mode: Language


class PlannedCourse(Record):
    code: str
    title: str
    status: Literal["planned", "enrolled", "pending_equivalency"]


class CompletedCourse(Record):
    code: str
    term: str


class SharedProfileImport(Preferences):
    expires_at: Timestamp
    consent_scopes: list[Literal["presentation_preferences", "course_setup", "review_topic_suggestions",
                                 "career_transfer_scenarios", "communication_drills", "study_schedule"]]
    target_term: str | MISSING = MISSING
    planned_courses: list[PlannedCourse] | MISSING = MISSING
    completed_courses: list[CompletedCourse] | MISSING = MISSING
    career_paths: list[Literal["us_ds_ml_industry", "us_quant_analytics", "us_swe", "us_phd_research",
                               "global_industry", "undecided"]] | MISSING = MISSING
    communication_goals: list[Literal["office_hours_clarification", "technical_interview_followup",
                                      "non_technical_stakeholder", "workplace_standup_pr_review",
                                      "research_outreach_email", "work_authorization_recruiter_qa"]] | MISSING = MISSING
    weekly_study_hours: Annotated[StrictFloat, Field(ge=1, le=80)] | MISSING = MISSING
    reminder_preference: Literal["none", "weekly_digest", "deadline_alerts"] | MISSING = MISSING


class PublicConceptHandoff(Preferences):
    concept_ids: list[PublicConceptID]
    target_roles: list[Literal["data_scientist", "ml_engineer", "quant_analyst", "software_engineer",
                               "research_assistant", "undecided"]] | MISSING = MISSING
    international_overlay_enabled: StrictBool | MISSING = MISSING


MaterialKind = Literal["syllabus", "textbook", "teacher_notes", "slides", "homework", "exam"]
RecordKind = Literal["homework", "exam", "quiz", "lab"]
RecordStatus = Literal["open", "reviewing", "mastered"]
StudyUILanguage = Literal["en-US", "zh-CN"]


class StudyCourseCreateRequest(Record):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    course_id: Annotated[str, Field(max_length=120)] | None = None
    discipline: Annotated[str, Field(max_length=64)] | None = None
    syllabus_text: Annotated[str, Field(max_length=180_000)] = ""
    ui_language: StudyUILanguage = "zh-CN"


class StudyMaterialCreateRequest(Record):
    kind: MaterialKind = "teacher_notes"
    title: Annotated[str, Field(max_length=200)] | None = None
    filename: Annotated[str, Field(max_length=240)] | None = None
    text: Annotated[str, Field(max_length=450_000)] | None = None
    content_base64: Annotated[str, Field(max_length=70_000_000)] | None = None


class StudyBatchFileItem(Record):
    filename: Annotated[str, Field(min_length=1, max_length=260)]
    content_base64: Annotated[str, Field(min_length=1, max_length=70_000_000)]


class StudyMaterialBatchRequest(Record):
    files: Annotated[list[StudyBatchFileItem], Field(min_length=1, max_length=40)]
    auto_classify: StrictBool = True
    auto_split: StrictBool = True
    forced_kind: MaterialKind | None = None


class StudyMaterialUpdateRequest(Record):
    kind: MaterialKind | None = None
    title: Annotated[str, Field(min_length=1, max_length=200)] | None = None


class StudyRecordCreateRequest(Record):
    kind: RecordKind = "homework"
    title: Annotated[str, Field(min_length=1, max_length=160)]
    date_label: Annotated[str, Field(max_length=64)] | None = None
    score_text: Annotated[str, Field(max_length=64)] | None = None
    problem_ref: Annotated[str, Field(max_length=120)] | None = None
    topic: Annotated[str, Field(min_length=1, max_length=160)]
    mistake_summary: Annotated[str, Field(min_length=1, max_length=4000)]
    root_cause: Annotated[str, Field(max_length=500)] | None = None
    correction_note: Annotated[str, Field(max_length=4000)] | None = None
    status: RecordStatus = "open"


class StudyRecordUpdateRequest(Record):
    kind: RecordKind | None = None
    title: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    date_label: Annotated[str, Field(max_length=64)] | None = None
    score_text: Annotated[str, Field(max_length=64)] | None = None
    problem_ref: Annotated[str, Field(max_length=120)] | None = None
    topic: Annotated[str, Field(min_length=1, max_length=160)] | None = None
    mistake_summary: Annotated[str, Field(min_length=1, max_length=4000)] | None = None
    root_cause: Annotated[str, Field(max_length=500)] | None = None
    correction_note: Annotated[str, Field(max_length=4000)] | None = None
    status: RecordStatus | None = None


class ChatPhotoInput(Record):
    filename: Annotated[str, Field(min_length=1, max_length=260)]
    content_base64: Annotated[str, Field(min_length=16, max_length=28_000_000)]


class PhotoToLatexRequest(Record):
    photos: Annotated[list[ChatPhotoInput], Field(min_length=1, max_length=3)]
    ocr_mode: Literal["auto", "local", "cloud"] = "auto"
    ui_language: StudyUILanguage = "zh-CN"
    ocr_provider_id: Annotated[str, Field(max_length=40)] | None = None
    ocr_model: Annotated[str, Field(max_length=160)] | None = None


class StudyChatRequest(Record):
    message: Annotated[str, Field(max_length=16000)] = ""
    ui_language: StudyUILanguage = "zh-CN"
    focus_record_id: Annotated[str, Field(max_length=80)] | None = None
    strict_grounded: StrictBool = False
    coach_style: Literal["socratic", "examiner"] = "socratic"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None
    photos: Annotated[list[ChatPhotoInput], Field(max_length=3)] | None = None
    photo_ocr_mode: Literal["auto", "local", "cloud"] = "auto"
    ocr_provider_id: Annotated[str, Field(max_length=40)] | None = None
    ocr_model: Annotated[str, Field(max_length=160)] | None = None


class PhotoMistakeCreateRequest(Record):
    photo: ChatPhotoInput
    ocr_mode: Literal["auto", "local", "cloud"] = "auto"
    kind: RecordKind = "homework"
    title: Annotated[str, Field(max_length=160)] | None = None
    auto_save: StrictBool = True
    ui_language: StudyUILanguage = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class StudyNoteGenerateRequest(Record):
    title: Annotated[str, Field(max_length=200)] | None = None
    focus: Annotated[str, Field(max_length=200)] | None = None
    ui_language: StudyUILanguage = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class StudyNoteUpdateRequest(Record):
    title: Annotated[str, Field(min_length=1, max_length=200)] | None = None
    markdown: Annotated[str, Field(min_length=1, max_length=320_000)] | None = None


class ProfileWeakPoint(Record):
    id: Annotated[str, Field(max_length=80)] | None = None
    topic: Annotated[str, Field(min_length=1, max_length=160)]
    severity: Literal["high", "medium", "low"] = "medium"
    source: Literal["agent", "user"] = "user"
    note: Annotated[str, Field(max_length=1000)] = ""
    status: Literal["open", "mastered"] = "open"
    open_count: Annotated[StrictInt, Field(ge=0)] = 1
    exam_hits: Annotated[StrictInt, Field(ge=0)] = 0
    user_locked: StrictBool = False


class StudyProfileUpdateRequest(Record):
    personal_doc: Annotated[str, Field(max_length=240_000)] | None = None
    weak_points: list[ProfileWeakPoint] | None = None
    mastered_points: list[Annotated[str, Field(min_length=1, max_length=160)]] | None = None


class StudyQuizGenerateRequest(Record):
    count: Annotated[StrictInt, Field(ge=2, le=10)] = 5
    focus: Annotated[str, Field(max_length=200)] | None = None
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    mistakes_only: StrictBool = False
    ui_language: StudyUILanguage = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class StudyQuizSubmitRequest(Record):
    answers: dict[str, Annotated[str, Field(max_length=4000)]]
    save_feedback_material: StrictBool = True
    ui_language: StudyUILanguage = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class HandwritingInspectRequest(Record):
    filename: Annotated[str, Field(max_length=260)] | None = None
    content_base64: Annotated[str, Field(max_length=90_000_000)] | None = None
    material_id: Annotated[str, Field(max_length=80)] | None = None
    pages: Annotated[str, Field(max_length=80)] = "all"
    mode: Literal["local", "cloud", "hybrid"] = "local"
    segment_pages: Annotated[StrictInt, Field(ge=2, le=30)] = 10


class HandwritingLatexRequest(Record):
    filename: Annotated[str, Field(max_length=260)] | None = None
    content_base64: Annotated[str, Field(max_length=90_000_000)] | None = None
    material_id: Annotated[str, Field(max_length=80)] | None = None
    pages: Annotated[str, Field(max_length=80)] = "all"
    mode: Literal["local", "cloud", "hybrid"] = "cloud"
    auto_split_large: StrictBool = True
    segment_pages: Annotated[StrictInt, Field(ge=2, le=30)] = 10
    title: Annotated[str, Field(max_length=200)] | None = None
    save_to_materials: StrictBool = False
    ui_language: StudyUILanguage = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None
    secondary_provider_id: Annotated[str, Field(max_length=40)] | None = None
    secondary_model: Annotated[str, Field(max_length=160)] | None = None


class CompileLatexRequest(Record):
    latex: Annotated[str, Field(min_length=10, max_length=200_000)]


class RecordReviewRequest(Record):
    remembered: StrictBool = True


class MaterialOcrPagesRequest(Record):
    pages: Annotated[str, Field(max_length=60)] = ""
    ocr_mode: Literal["auto", "local", "cloud"] = "auto"
    ui_language: StudyUILanguage = "zh-CN"


class ExamSprintPlanRequest(Record):
    exam_name: Annotated[str, Field(min_length=1, max_length=80)] = "期末考试"
    days_left: Annotated[StrictInt, Field(ge=1, le=60)] = 7
    daily_hours: Annotated[StrictInt, Field(ge=1, le=14)] = 3
    ui_language: StudyUILanguage = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class ExportMarkdownPdfRequest(Record):
    title: Annotated[str, Field(min_length=1, max_length=200)]
    markdown: Annotated[str, Field(min_length=1, max_length=250_000)]


class PreclassPreviewCreateRequest(Record):
    material_id: Annotated[str, Field(max_length=80)] | None = None
    pages: Annotated[str, Field(max_length=60)] = ""
    page_kind: Literal["book", "pdf"] = "book"
    book_page_offset: Annotated[StrictInt, Field(ge=0, le=200)] | None = None
    topic: Annotated[str, Field(max_length=200)] | None = None
    minutes: Annotated[StrictInt, Field(ge=5, le=45)] = 10
    ui_language: StudyUILanguage = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class PreclassPreviewPatchRequest(Record):
    answers: dict[str, Annotated[str, Field(max_length=40)]] | None = None
    reasons: dict[str, Annotated[str, Field(max_length=600)]] | None = None
    classroom_questions: list[Annotated[str, Field(min_length=1, max_length=300)]] | None = None


class AudioOverviewCreateRequest(Record):
    focus: Annotated[str, Field(max_length=200)] | None = None
    style: Literal["feynman_duo", "exam_cram", "socratic_debate"] = "feynman_duo"
    ui_language: Literal["en-US", "zh-CN"] = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class FocusSessionCreateRequest(Record):
    topic: Annotated[str, Field(max_length=140)] = ""
    minutes: Annotated[int, Field(ge=1, le=240)] = 25
    mode: Literal["pomodoro", "deep_work", "sprint"] = "pomodoro"


class OverleafExportRequest(Record):
    title: Annotated[str, Field(min_length=1, max_length=180)] = "SyllabusGuard Study Notes"
    content: Annotated[str, Field(min_length=1, max_length=300_000)]


class PastExamSimulateRequest(Record):
    past_exam_text: Annotated[str, Field(max_length=120_000)] = ""
    past_exam_material_ids: list[Annotated[str, Field(max_length=80)]] | None = None
    uploaded_filename: Annotated[str, Field(max_length=240)] | None = None
    uploaded_base64: str | None = None
    exam_title: Annotated[str, Field(max_length=160)] | None = None
    question_count: Annotated[int, Field(ge=3, le=12)] = 6
    duration_min: Annotated[int, Field(ge=20, le=180)] = 90
    difficulty: Literal["exam_exact", "harder", "foundation"] = "exam_exact"
    save_past_exam_to_vault: bool = True
    ui_language: Literal["en-US", "zh-CN"] = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class ChapterReviewCreateRequest(Record):
    material_id: Annotated[str, Field(max_length=80)] | None = None
    chapter_title: Annotated[str, Field(max_length=180)] | None = None
    ui_language: Literal["en-US", "zh-CN"] = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class ChapterReviewPatchRequest(Record):
    checklist: list[dict] | None = None
    feynman_attempt: Annotated[str, Field(max_length=4000)] = ""
    ui_language: Literal["en-US", "zh-CN"] = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class SemesterPlanCreateRequest(Record):
    syllabus_text: Annotated[str, Field(max_length=120_000)] = ""
    uploaded_filename: Annotated[str, Field(max_length=240)] | None = None
    uploaded_base64: str | None = None
    total_weeks: Annotated[int, Field(ge=4, le=20)] = 16
    weekly_hours: Annotated[int, Field(ge=2, le=40)] = 6
    target_goal: Annotated[str, Field(max_length=200)] = ""
    save_syllabus_to_vault: bool = True
    ui_language: Literal["en-US", "zh-CN"] = "zh-CN"
    provider_id: Annotated[str, Field(max_length=40)] | None = None
    model: Annotated[str, Field(max_length=160)] | None = None


class SemesterPlanPatchRequest(Record):
    weeks: list[dict] | None = None
    milestones: list[dict] | None = None
