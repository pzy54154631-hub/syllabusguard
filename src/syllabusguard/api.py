"""REST API and static Web SPA. Run with `uvicorn syllabusguard.api:app` or `syllabusguard serve`."""
from typing import Any

from fastapi import Body, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import service
from .schemas import Language
from .service import (CoachRequest, ConceptCardRequest, DiagnoseRequest, EvsiRequest, ExportRequest,
                      ParseRequest, ReceiptRequest, ServiceError, SessionRequest, SessionStore, TurnRequest)

WEB = service.resource("web")


def create_app(store: SessionStore | None = None) -> FastAPI:
    store = store if store is not None else SessionStore()
    app = FastAPI(title="SyllabusGuard", version=service.VERSION,
                  summary="Uncertainty-aware syllabus AI policy monitor and Socratic study agent")
    app.state.sessions = store

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, error: RequestValidationError):
        return JSONResponse({"detail": service.safe_errors(error.errors())}, status_code=422)

    @app.exception_handler(ServiceError)
    async def refuse(_: Request, error: ServiceError):
        return JSONResponse({"detail": error.detail}, status_code=error.status)

    @app.get("/health")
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

    @app.get("/api/seed-excerpts")
    def seed_excerpts():
        rows = service.seed_excerpts()
        return {"count": len(rows), "excerpts": rows}

    @app.post("/api/policy/parse")
    def parse_policy(request: ParseRequest):
        return service.parse_policy(request)

    @app.post("/api/concept-card")
    def concept_card(request: ConceptCardRequest):
        return service.concept_card(store, request)

    @app.post("/api/session")
    def open_session(request: SessionRequest):
        return service.session_snapshot(store.create(request, request.language_mode))

    @app.post("/api/session/turn")
    def session_turn(request: TurnRequest):
        session = store.resolve(request, request.language_mode)
        return service.run_turn(session, request.message, request.language_mode, request.concept_id)

    @app.post("/api/learner/diagnose")
    def learner_diagnose(request: DiagnoseRequest):
        return service.diagnose(store.get(request.session_id), request.event)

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

    if WEB.is_dir():
        app.mount("/static", StaticFiles(directory=WEB), name="static")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(WEB / "index.html", media_type="text/html")

        # Relative asset links in index.html also resolve when the page is served from the root.
        app.mount("/", StaticFiles(directory=WEB), name="web")

    return app


app = create_app()
