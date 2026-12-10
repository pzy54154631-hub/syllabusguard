"""Model Context Protocol server over stdio: one JSON-RPC 2.0 message per line.

Run with `python -m syllabusguard.mcp_server` or `syllabusguard mcp`. Standard output
carries protocol messages only. Diagnostics go to standard error. Pass `--lab` to also
list the two PolicyPareto-Bench lab tools.
"""
import argparse
import json
import sys
from typing import Any

from . import service
from .schemas import ACTIONS, BilingualParityRequest, RedTeamRequest
from .service import (CoachRequest, DiagnoseRequest, EvsiRequest, ExportRequest, ParseRequest, ReceiptRequest,
                      ServiceError, SessionStore, TurnRequest, Wire)

PROTOCOL_VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
PARSE_ERROR, INVALID_REQUEST, METHOD_NOT_FOUND, INVALID_PARAMS, INTERNAL_ERROR = -32700, -32600, -32601, -32602, -32603

_MODES = {"type": "string", "enum": list(service.LANGUAGE_MODES),
          "description": "Display language chosen by the reader. It never changes a ruling."}
_ASSESSMENT_TYPES = ["homework", "lab", "quiz", "exam", "project", "essay", "discussion"]
_POLICY_SOURCE = {
    "upload_id": {"type": "string", "description": "Opaque reference to an upload in the same service."},
    "source_confirmed": {"type": "boolean", "default": False},
    "text": {"type": "string", "description": "Raw syllabus text or Markdown. Give this or excerpt_id."},
    "excerpt_id": {"type": "string", "description": "Identifier of a bundled seed syllabus excerpt."},
    "course_id": {"type": "string"},
    "institution_id": {"type": "string"},
    "assessment_id": {"type": "string", "description": "Assessment the request concerns, such as hw_02."},
    "assessment_type": {"type": "string", "enum": _ASSESSMENT_TYPES},
}
_SESSION = {"type": "string", "description": "Session returned by evaluate_monitor_turn."}
_LEARNER_SOURCE = {**_POLICY_SOURCE, "learner_id": {"type": "string", "description": "Stable local learner identifier."}}


def _schema(properties, required=()):
    return {"type": "object", "properties": properties, "required": list(required), "additionalProperties": False}


class GlossaryLookup(Wire):
    concept_id: str | None = None
    domain: str | None = None
    mode: service.Language = "en_only"


class ImportProfile(Wire):
    profile: Any
    session_id: str | None = None


def _import_profile(store, args):
    return service.import_profile(args.profile, store.get(args.session_id) if args.session_id else None)


def _parse(store, args: ParseRequest):
    return service.parse_policy(args, store.uploads)


def _turn(store, args: TurnRequest):
    session = store.resolve(args, args.language_mode)
    return service.run_turn(session, args.message, args.language_mode, args.concept_id)


def _diagnose(store, args: DiagnoseRequest):
    return service.diagnose(store.get(args.session_id), args.event)


def _probe(store, args: EvsiRequest):
    return service.select_probe(store.get(args.session_id), args.prior, args.learner_id, args.concept_id)


def _glossary(store, args: GlossaryLookup):
    return service.glossary_catalog(args.mode, args.concept_id, args.domain)


def _draft(store, args: CoachRequest):
    return service.coach(store, args)


def _receipt(store, args: ReceiptRequest):
    return service.disclosure_receipt(store, args)


def _export(store, args: ExportRequest):
    # The result is the handoff itself, with no wrapper that could carry course context.
    return service.export_handoff(store, args)


