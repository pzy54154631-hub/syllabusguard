"""REST API and static Web SPA. Run with `uvicorn syllabusguard.api:app` or `syllabusguard serve`."""
import asyncio
from contextlib import asynccontextmanager
from email import message_from_string
from email.utils import collapse_rfc2231_value
import json
import logging
import os
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlsplit

from fastapi import Body, FastAPI, Query, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import editions
from . import llm_client
from . import local_latex
from . import service
from . import course_planner
from . import study_advanced
from . import study_ecosystem
from . import study_notebook
from .llm_client import ProviderError, ProviderResponseTooLarge
from .schemas import (AgentTurnRequest, BilingualParityRequest,
                      ChapterReviewCreateRequest, ChapterReviewPatchRequest, CompileLatexRequest,
                      ExamSprintPlanRequest, ExportMarkdownPdfRequest, FocusSessionCreateRequest,
                      HandwritingInspectRequest, HandwritingLatexRequest, Language, MaterialOcrPagesRequest,
                      OverleafExportRequest, PastExamSimulateRequest, PhotoMistakeCreateRequest, PhotoToLatexRequest,
                      PreclassPreviewCreateRequest, PreclassPreviewPatchRequest, ProviderSettings, RecordReviewRequest,
                      RedTeamRequest, SemesterPlanCreateRequest, SemesterPlanPatchRequest, SlideDeckGenerateRequest,
                      SlideDeckRefineRequest, StudyChatRequest, StudyCourseCreateRequest, StudyMaterialBatchRequest,
                      StudyMaterialCreateRequest, StudyMaterialUpdateRequest, StudyNoteGenerateRequest,
                      StudyNoteUpdateRequest, StudyPlanRequest, StudyProfileUpdateRequest, StudyQuizGenerateRequest,
                      StudyQuizSubmitRequest, StudyRecordCreateRequest, StudyRecordUpdateRequest, WorkspaceCreateRequest)
from .service import (CoachRequest, ConceptCardRequest, DiagnoseRequest, EvsiRequest, ExportRequest,
                      InvalidRequest, ParseFileRequest, ParseRequest, PayloadTooLarge, ReceiptRequest, ServiceError,
                      SessionRequest, SessionStore, TurnRequest, UploadOptions)

