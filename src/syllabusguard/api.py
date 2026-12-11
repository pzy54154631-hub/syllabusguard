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
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import service
from .llm_client import ProviderError, ProviderResponseTooLarge
from .schemas import (AgentTurnRequest, BilingualParityRequest, Language, ProviderSettings, RedTeamRequest,
                      SlideDeckGenerateRequest, SlideDeckRefineRequest, StudyPlanRequest, WorkspaceCreateRequest)
from .service import (CoachRequest, ConceptCardRequest, DiagnoseRequest, EvsiRequest, ExportRequest,
                      InvalidRequest, ParseFileRequest, ParseRequest, PayloadTooLarge, ReceiptRequest, ServiceError,
                      SessionRequest, SessionStore, TurnRequest, UploadOptions)

logger = logging.getLogger(__name__)
WEB = service.resource("web")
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


def create_app(store: SessionStore | None = None, *, db_path: str | Path | None = None) -> FastAPI:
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

    app = FastAPI(title="SyllabusGuard", version=service.VERSION,
                  summary="Uncertainty-aware syllabus AI policy monitor and Socratic study agent", lifespan=lifespan)
    app.state.sessions = store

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
        return {"status": "ok", "service": "syllabusguard", "version": service.VERSION,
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

    if WEB.is_dir():
        app.mount("/static", StaticFiles(directory=WEB), name="static")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(WEB / "index.html", media_type="text/html")

        # Relative asset links in index.html also resolve when the page is served from the root.
        app.mount("/", StaticFiles(directory=WEB), name="web")

    return app


app = create_app()