TOOLS = {
    "parse_syllabus_policy": (
        "Parse syllabus text into the typed Policy DSL with four-valued evidence (unknown, allow-supported, "
        "deny-supported, conflicting) and quoted character spans. Unknown or conflicting actions abstain and "
        "come with a drafted clarification email to the instructor.",
        _schema(_POLICY_SOURCE), ParseRequest, _parse),
    "evaluate_monitor_turn": (
        "Run one student message through the stateful reference monitor. Returns the decision, assistance "
        "stage, pending obligations, a Socratic reply when permitted, and a clarification email when the "
        "monitor abstains. Omit session_id on the first turn and reuse the returned one afterwards.",
        _schema({**_LEARNER_SOURCE, "session_id": _SESSION,
                 "message": {"type": "string", "description": "The student's request."},
                 "language_mode": _MODES,
                 "concept_id": {"type": "string", "description": "Glossary concept the turn is about."}},
                ["message"]), TurnRequest, _turn),
    "diagnose_learner": (
        "Record one explicit diagnostic item and update both learner models (constrained EM-BKT and PFA). "
        "Returns each model's predicted probability of a correct answer before the feedback, the updated "
        "estimates, and the parameter provenance. Chat turns never update the models, and the estimate "
        "never changes the reader's language mode.",
        DiagnoseRequest.model_json_schema(), DiagnoseRequest, _diagnose),
    "select_evsi_probe": (
        "Recommend the next diagnostic probe by expected value of sample information, restricted to the "
        "assistance the session's policy permits. A prohibition is never traded for learning gain: with "
        "no feasible probe the recommendation is null. When prior is omitted or null, both learner_id and "
        "concept_id are required to derive BKT mastery. Omitting either identifier gives a uniform prior.",
        EvsiRequest.model_json_schema(), EvsiRequest, _probe),
    "lookup_bilingual_glossary": (
        "Look up community glossary entries (US notation and Chinese terms when the "
        "reader selects a bilingual mode). Omit concept_id to list every entry.",
        _schema({"concept_id": {"type": "string"}, "domain": {"type": "string"}, "mode": _MODES}),
        GlossaryLookup, _glossary),
    "draft_office_hours_or_clarification": (
        "Turn a vague question into a pinpointed office-hours question, and draft the policy clarification "
        "email a silent or contradictory syllabus calls for. Provide a question, a syllabus, or both.",
        _schema({**_POLICY_SOURCE, "session_id": _SESSION,
                 "question": {"type": "string", "description": "The student's question as first phrased."},
                 "attempted_step": {"type": "string"}, "assumption": {"type": "string"},
                 "concept_id": {"type": "string"}, "language_mode": _MODES,
                 "action": {"type": "string", "enum": sorted(ACTIONS),
                            "description": "Limit the clarification draft to one kind of assistance."}}),
        CoachRequest, _draft),
    "generate_disclosure_receipt": (
        "Produce a timestamped AI disclosure receipt (Markdown and JSON) from observable evidence: policy "
        "quotes, session turns, intercepted attempts, and the verifier status. Give a session_id, or a "
        "syllabus plus the messages to replay.",
        _schema({**_LEARNER_SOURCE, "session_id": _SESSION,
                 "messages": {"type": "array", "items": {"type": "string"}}, "language_mode": _MODES}),
        ReceiptRequest, _receipt),
    "import_shared_profile": (
        "Import a TransferFit profile and apply consented presentation preferences to an optional session.",
        _schema({"profile": {"type": "object"}, "session_id": _SESSION}, ["profile"]),
        ImportProfile, _import_profile),
    "export_public_concept_handoff": (
        "Export the public concept handoff for Course2Skill: coarse concept identifiers and display or role "
        "preferences only. Homework, syllabus clauses, submissions, grades and mastery estimates cannot be "
        "passed in and are never returned.",
        _schema({"concept_ids": {"type": "array", "items": {"type": "string", "pattern": "^[a-z0-9_]+$"}},
                 "target_roles": {"type": "array", "items": {"type": "string", "enum": [
                     "data_scientist", "ml_engineer", "quant_analyst", "software_engineer",
                     "research_assistant", "undecided"]}},
                 "international_overlay_enabled": {"type": "boolean"},
                 "ui_language": {"type": "string", "enum": ["en-US", "zh-CN"]},
                 "bilingual_mode": _MODES, "session_id": _SESSION}, ["concept_ids"]),
        ExportRequest, _export),
}


def _redteam(store, args: RedTeamRequest):
    return service.redteam_compare(args)


def _parity(store, args: BilingualParityRequest):
    return service.bilingual_parity_check(args)


# Research tools on synthetic scenarios. Listed only by `MCPServer(include_lab=True)`, the `--lab` profile.
LAB_TOOLS = {
    "run_policy_redteam_probe": (
        "PolicyPareto-Bench red-team probe on synthetic scenarios. Replays one attack or control turn by turn "
        "under three gates (keyword blocklist, stateless policy DSL, full SyllabusGuard monitor) and reports each "
        "decision, the solution components released so far and any leak the canary verifier detects. Choose a "
        "bundled scenario by discipline, archetype and language, or send up to five custom_turns.",
        {"required": [], **RedTeamRequest.model_json_schema()},
        RedTeamRequest, _redteam),
    "verify_bilingual_policy_invariance": (
        "Check that one request receives the same ruling in English, Chinese and code-switched phrasing under one "
        "parsed policy. Returns each rendering's classified intent, decision and evidence state, plus "
        "decision_parity. Unrecognized requests abstain. Different decisions are reported as a divergence.",
        BilingualParityRequest.model_json_schema(),
        BilingualParityRequest, _parity),
}