logger = logging.getLogger(__name__)
WEB = service.resource("web")
DOCS_DIR = Path(__file__).resolve().parents[2] / "docs"
DEMO_PACK_DIR = Path(__file__).resolve().parents[2] / "demo_packs" / "math_analysis_demo"
APP_RELEASE = "1.2.2"
# A 5 MB file as base64 inside JSON, with room for the other fields.
MAX_UPLOAD_BODY = 4 * (service.MAX_UPLOAD_BYTES // 3 + 1) + 64 * 1024
UPLOAD_BODY = {"required": True, "content": {
    "application/json": {"schema": ParseFileRequest.model_json_schema()},
    "multipart/form-data": {"schema": {"type": "object", "required": ["file"], "properties": {
        "file": {"type": "string", "format": "binary", "description": "A .pdf, .md or .txt syllabus up to 5 MB."},
        **{name: {"type": "string"} for name in UploadOptions.model_fields}}}}}}


async def _bounded_body(request: Request) -> bytes:
    """Read the request body and stop as soon as it exceeds the upload limit."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > MAX_UPLOAD_BODY:
        raise PayloadTooLarge("The file is larger than the 5 MB upload limit")
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_UPLOAD_BODY:
            raise PayloadTooLarge("The file is larger than the 5 MB upload limit")
        chunks.append(chunk)
    return b"".join(chunks)


def _multipart_upload(content_type: str, body: bytes):
    """Split a multipart/form-data body into the one uploaded file and its text fields."""
    boundary = message_from_string(f"Content-Type: {content_type}\r\n\r\n").get_param("boundary")
    if not isinstance(boundary, str) or not re.fullmatch(r"[0-9A-Za-z'()+_,./:=? -]{1,70}", boundary) or boundary.endswith(" "):
        raise InvalidRequest("The multipart upload has no boundary")
    upload, fields = None, {}
    delimiter = re.compile(rb"(?:\A|\r\n)--" + re.escape(boundary.encode("ascii"))
                           + rb"(?P<closing>--)?[ \t]*(?=\r\n|\Z)")
    start = None
    for match in delimiter.finditer(body):
        if start is None:
            if match["closing"]:
                break
            start = match.end() + 2
            continue
        section = body[start:match.start()]
        start = match.end() + 2
        head, separator, content = section.partition(b"\r\n\r\n")
        if not separator:
            raise InvalidRequest("The multipart upload is malformed")
        headers = message_from_string(head.decode("utf-8", "replace").strip() + "\r\n\r\n")
        name = headers.get_param("name", header="content-disposition")
        filename = headers.get_param("filename", header="content-disposition")
        if name == "file" and filename is not None and upload is None:
            upload = (collapse_rfc2231_value(filename), content)
        elif isinstance(name, str) and name != "file" and name not in fields:
            try:
                fields[name] = content.decode("utf-8")
            except UnicodeDecodeError:
                raise InvalidRequest("Upload fields must be UTF-8 text") from None
        else:
            raise InvalidRequest("Send one `file` part and each field once")
        if match["closing"]:
            break
    else:
        raise InvalidRequest("The multipart upload is missing its closing delimiter")
    if upload is None:
        raise InvalidRequest("Attach the syllabus as the `file` part")
    if "source_confirmed" in fields:
        # Form fields are text. Only the two literal spellings are accepted.
        fields["source_confirmed"] = {"true": True, "false": False}.get(fields["source_confirmed"], "invalid")
    return upload[0], upload[1], fields


async def _stream_turn(store, body, client):
    # The synchronous agent runs in the same worker pool as /turn. Per-turn tool
    # and round budgets bound the number of progress events in this queue.
    events = asyncio.Queue()
    loop = asyncio.get_running_loop()

    def emit(event, data):
        loop.call_soon_threadsafe(events.put_nowait, (event, data))

    async def produce():
        try:
            turn = await run_in_threadpool(service.agent_turn, store, body, client, emit)
            # Returning from agent_turn certifies the final release and commits the
            # workspace transaction. No provider callback can enqueue text chunks.
            events.put_nowait(("critic", turn["critic_review"]))
            response = turn["response"]
            for offset in range(0, len(response), 64):
                events.put_nowait(("delta", {"text": response[offset:offset + 64]}))
            events.put_nowait(("artifact", turn["study_artifact"]))
            events.put_nowait(("done", turn))
        except ServiceError as error:
            # The same public detail as /api/agent/turn, so a client can act on it
            # (a 409 asks it to reopen the workspace).
            detail = error.detail if isinstance(error.detail, str) else "Unable to complete the monitored turn."
            events.put_nowait(("error", {"detail": detail, "status": error.status}))
        except ProviderError:
            events.put_nowait(("error", {"detail": "Check provider settings and connectivity.", "status": 422}))
        except Exception:
            # Headers are already sent, so no error response can follow. Log the cause and
            # end the stream with an explicit failure instead of a truncated body.
            logger.exception("Monitored stream failed")
            events.put_nowait(("error", {"detail": "Unable to complete the monitored turn.", "status": 500}))
        finally:
            events.put_nowait((None, None))

    worker = asyncio.create_task(produce())
    try:
        while True:
            event, data = await events.get()
            if event is None:
                break
            yield f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
    finally:
        await worker


def create_app(store: SessionStore | None = None, *, db_path: str | Path | None = None,
               edition: str | None = None) -> FastAPI:
    active_edition = editions.normalize_edition(edition)
    edition_info = editions.edition_config(active_edition)
    owns_store = store is None
    if owns_store:
        store = SessionStore(db_path=db_path if db_path is not None else os.getenv("SYLLABUSGUARD_DB_PATH", ":memory:"))

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            if owns_store:
                store.close()

    app = FastAPI(title=edition_info["brand_name"], version=service.VERSION,
                  summary=edition_info["tagline"], lifespan=lifespan)
    app.state.sessions = store
    app.state.edition = active_edition

    @app.middleware("http")
    async def no_stale_spa_cache(request: Request, call_next):
        response = await call_next(request)
        path = request.url.path
        if (
            path in ("/", "/home", "/home/", "/demo", "/demo/", "/home/demo", "/home/demo/")
            or (not path.startswith("/vendor/") and path.endswith((".html", ".js", ".css")))
        ):
            response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, error: RequestValidationError):
        if request.url.path.startswith("/api/agent/"):
            return JSONResponse({"detail": "Invalid agent request."}, status_code=422)
        return JSONResponse({"detail": service.safe_errors(error.errors())}, status_code=422)

    @app.exception_handler(ServiceError)
    async def refuse(_: Request, error: ServiceError):
        return JSONResponse({"detail": error.detail}, status_code=error.status)

    @app.get("/health")
    @app.get("/api/health")
    def health():
        return {"status": "ok", "service": "syllabusguard", "edition": active_edition, "version": service.VERSION,
                "engine": "deterministic_offline", "verifier": "v1", "web_ui": WEB.is_dir()}

    @app.get("/api/school-packs")
    def school_packs(school_id: str | None = None):
        return service.school_packs(school_id)

    @app.get("/api/glossaries")
    def glossaries(mode: Language = Query("en_only", description="Display mode chosen by the reader"),
                   concept_id: str | None = None, domain: str | None = None):
        return service.glossary_catalog(mode, concept_id, domain)

    @app.get("/api/disciplines")
    def discipline_catalog(mode: Language = Query("en_only", description="Display mode chosen by the reader"),
                           discipline: str | None = None):
        return service.discipline_catalog(mode, discipline)

    @app.get("/api/seed-excerpts")
    def seed_excerpts():
        rows = service.seed_excerpts()
        return {"count": len(rows), "excerpts": rows}

    @app.post("/api/policy/parse")
    def parse_policy(request: ParseRequest):
        return service.parse_policy(request, store.uploads)

    @app.post("/api/policy/parse-file", openapi_extra={"requestBody": UPLOAD_BODY})
    async def parse_policy_file(request: Request):
        """Parse an uploaded .pdf, .md or .txt syllabus, sent as multipart or as base64 in JSON."""
        body = await _bounded_body(request)
        media = request.headers.get("content-type", "")
        if media.lower().startswith("multipart/form-data"):
            filename, content, fields = _multipart_upload(media, body)
            options = service.validated(UploadOptions, fields)
        else:
            try:
                payload = json.loads(body)
            except ValueError:
                raise InvalidRequest("Send a JSON body or a multipart upload") from None
            options = service.validated(ParseFileRequest, payload)
            filename, content = options.filename, service.decode_upload(options.content_base64)
        # Parsing is CPU work. Keep it off the event loop.
        return await run_in_threadpool(
            service.parse_upload, filename, content, uploads=store.uploads, course_id=options.course_id,
            institution_id=options.institution_id, assessment_id=options.assessment_id,
            assessment_type=options.assessment_type, source_confirmed=options.source_confirmed)

    @app.post("/api/concept-card")
    def concept_card(request: ConceptCardRequest):
        return service.concept_card(store, request)

    @app.post("/api/session")
    def open_session(request: SessionRequest):
        return service.session_snapshot(store.create(request, request.language_mode))

    @app.post("/api/tutor/turn")
    @app.post("/api/session/turn")
    def session_turn(request: TurnRequest):
        session = store.resolve(request, request.language_mode)
        with store.workspace_operation(session):
            turn = service.run_turn(session, request.message, request.language_mode, request.concept_id)
            store.save_turn(session, turn)
            return turn

    @app.exception_handler(ProviderError)
    async def provider_error(_: Request, error: ProviderError):
        if isinstance(error, ProviderResponseTooLarge):
            return JSONResponse({"ok": False, "detail": error.public_message}, status_code=502)
        return JSONResponse({"ok": False, "detail": "Check provider settings and connectivity."}, status_code=422)

    @app.get("/api/agent/status")
    def agent_status():
        try:
            client = service.provider_client({})
        except ProviderError:
            client = None
        return {"configured": bool(client), "model": client.model if client else None,
                "host": urlsplit(client.base_url).hostname if client else None}

    @app.post("/api/agent/test-connection")
    def test_connection(request: Request, settings: ProviderSettings | None = None):
        client = service.provider_client(request.headers, settings)
        if client is None:
            raise ProviderError("Provider configuration required.")
        return client.test_connection()

    @app.post("/api/agent/turn")
    def agent_turn(request: Request, body: AgentTurnRequest):
        # DNS and provider I/O belong on the allowed side of the monitor.
        turn = service.agent_turn(store, body, service.provider_client(request.headers))
        if turn["verification_status"] == "provider_response_too_large":
            # Include the reviewed turn already recorded in the disclosure receipt.
            return JSONResponse({"detail": ProviderResponseTooLarge.public_message, "turn": turn}, status_code=502)
        return turn

    @app.post("/api/agent/slides/generate")
    def generate_slides(body: SlideDeckGenerateRequest):
        return service.generate_slide_deck(store, body)

    @app.post("/api/agent/stream")
    def stream_agent(request: Request, body: AgentTurnRequest):
        client = service.provider_client(request.headers)
        service.validate_agent_turn(store, body, client)
        return StreamingResponse(_stream_turn(store, body, client), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    @app.post("/api/agent/study-plan")
    def plan_studies(body: StudyPlanRequest):
        return service.study_plan(store, body)

    @app.post("/api/workspaces")
    def new_workspace(body: WorkspaceCreateRequest):
        return store.create_workspace(body)

    @app.get("/api/workspaces")
    def list_workspaces(limit: int = Query(50, ge=1, le=500)):
        return {"workspaces": store.workspaces.list_workspaces(limit)}

    @app.get("/api/workspaces/{workspace_id}")
    def open_workspace(workspace_id: str):
        return store.open_workspace(workspace_id)

    @app.delete("/api/workspaces/{workspace_id}")
    def delete_workspace(workspace_id: str):
        return store.delete_workspace(workspace_id)

    @app.post("/api/agent/slides/refine")
    def refine_slides(request: Request, body: SlideDeckRefineRequest):
        return service.refine_slide_deck(store, body, service.provider_client(request.headers))

    @app.get("/api/agent/workflows")
    def workflows():
        return {"workflows": store.workflows.list()}

    @app.get("/api/agent/workflows/{workflow_id}/skill")
    def workflow_skill(workflow_id: str):
        return service.workflow_skill(store, workflow_id)

    @app.delete("/api/agent/workflows/{workflow_id}")
    def delete_workflow(workflow_id: str):
        return service.delete_workflow(store, workflow_id)

    @app.post("/api/learner/diagnose")
    def learner_diagnose(request: DiagnoseRequest):
        session = store.get(request.session_id)
        with store.workspace_operation(session):
            result = service.diagnose(session, request.event)
            if session.workspace_id:
                with store.workspace_commit(session):
                    store.workspaces.save_diagnostic(session.workspace_id, request.event)
            return result

    @app.post("/api/evsi/select")
    def evsi_select(request: EvsiRequest):
        return service.select_probe(store.get(request.session_id), request.prior, request.learner_id,
                                    request.concept_id)

    @app.post("/api/office-hours/coach")
    def office_hours_coach(request: CoachRequest):
        return service.coach(store, request)

    @app.post("/api/disclosure/receipt")
    def disclosure_receipt(request: ReceiptRequest):
        return service.disclosure_receipt(store, request)

    @app.post("/api/handoff/import-profile")
    def import_profile(payload: Any = Body(...), session_id: str | None = None):
        # The body is the TransferFit export itself, checked against the wire schema as received.
        return service.import_profile(payload, store.get(session_id) if session_id else None)

    @app.post("/api/handoff/export-concepts")
    def export_concepts(request: ExportRequest):
        return {"handoff": service.export_handoff(store, request), "boundary": service.handoff_boundary()}

    @app.get("/api/lab/pareto-summary")
    def lab_pareto_summary():
        """Six-arm PolicyPareto-Bench summary on synthetic scenarios, with its limitations."""
        return service.pareto_summary()

    @app.post("/api/lab/redteam-run")
    def lab_redteam_run(request: RedTeamRequest):
        return service.redteam_compare(request)

    @app.post("/api/lab/bilingual-parity-check")
    def lab_bilingual_parity_check(request: BilingualParityRequest):
        return service.bilingual_parity_check(request)

    # ------------------------------------------------- Smart Course Study Workbench

    def _study_client(headers, *, provider_id=None, model=None):
        if provider_id or model:
            return llm_client.resolve_study_client(headers, provider_id=provider_id, model=model)
        client = service.provider_client(headers)
        if client is not None or headers.get("x-llm-mode") == "offline":
            return client
        return llm_client.resolve_study_client(headers)

    def _course_snapshot(workspace_id: str) -> dict:
        course = store.workspaces.get_workspace(workspace_id)
        if course is None:
            raise service.NotFound("Unknown course workspace.")
        materials = store.workspaces.list_materials(workspace_id, include_text=False)
        records = store.workspaces.list_assessment_records(workspace_id)
        chat_history = store.workspaces.list_study_qa(workspace_id, limit=120)
        notes = store.workspaces.list_course_notes(workspace_id)
        quizzes = store.workspaces.list_mock_quizzes(workspace_id)
        previews = store.workspaces.list_course_previews(workspace_id)
        chapter_reviews = store.workspaces.list_chapter_reviews(workspace_id)
        semester_plans = store.workspaces.list_semester_plans(workspace_id)
        focus_heatmap = study_ecosystem.build_focus_heatmap(store.workspaces, workspace_id)
        profile = store.workspaces.get_course_profile(workspace_id) or study_advanced.sync_personal_profile(
            store.workspaces, workspace_id)
        return {
            "course": course,
            "materials": materials,
            "records": records,
            "weak_topics": study_notebook.compute_weak_topics(records),
            "chat_history": chat_history,
            "notes": notes,
            "quizzes": quizzes,
            "previews": previews,
            "chapter_reviews": chapter_reviews,
            "semester_plans": semester_plans,
            "focus_heatmap": focus_heatmap,
            "profile": profile,
            "max_upload_mb": study_notebook.MAX_MATERIAL_BYTES // (1024 * 1024),
            "summary": {
                "materials_count": len(materials),
                "mistakes_total": len(records),
                "mistakes_open": sum(1 for r in records if r["status"] != "mastered"),
                "mistakes_due": sum(1 for r in records if r.get("is_due")),
                "mistakes_mastered": sum(1 for r in records if r["status"] == "mastered"),
                "questions_count": sum(1 for t in chat_history if t["role"] == "user"),
                "notes_count": len(notes),
                "quizzes_count": len(quizzes),
                "previews_count": len(previews),
                "chapters_reviewed_count": len(chapter_reviews),
                "plans_count": len(semester_plans),
                "focus_minutes": focus_heatmap["total_focus_minutes"],
                "streak_days": focus_heatmap["active_streak_days"],
                "weak_points_count": len((profile or {}).get("weak_points") or []),
            },
        }

    @app.get("/api/study/providers")
    def study_providers():
        return {
            "edition": edition_info,
            "app_version": APP_RELEASE,
            "has_local_homepage": (DOCS_DIR / "index.html").is_file(),
            "has_demo_tutorial": (DOCS_DIR / "demo" / "index.html").is_file(),
            "providers": llm_client.list_provider_catalog(edition=active_edition),
            "max_upload_mb": study_notebook.MAX_MATERIAL_BYTES // (1024 * 1024),
            "max_pdf_pages": study_notebook.MAX_PDF_PAGES,
            "local_latex": local_latex.detect_local_latex_capabilities(),
        }

    @app.get("/api/study/local-latex-status")
    def study_local_latex_status():
        return local_latex.detect_local_latex_capabilities()

    @app.get("/api/study/courses")
    def study_list_courses(limit: int = Query(50, ge=1, le=500)):
        return {"courses": store.workspaces.list_study_courses(limit)}

    @app.post("/api/study/courses")
    def study_create_course(body: StudyCourseCreateRequest):
        title = body.title.strip()
        if not title:
            raise InvalidRequest("Course title cannot be empty.")
        course = store.workspaces.create_workspace(
            title=title,
            course_id=(body.course_id or title[:40]).strip(),
            discipline=body.discipline,
            assessment_id="course",
            assessment_type="homework",
            syllabus_text=body.syllabus_text.strip(),
            source_confirmed=True,
            language_mode="bilingual_bridge",
            ui_language=body.ui_language,
        )
        if body.syllabus_text.strip():
            store.workspaces.add_material(
                course["workspace_id"], kind="syllabus", title=f"{title} 课程大纲",
                filename="syllabus.md", content_text=body.syllabus_text.strip(),
                topics=study_notebook.extract_topics(body.syllabus_text, title=title), page_count=1,
            )
        return _course_snapshot(course["workspace_id"])

    @app.post("/api/study/courses/sample")
    def study_seed_sample_course(ui_language: str = Query("zh-CN"), preset: str | None = Query(None)):
        lang = "zh-CN" if ui_language == "zh-CN" else "en-US"
        if preset in ("math_analysis", "cs_408", "prob_stat") or (active_edition == "cn" and not preset):
            course = study_notebook.seed_cn_sample_course(store.workspaces, preset_id=preset or "math_analysis", ui_language="zh-CN")
        else:
            course = study_notebook.seed_sample_course(store.workspaces, ui_language=lang)
        return _course_snapshot(course["workspace_id"])

    @app.get("/api/study/courses/{workspace_id}")
    def study_get_course(workspace_id: str):
        return _course_snapshot(workspace_id)

    @app.delete("/api/study/courses/{workspace_id}")
    def study_delete_course(workspace_id: str):
        return store.delete_workspace(workspace_id)

    @app.post("/api/study/courses/{workspace_id}/materials")
    async def study_add_material(workspace_id: str, body: StudyMaterialCreateRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")

        def _ingest():
            if body.content_base64:
                fname = (body.filename or "material.txt").strip()
                raw = study_notebook.decode_base64_file(body.content_base64)
                content_text, page_count = study_notebook.extract_material_text(fname, raw)
                title = (body.title or Path(fname).stem or fname).strip()
            elif body.text and body.text.strip():
                content_text = body.text.strip()[:study_notebook.MAX_MATERIAL_CHARS]
                fname = (body.filename or f"{body.kind}.md").strip()
                title = (body.title or study_notebook.MATERIAL_KIND_LABELS[body.kind][1]).strip()
                page_count = max(1, (len(content_text) + 2999) // 3000)
            else:
                raise ValueError("Provide either an uploaded file or pasted text.")
            topics = study_notebook.extract_topics(content_text, title=title)
            return store.workspaces.add_material(
                workspace_id, kind=body.kind, title=title, filename=fname,
                content_text=content_text, topics=topics, page_count=page_count,
            )

        try:
            material = await run_in_threadpool(_ingest)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        material_summary = {k: v for k, v in material.items() if k != "content_text"}
        return {"material": material_summary, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/materials/batch")
    async def study_batch_materials(workspace_id: str, body: StudyMaterialBatchRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        items = [item.model_dump() for item in body.files]
        try:
            report = await run_in_threadpool(
                study_notebook.ingest_batch_files,
                store.workspaces, workspace_id, items,
                auto_classify=body.auto_classify,
                auto_split=body.auto_split,
                forced_kind=body.forced_kind,
            )
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {**report, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/materials/upload-raw")
    async def study_upload_raw_material(workspace_id: str, request: Request):
        """Native binary upload (up to 250 MB, zero base64 overhead) with auto-split & auto-classify."""
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        from urllib.parse import unquote
        fname = unquote(request.headers.get("x-filename") or "document.pdf").strip()
        auto_classify = (request.headers.get("x-auto-classify", "true").lower() != "false")
        auto_split = (request.headers.get("x-auto-split", "true").lower() != "false")
        forced = (request.headers.get("x-forced-kind") or "").strip() or None
        if forced and forced not in study_notebook.MATERIAL_KINDS:
            raise InvalidRequest("Invalid material category.")
        chunks, size = [], 0
        async for chunk in request.stream():
            size += len(chunk)
            if size > study_notebook.MAX_MATERIAL_BYTES:
                raise PayloadTooLarge(f"File exceeds the {study_notebook.MAX_MATERIAL_BYTES // (1024 * 1024)} MB limit.")
            chunks.append(chunk)
        raw = b"".join(chunks)
        items = [{"filename": fname, "raw_bytes": raw}]
        try:
            report = await run_in_threadpool(
                study_notebook.ingest_batch_files,
                store.workspaces, workspace_id, items,
                auto_classify=auto_classify, auto_split=auto_split, forced_kind=forced,
            )
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {**report, "snapshot": _course_snapshot(workspace_id)}

    @app.get("/api/study/courses/{workspace_id}/materials/{material_id}")
    def study_get_material(workspace_id: str, material_id: str):
        mat = store.workspaces.get_material(material_id)
        if not mat or mat["workspace_id"] != workspace_id:
            raise service.NotFound("Material not found.")
        return {"material": mat}

    @app.patch("/api/study/courses/{workspace_id}/materials/{material_id}")
    def study_update_material(workspace_id: str, material_id: str, body: StudyMaterialUpdateRequest):
        updated = store.workspaces.update_material(
            workspace_id, material_id, kind=body.kind, title=body.title)
        if updated is None:
            raise service.NotFound("Material not found.")
        summary = {k: v for k, v in updated.items() if k != "content_text"}
        return {"material": summary, "snapshot": _course_snapshot(workspace_id)}

    @app.delete("/api/study/courses/{workspace_id}/materials/{material_id}")
    def study_delete_material(workspace_id: str, material_id: str):
        if not store.workspaces.delete_material(workspace_id, material_id):
            raise service.NotFound("Material not found.")
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"deleted": material_id, "snapshot": _course_snapshot(workspace_id)}

    @app.get("/api/study/courses/{workspace_id}/materials/{material_id}/page-image")
    def study_material_page_image(workspace_id: str, material_id: str, page: int = Query(1, ge=1, le=2000)):
        """Render a single page of a cached PDF/photo material as PNG for side-by-side symbol verification."""
        mat = store.workspaces.get_material(material_id)
        if not mat or mat["workspace_id"] != workspace_id:
            raise service.NotFound("Material not found.")
        src_path = mat.get("source_pdf_path")
        if not src_path or not Path(src_path).is_file():
            raise service.NotFound("No cached PDF/image file is attached to this material.")
        p = Path(src_path)
        if p.suffix.lower() in study_notebook.SUPPORTED_IMAGE_EXTS:
            norm_bytes, mime = local_latex.normalize_photo_bytes(p.read_bytes(), p.name, max_edge=1400)
            return Response(content=norm_bytes, media_type=mime, headers={"Cache-Control": "private, max-age=3600"})
        import pymupdf
        try:
            with pymupdf.open(src_path) as doc:
                if page < 1 or page > doc.page_count:
                    raise InvalidRequest(f"Page must be between 1 and {doc.page_count}.")
                pix = doc[page - 1].get_pixmap(dpi=130, alpha=False)
                png = pix.tobytes("png")
        except InvalidRequest:
            raise
        except Exception:
            raise InvalidRequest("Unable to render PDF page image.") from None
        return Response(content=png, media_type="image/png", headers={"Cache-Control": "private, max-age=3600"})

    @app.post("/api/study/courses/{workspace_id}/previews")
    async def study_create_preview(workspace_id: str, request: Request, body: PreclassPreviewCreateRequest):
        """Generate a 10-minute 3-card Pre-Class Preview Pack anchored to printed book / PDF pages."""
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            preview = await run_in_threadpool(
                study_advanced.generate_preclass_preview,
                store.workspaces, workspace_id,
                material_id=body.material_id, pages=body.pages, page_kind=body.page_kind,
                book_page_offset=body.book_page_offset, topic=body.topic, minutes=body.minutes,
                client=client, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        return {"preview": preview, "snapshot": _course_snapshot(workspace_id)}

    @app.patch("/api/study/courses/{workspace_id}/previews/{preview_id}")
    def study_update_preview(workspace_id: str, preview_id: str, body: PreclassPreviewPatchRequest):
        """Submit pre-class answers & circled classroom doubts; syncs preview_gaps into Personal Profile."""
        try:
            res = study_advanced.submit_preclass_preview(
                store.workspaces, workspace_id, preview_id,
                answers=body.answers, reasons=body.reasons,
                classroom_questions=body.classroom_questions,
            )
        except LookupError:
            raise service.NotFound("Pre-class preview not found.") from None
        return {**res, "snapshot": _course_snapshot(workspace_id)}

    @app.delete("/api/study/courses/{workspace_id}/previews/{preview_id}")
    def study_delete_preview(workspace_id: str, preview_id: str):
        if not store.workspaces.delete_course_preview(workspace_id, preview_id):
            raise service.NotFound("Pre-class preview not found.")
        return {"deleted": preview_id, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/materials/{material_id}/ocr-pages")
    async def study_ocr_material_pages(workspace_id: str, material_id: str, request: Request, body: MaterialOcrPagesRequest):
        """On-demand OCR of selected pages inside a cached scanned textbook PDF -> permanently enriches chapter text."""
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        ocr_headers = dict(request.headers)
        if body.ocr_mode == "cloud":
            ocr_headers.pop("x-llm-mode", None)
        vision_clients = [] if body.ocr_mode == "local" else llm_client.list_vision_clients(
            ocr_headers, strict_vision_only=True,
        )
        try:
            res = await run_in_threadpool(
                study_advanced.hydrate_scanned_material_pages,
                store.workspaces, workspace_id, material_id,
                pages_spec=body.pages, ocr_mode=body.ocr_mode,
                vision_clients=vision_clients, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Material not found.") from None
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        return {**res, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/records")
    def study_add_record(workspace_id: str, body: StudyRecordCreateRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        record = store.workspaces.add_assessment_record(
            workspace_id, kind=body.kind, title=body.title.strip(),
            date_label=(body.date_label or "").strip() or None,
            score_text=(body.score_text or "").strip() or None,
            problem_ref=(body.problem_ref or "").strip() or None,
            topic=body.topic.strip(),
            mistake_summary=body.mistake_summary.strip(),
            root_cause=(body.root_cause or "").strip() or None,
            correction_note=(body.correction_note or "").strip() or None,
            status=body.status,
        )
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"record": record, "snapshot": _course_snapshot(workspace_id)}

    @app.patch("/api/study/courses/{workspace_id}/records/{record_id}")
    def study_update_record(workspace_id: str, record_id: str, body: StudyRecordUpdateRequest):
        updated = store.workspaces.update_assessment_record(
            workspace_id, record_id, **body.model_dump(exclude_none=True))
        if updated is None:
            raise service.NotFound("Assessment record not found.")
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"record": updated, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/records/from-photo")
    async def study_add_record_from_photo(workspace_id: str, request: Request, body: PhotoMistakeCreateRequest):
        """Snap a homework/exam mistake photo -> strip messy scribble, reconstruct clean LaTeX & log structured mistake."""
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        chat_client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        ocr_headers = dict(request.headers)
        if body.ocr_mode == "cloud":
            ocr_headers.pop("x-llm-mode", None)
        vision_clients = [] if body.ocr_mode == "local" else llm_client.list_vision_clients(
            ocr_headers, strict_vision_only=True,
        )
        try:
            res = await run_in_threadpool(
                study_advanced.extract_mistake_record_from_photo,
                store.workspaces, workspace_id, body.photo.model_dump(),
                ocr_mode=body.ocr_mode, vision_clients=vision_clients,
                chat_client=chat_client, kind=body.kind, title=body.title,
                auto_save=body.auto_save, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        return {**res, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/records/{record_id}/review")
    def study_review_record(workspace_id: str, record_id: str, body: RecordReviewRequest):
        """Advance or reset a mistake on the Ebbinghaus spaced-repetition curve (1/3/7/14 days)."""
        updated = store.workspaces.mark_record_reviewed(workspace_id, record_id, remembered=body.remembered)
        if updated is None:
            raise service.NotFound("Assessment record not found.")
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"record": updated, "snapshot": _course_snapshot(workspace_id)}

    @app.delete("/api/study/courses/{workspace_id}/records/{record_id}")
    def study_delete_record(workspace_id: str, record_id: str):
        if not store.workspaces.delete_assessment_record(workspace_id, record_id):
            raise service.NotFound("Assessment record not found.")
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"deleted": record_id, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/photo/to-latex")
    async def study_photo_to_latex(workspace_id: str, request: Request, body: PhotoToLatexRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        ocr_headers = dict(request.headers)
        if body.ocr_mode == "cloud":
            ocr_headers.pop("x-llm-mode", None)
        vision_clients = [] if body.ocr_mode == "local" else llm_client.list_vision_clients(
            ocr_headers,
            primary_provider=body.ocr_provider_id,
            primary_model=body.ocr_model,
            strict_vision_only=True,
        )
        try:
            return await run_in_threadpool(
                study_advanced.transcribe_chat_photos_to_latex,
                store.workspaces,
                workspace_id,
                [p.model_dump() for p in body.photos],
                ocr_mode=body.ocr_mode,
                vision_clients=vision_clients,
                ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None

    @app.post("/api/study/courses/{workspace_id}/chat")
    async def study_chat(workspace_id: str, request: Request, body: StudyChatRequest):
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        if client and client.api_key and body.message and client.api_key in body.message:
            raise InvalidRequest("Credentials cannot be included in chat content.")

        user_text = (body.message or "").strip()
        photo_transcription = None
        if body.photos:
            # Two-stage pipeline: FIRST transcribe photo(s) -> clean LaTeX (via vision-capable model or local CPU OCR),
            # THEN pass clean LaTeX text to ANY chosen tutoring model (even text-only DeepSeek / Qwen / Offline!).
            ocr_headers = dict(request.headers)
            if body.photo_ocr_mode == "cloud":
                ocr_headers.pop("x-llm-mode", None)
            if body.ocr_provider_id:
                ocr_headers.pop("x-llm-base-url", None)
                ocr_headers.pop("x-llm-model", None)
                ocr_headers.pop("x-llm-api-key", None)
            vision_clients = [] if body.photo_ocr_mode == "local" else llm_client.list_vision_clients(
                ocr_headers,
                primary_provider=body.ocr_provider_id or (body.provider_id if body.provider_id not in ("deepseek", "kimi", "offline") else None),
                primary_model=body.ocr_model or (body.model if body.provider_id not in ("deepseek", "kimi", "offline") else None),
                strict_vision_only=True,
            )
            try:
                photo_transcription = await run_in_threadpool(
                    study_advanced.transcribe_chat_photos_to_latex,
                    store.workspaces,
                    workspace_id,
                    [p.model_dump() for p in body.photos],
                    ocr_mode=body.photo_ocr_mode,
                    vision_clients=vision_clients,
                    ui_language=body.ui_language,
                )
            except LookupError:
                raise service.NotFound("Unknown course workspace.") from None
            except ValueError as exc:
                raise InvalidRequest(str(exc)) from None

            sec = photo_transcription["latency_ms"] / 1000.0
            fnames = "、".join(photo_transcription["filenames"])
            header_line = (
                f"> 📷 **已将上传照片转为标准 LaTeX**（{fnames} · 引擎：`{photo_transcription['engine']}` · {sec:.1f}s）"
                if body.ui_language == "zh-CN"
                else f"> 📷 **Uploaded photo converted to LaTeX** ({fnames} · engine: `{photo_transcription['engine']}` · {sec:.1f}s)"
            )
            default_ask = (
                "请结合上面从照片转出的题目与公式，一步步用苏格拉底方式引导我思考，先别直接给最终答案。"
                if body.ui_language == "zh-CN"
                else "Please guide me Socratically through the transcribed problem and formulas above without giving away the final answer."
            )
            ask_line = user_text or default_ask
            user_text = f"{ask_line}\n\n{header_line}\n\n{photo_transcription['latex_markdown']}"

        if not user_text:
            raise InvalidRequest("Please enter a question or attach a photo.")
        try:
            turn = await run_in_threadpool(
                study_notebook.run_study_chat, store.workspaces, workspace_id, user_text,
                client=client, ui_language=body.ui_language, focus_record_id=body.focus_record_id,
                strict_grounded=body.strict_grounded, coach_style=body.coach_style,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        return {**turn, "photo_transcription": photo_transcription, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/notes/generate")
    async def study_generate_note(workspace_id: str, request: Request, body: StudyNoteGenerateRequest):
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            note = await run_in_threadpool(
                study_notebook.generate_smart_note, store.workspaces, workspace_id,
                client=client, title=body.title, focus=body.focus, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        return {"note": note, "snapshot": _course_snapshot(workspace_id)}

    @app.put("/api/study/courses/{workspace_id}/notes/{note_id}")
    def study_update_note(workspace_id: str, note_id: str, body: StudyNoteUpdateRequest):
        updated = store.workspaces.update_course_note(
            workspace_id, note_id, title=body.title, markdown=body.markdown)
        if updated is None:
            raise service.NotFound("Study note not found.")
        return {"note": updated, "snapshot": _course_snapshot(workspace_id)}

    @app.delete("/api/study/courses/{workspace_id}/notes/{note_id}")
    def study_delete_note(workspace_id: str, note_id: str):
        if not store.workspaces.delete_course_note(workspace_id, note_id):
            raise service.NotFound("Study note not found.")
        return {"deleted": note_id, "snapshot": _course_snapshot(workspace_id)}

    @app.get("/api/study/courses/{workspace_id}/profile")
    def study_get_profile(workspace_id: str):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        profile = study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"profile": profile, "snapshot": _course_snapshot(workspace_id)}

    @app.put("/api/study/courses/{workspace_id}/profile")
    def study_update_profile(workspace_id: str, body: StudyProfileUpdateRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        weak_payload = None
        if body.weak_points is not None:
            from uuid import uuid4 as _uuid4
            weak_payload = []
            for wp in body.weak_points:
                d = wp.model_dump()
                if not d.get("id"):
                    d["id"] = f"u_{_uuid4().hex[:8]}"
                weak_payload.append(d)
        store.workspaces.upsert_course_profile(
            workspace_id,
            personal_doc=body.personal_doc,
            weak_points=weak_payload,
            mastered_points=body.mastered_points,
            user_edited=True,
        )
        profile = study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"profile": profile, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/quizzes/generate")
    async def study_generate_quiz(workspace_id: str, request: Request, body: StudyQuizGenerateRequest):
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            quiz = await run_in_threadpool(
                study_advanced.generate_mock_quiz, store.workspaces, workspace_id,
                client=client, count=body.count, focus=body.focus,
                difficulty=body.difficulty, ui_language=body.ui_language,
                mistakes_only=body.mistakes_only,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        return {"quiz": quiz, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/sprint-plan")
    async def study_generate_sprint_plan(workspace_id: str, request: Request, body: ExamSprintPlanRequest):
        """Generate a Day-by-Day Exam Countdown Sprint Schedule + Printable A4 Cheat Sheet."""
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            res = await run_in_threadpool(
                study_advanced.generate_exam_sprint_plan, store.workspaces, workspace_id,
                exam_name=body.exam_name, days_left=body.days_left, daily_hours=body.daily_hours,
                client=client, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        return {**res, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/export/pdf")
    async def study_export_markdown_pdf(workspace_id: str, body: ExportMarkdownPdfRequest):
        """Convert Markdown + LaTeX study notes / sprint cheat sheet / mistake log into a printable A4 PDF."""
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        try:
            return await run_in_threadpool(local_latex.export_markdown_to_pdf, body.title, body.markdown)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        except RuntimeError as exc:
            raise ServiceError(str(exc), status=501) from None

    @app.get("/api/study/courses/{workspace_id}/export/anki")
    def study_export_anki(workspace_id: str, source: str = Query("all")):
        """Export mistakes, mock quizzes, and study notes as an Anki-native TSV flashcard deck with MathJax formulas."""
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        if source not in ("all", "mistakes", "quizzes", "notes"):
            raise InvalidRequest("source must be all, mistakes, quizzes, or notes.")
        try:
            return study_advanced.export_anki_flashcards(store.workspaces, workspace_id, source=source)
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None

    @app.get("/api/study/courses/{workspace_id}/mindmap")
    def study_course_mindmap(workspace_id: str):
        """Return interactive mastery-colored Course Knowledge Graph + Obsidian Canvas + XMind MD + Mermaid."""
        try:
            return study_ecosystem.build_course_mindmap(store.workspaces, workspace_id)
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None

    @app.get("/api/study/courses/{workspace_id}/export/obsidian")
    def study_export_obsidian(workspace_id: str, download: bool = Query(False)):
        """Export the full course as a ready-to-open Obsidian bi-directional Vault (.zip) with native .canvas map."""
        try:
            res = study_ecosystem.export_obsidian_vault_zip(store.workspaces, workspace_id)
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        if download:
            return Response(
                content=res["zip_bytes"],
                media_type="application/zip",
                headers={"Content-Disposition": f'attachment; filename="{res["filename"]}"'},
            )
        return {k: v for k, v in res.items() if k != "zip_bytes"}

    @app.get("/api/study/courses/{workspace_id}/export/notion")
    def study_export_notion(workspace_id: str):
        """Export a Notion Database / Yuque (语雀) UTF-8 BOM CSV + Markdown exam progress dashboard."""
        try:
            return study_ecosystem.export_notion_yuque_dashboard(store.workspaces, workspace_id)
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None

    @app.post("/api/study/courses/{workspace_id}/export/overleaf")
    def study_export_overleaf(workspace_id: str, body: OverleafExportRequest):
        """Convert Markdown+LaTeX or raw .tex into a full compilable XeLaTeX document for 1-click Overleaf launch."""
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        try:
            return study_ecosystem.build_overleaf_latex_payload(body.title, body.content)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None

    @app.post("/api/study/courses/{workspace_id}/focus-sessions")
    def study_log_focus_session(workspace_id: str, body: FocusSessionCreateRequest):
        """Log a completed Pomodoro / Deep-Work study focus session and update the 12-week heatmap."""
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        session = store.workspaces.log_focus_session(
            workspace_id, topic=body.topic, minutes=body.minutes, mode=body.mode)
        return {"session": session, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/exams/simulate")
    async def study_simulate_past_exam(workspace_id: str, request: Request, body: PastExamSimulateRequest):
        """Analyze uploaded/pasted/vault past exams and generate a 1:1 isomorphic simulated exam paper."""
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            res = await run_in_threadpool(
                course_planner.generate_simulated_exam_from_past,
                store.workspaces, workspace_id,
                past_exam_text=body.past_exam_text,
                past_exam_material_ids=body.past_exam_material_ids,
                uploaded_filename=body.uploaded_filename,
                uploaded_base64=body.uploaded_base64,
                exam_title=body.exam_title,
                question_count=body.question_count,
                duration_min=body.duration_min,
                difficulty=body.difficulty,
                save_past_exam_to_vault=body.save_past_exam_to_vault,
                client=client, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        return {**res, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/chapters/review")
    async def study_create_chapter_review(workspace_id: str, request: Request, body: ChapterReviewCreateRequest):
        """Generate a deep Chapter Summary + Key Formulas + Pitfalls + Interactive Review Checklist."""
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            review = await run_in_threadpool(
                course_planner.generate_chapter_review,
                store.workspaces, workspace_id,
                material_id=body.material_id,
                chapter_title=body.chapter_title,
                client=client, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        return {"review": review, "snapshot": _course_snapshot(workspace_id)}

    @app.patch("/api/study/courses/{workspace_id}/chapters/review/{review_id}")
    async def study_update_chapter_review(workspace_id: str, review_id: str, request: Request, body: ChapterReviewPatchRequest):
        """Update chapter review mastery checklist & optionally evaluate student's Feynman recall attempt."""
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model) if body.feynman_attempt.strip() else None
        try:
            res = await run_in_threadpool(
                course_planner.evaluate_chapter_feynman_recall,
                store.workspaces, workspace_id, review_id,
                attempt=body.feynman_attempt,
                checklist=body.checklist,
                client=client, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Chapter review not found.") from None
        return {**res, "snapshot": _course_snapshot(workspace_id)}

    @app.delete("/api/study/courses/{workspace_id}/chapters/review/{review_id}")
    def study_delete_chapter_review(workspace_id: str, review_id: str):
        if not store.workspaces.delete_chapter_review(workspace_id, review_id):
            raise service.NotFound("Chapter review not found.")
        return {"deleted": review_id, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/semester-plan")
    async def study_create_semester_plan(workspace_id: str, request: Request, body: SemesterPlanCreateRequest):
        """Import a syllabus (file/paste/vault) and generate a Week-by-Week Semester Study Plan."""
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            res = await run_in_threadpool(
                course_planner.generate_semester_study_plan,
                store.workspaces, workspace_id,
                syllabus_text=body.syllabus_text,
                uploaded_filename=body.uploaded_filename,
                uploaded_base64=body.uploaded_base64,
                total_weeks=body.total_weeks,
                weekly_hours=body.weekly_hours,
                target_goal=body.target_goal,
                save_syllabus_to_vault=body.save_syllabus_to_vault,
                client=client, ui_language=body.ui_language,
            )
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        return {**res, "snapshot": _course_snapshot(workspace_id)}

    @app.patch("/api/study/courses/{workspace_id}/semester-plan/{plan_id}")
    def study_update_semester_plan(workspace_id: str, plan_id: str, body: SemesterPlanPatchRequest):
        updated = store.workspaces.update_semester_plan(
            workspace_id, plan_id, weeks=body.weeks, milestones=body.milestones)
        if updated is None:
            raise service.NotFound("Semester plan not found.")
        return {"plan": updated, "snapshot": _course_snapshot(workspace_id)}

    @app.delete("/api/study/courses/{workspace_id}/semester-plan/{plan_id}")
    def study_delete_semester_plan(workspace_id: str, plan_id: str):
        if not store.workspaces.delete_semester_plan(workspace_id, plan_id):
            raise service.NotFound("Semester plan not found.")
        return {"deleted": plan_id, "snapshot": _course_snapshot(workspace_id)}

    @app.get("/api/study/courses/{workspace_id}/semester-plan/{plan_id}/ics")
    def study_export_semester_plan_ics(workspace_id: str, plan_id: str, start_date: str | None = Query(None)):
        course = store.workspaces.get_workspace(workspace_id)
        if course is None:
            raise service.NotFound("Unknown course workspace.")
        plan = store.workspaces.get_semester_plan(plan_id)
        if plan is None or plan["workspace_id"] != workspace_id:
            raise service.NotFound("Semester plan not found.")
        return course_planner.export_semester_plan_ics(plan, course["title"], start_date_str=start_date)

    @app.post("/api/study/courses/{workspace_id}/quizzes/{quiz_id}/submit")
    async def study_submit_quiz(workspace_id: str, quiz_id: str, request: Request, body: StudyQuizSubmitRequest):
        client = _study_client(request.headers, provider_id=body.provider_id, model=body.model)
        try:
            result = await run_in_threadpool(
                study_advanced.submit_mock_quiz, store.workspaces, workspace_id, quiz_id,
                body.answers, client=client, ui_language=body.ui_language,
                save_feedback_material=body.save_feedback_material,
            )
        except LookupError:
            raise service.NotFound("Mock quiz not found.") from None
        return {**result, "snapshot": _course_snapshot(workspace_id)}

    @app.delete("/api/study/courses/{workspace_id}/quizzes/{quiz_id}")
    def study_delete_quiz(workspace_id: str, quiz_id: str):
        if not store.workspaces.delete_mock_quiz(workspace_id, quiz_id):
            raise service.NotFound("Mock quiz not found.")
        study_advanced.sync_personal_profile(store.workspaces, workspace_id)
        return {"deleted": quiz_id, "snapshot": _course_snapshot(workspace_id)}

    def _resolve_handwriting_source(workspace_id: str, body) -> tuple[str, bytes, str | None]:
        """Resolve PDF/image bytes either from an already-uploaded material_id (zero re-upload!) or base64 upload."""
        if body.material_id:
            mat = store.workspaces.get_material(body.material_id)
            if not mat or mat["workspace_id"] != workspace_id:
                raise service.NotFound("Referenced material not found.")
            pdf_path = mat.get("source_pdf_path")
            if not pdf_path or not Path(pdf_path).is_file():
                raise InvalidRequest("This material does not have a cached PDF file on disk.")
            default_pages = (
                f"{mat['page_start']}-{mat['page_end']}"
                if (mat.get("page_start") and mat.get("page_end") and (body.pages in ("", "all", None)))
                else body.pages
            )
            return mat.get("filename") or f"{mat['title']}.pdf", Path(pdf_path).read_bytes(), default_pages
        if not body.content_base64 or not body.filename:
            raise InvalidRequest("Provide either a file upload or select an existing PDF material.")
        try:
            return body.filename, study_notebook.decode_base64_file(body.content_base64), body.pages
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None

    @app.post("/api/study/courses/{workspace_id}/handwriting/inspect")
    async def study_handwriting_inspect(workspace_id: str, body: HandwritingInspectRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        fname, raw, eff_pages = _resolve_handwriting_source(workspace_id, body)
        try:
            return await run_in_threadpool(
                study_advanced.inspect_handwriting_file,
                fname, raw, pages_spec=eff_pages or "all", mode=body.mode,
                segment_pages=body.segment_pages,
            )
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None

    @app.post("/api/study/courses/{workspace_id}/handwriting/to-latex")
    async def study_handwriting_to_latex(workspace_id: str, request: Request, body: HandwritingLatexRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        fname, raw, eff_pages = _resolve_handwriting_source(workspace_id, body)
        vision_clients = [] if body.mode == "local" else llm_client.list_vision_clients(
            request.headers,
            primary_provider=body.provider_id, primary_model=body.model,
            secondary_provider=body.secondary_provider_id, secondary_model=body.secondary_model,
        )
        try:
            result = await run_in_threadpool(
                study_advanced.convert_handwriting_to_latex,
                store.workspaces, workspace_id,
                filename=fname, raw_bytes=raw, pages_spec=eff_pages or "all", mode=body.mode,
                auto_split_large=body.auto_split_large, segment_pages=body.segment_pages,
                vision_clients=vision_clients, save_to_materials=body.save_to_materials,
                title=body.title, ui_language=body.ui_language,
            )
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        except LookupError:
            raise service.NotFound("Unknown course workspace.") from None
        return {**result, "snapshot": _course_snapshot(workspace_id)}

    @app.post("/api/study/courses/{workspace_id}/handwriting/compile-pdf")
    async def study_compile_latex_pdf(workspace_id: str, body: CompileLatexRequest):
        if store.workspaces.get_workspace(workspace_id) is None:
            raise service.NotFound("Unknown course workspace.")
        try:
            return await run_in_threadpool(local_latex.compile_latex_locally, body.latex)
        except ValueError as exc:
            raise InvalidRequest(str(exc)) from None
        except RuntimeError as exc:
            raise ServiceError(str(exc), status=501) from None

    if DEMO_PACK_DIR.is_dir():
        app.mount("/demo-pack", StaticFiles(directory=DEMO_PACK_DIR), name="demo_pack")

    if (DOCS_DIR / "index.html").is_file():
        if (DOCS_DIR / "demo" / "index.html").is_file():
            @app.get("/demo", include_in_schema=False)
            @app.get("/demo/", include_in_schema=False)
            def local_demo_tutorial_redirect():
                return RedirectResponse(url="/home/demo/", status_code=307)

        app.mount("/home", StaticFiles(directory=DOCS_DIR, html=True), name="home")

    if WEB.is_dir():
        app.mount("/static", StaticFiles(directory=WEB), name="static")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(WEB / "index.html", media_type="text/html")

        # Relative asset links in index.html also resolve when the page is served from the root.
        app.mount("/", StaticFiles(directory=WEB), name="web")

    return app


app = create_app()