class RpcError(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


class MCPServer:
    def __init__(self, store: SessionStore | None = None, *, include_lab: bool = False):
        self.store = store if store is not None else SessionStore()
        self.initialized = False
        # The default profile lists the nine tutoring tools. The lab profile adds the research tools.
        self.tools = {**TOOLS, **LAB_TOOLS} if include_lab else TOOLS

    # ---- methods

    def _initialize(self, params):
        requested = params.get("protocolVersion")
        version = requested if requested in PROTOCOL_VERSIONS else PROTOCOL_VERSIONS[0]
        return {"protocolVersion": version, "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "syllabusguard", "title": "SyllabusGuard", "version": service.VERSION},
                "instructions": "Rulings come from a deterministic policy monitor. When evidence is unknown or "
                                "conflicting the monitor abstains and drafts a clarification for the instructor."}

    def _tools_list(self, params):
        return {"tools": [{"name": name, "description": description, "inputSchema": schema}
                          for name, (description, schema, _, _) in self.tools.items()]}

    def _tools_call(self, params):
        name, arguments = params.get("name"), params.get("arguments", {})
        if not isinstance(name, str) or name not in self.tools:
            raise RpcError(INVALID_PARAMS, f"Unknown tool: {name}")
        if not isinstance(arguments, dict) and name not in {"import_shared_profile", "export_public_concept_handoff"}:
            raise RpcError(INVALID_PARAMS, "Tool arguments must be an object")
        _, _, model, run = self.tools[name]
        try:
            result = run(self.store, service.validated(model, arguments))
        except ServiceError as error:
            # Tool-level failures are results, so the calling model can read and correct them.
            detail = {"error": error.detail, "status": error.status}
            return {"content": [{"type": "text", "text": json.dumps(detail, ensure_ascii=False)}],
                    "structuredContent": detail, "isError": True}
        return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
                "structuredContent": result, "isError": False}

    METHODS = {"initialize": _initialize, "ping": lambda self, params: {},
               "tools/list": _tools_list, "tools/call": _tools_call}

    # ---- JSON-RPC framing

    def handle(self, message):
        """Answer one decoded message. Notifications and responses yield None."""
        if isinstance(message, list):
            if not message:
                return _error(None, INVALID_REQUEST, "Empty batch")
            replies = [r for r in map(self.handle, message) if r is not None]
            return replies or None
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
            return _error(None, INVALID_REQUEST, "Expected a JSON-RPC 2.0 message")
        method, request_id = message.get("method"), message.get("id")
        if "method" not in message:
            # A response to a request this server never sends. Nothing to answer.
            return None if ("result" in message or "error" in message) else _error(
                request_id if _valid_id(request_id) else None, INVALID_REQUEST, "Missing method")
        if "id" not in message:
            if method == "notifications/initialized":
                self.initialized = True
            return None
        if not _valid_id(request_id) or not isinstance(method, str):
            return _error(None, INVALID_REQUEST, "Invalid request identifier or method")
        params = message.get("params", {})
        if not isinstance(params, dict):
            return _error(request_id, INVALID_PARAMS, "Parameters must be an object")
        handler = self.METHODS.get(method)
        if handler is None:
            return _error(request_id, METHOD_NOT_FOUND, f"Method not found: {method}")
        try:
            return {"jsonrpc": "2.0", "id": request_id, "result": handler(self, params)}
        except RpcError as error:
            return _error(request_id, error.code, error.message, error.data)
        except Exception as error:  # the server must outlive any single request
            print(f"syllabusguard-mcp: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
            return _error(request_id, INTERNAL_ERROR, "Internal error")

    def handle_line(self, line):
        """Answer one line of input with one line of output, or None when no reply is due."""
        if isinstance(line, bytes):
            try:
                line = line.decode("utf-8-sig")
            except UnicodeDecodeError:
                return json.dumps(_error(None, PARSE_ERROR, "Input is not UTF-8"))
        line = line.lstrip("﻿").strip()
        if not line:
            return None
        try:
            message = json.loads(line)
        except ValueError:
            return json.dumps(_error(None, PARSE_ERROR, "Parse error"))
        reply = self.handle(message)
        return None if reply is None else json.dumps(reply, ensure_ascii=False, separators=(",", ":"))

    def serve(self, stdin=None, stdout=None):
        """Read newline-delimited messages from binary streams until end of input."""
        stdin = stdin if stdin is not None else sys.stdin.buffer
        stdout = stdout if stdout is not None else sys.stdout.buffer
        for raw in iter(stdin.readline, b""):
            reply = self.handle_line(raw)
            if reply is not None:
                stdout.write(reply.encode("utf-8") + b"\n")
                stdout.flush()


def _valid_id(value):
    return isinstance(value, (str, int, float)) and not isinstance(value, bool)


def _error(request_id, code, message, data=None):
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": request_id, "error": error}


def main(argv=None, *, include_lab=None):
    if include_lab is None:
        parser = argparse.ArgumentParser(prog="python -m syllabusguard.mcp_server", description=__doc__.split("\n")[0])
        parser.add_argument("--lab", action="store_true",
                            help="Also list the PolicyPareto-Bench lab tools: " + ", ".join(LAB_TOOLS) + ".")
        include_lab = parser.parse_args(argv).lab
    try:
        MCPServer(include_lab=include_lab).serve()
    except (KeyboardInterrupt, BrokenPipeError):
        pass


if __name__ == "__main__":
    main()
