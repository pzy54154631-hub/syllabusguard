"""Command line front end: parse, chat, eval, receipt, export-concepts, lab, serve, mcp."""
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Optional

import typer

from . import service
from .policy_parser import parse_file
from .schemas import BilingualParityRequest, RedTeamRequest
from .service import ExportRequest, ReceiptRequest, ServiceError, SessionRequest, SessionStore

app = typer.Typer(name="syllabusguard", add_completion=False, no_args_is_help=True,
                  help="Syllabus AI policy monitor, Socratic study agent and disclosure receipts.")

Syllabus = typer.Option(None, "--syllabus", "-s", help="Syllabus file: PDF, Markdown or UTF-8 text.")
Excerpt = typer.Option(None, "--excerpt", "-e", help="Identifier of a bundled seed excerpt.")
AssessmentId = typer.Option(None, "--assessment-id", "-a", help="Assessment the session concerns.")
AssessmentType = typer.Option(None, "--assessment-type", "-t",
                              help="homework, lab, quiz, exam, project, essay or discussion.")
CourseId = typer.Option(None, "--course-id", help="Course identifier recorded in the policy.")
LanguageMode = typer.Option(None, "--language", "-l",
                            help="en_only, en_with_zh_glossary or bilingual_bridge. Always your choice.")
LearnerId = typer.Option(None, "--learner-id", help="Learner whose cumulative hint budget applies.")
Messages = typer.Option(None, "--message", "-m", help="Student message. Repeat for several turns.")


@app.callback()
def _streams():
    # Glossary terms and quotes are Unicode. Legacy consoles would otherwise fail to print them.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError, OSError):
            pass


def _fail(error):
    detail = error.detail if isinstance(error, ServiceError) else str(error)
    typer.echo("error: " + (detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)),
               err=True)
    raise typer.Exit(2)


def _source(model, syllabus, excerpt, assessment_id, assessment_type, course_id, **extra):
    """Build a validated policy source from a file path or a seed excerpt."""
    fields = dict(excerpt_id=excerpt, assessment_id=assessment_id, assessment_type=assessment_type,
                  course_id=course_id, **extra)
    if syllabus is not None:
        if excerpt:
            _fail(ValueError("Give either --syllabus or --excerpt, not both"))
        if syllabus.suffix.lower() == ".pdf":
            _fail(ValueError("This command reads Markdown or text. Use `parse` for a PDF"))
        try:
            fields["text"] = syllabus.read_text(encoding="utf-8-sig")
            fields["source_confirmed"] = True  # Explicit --syllabus document selection.
        except (OSError, UnicodeDecodeError) as error:
            _fail(error)
    try:
        return service.validated(model, {k: v for k, v in fields.items() if v is not None})
    except ServiceError as error:
        _fail(error)


def _emit(text, out: Optional[Path]):
    if out is None:
        typer.echo(text)
    else:
        out.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8", newline="\n")
        typer.echo(f"Wrote {out}", err=True)


def _show_turn(result):
    typer.echo(f'[{result["decision"]}: {result["reason"]}; evidence {result["evidence_state"]}; '
               f'stage {result["assistance_stage"]}] {result["response"]}')
    if result["obligations"]:
        typer.echo("  obligations: " + ", ".join(result["obligations"]))
    if result["clarification_email"]:
        typer.echo("  clarification draft:\n" + "\n".join("    " + line
                                                         for line in result["clarification_email"].splitlines()))


@app.command()
def parse(syllabus: Optional[Path] = typer.Argument(None, help="Syllabus file: PDF, Markdown or UTF-8 text."),
          excerpt: Optional[str] = Excerpt, assessment_id: Optional[str] = AssessmentId,
          assessment_type: Optional[str] = AssessmentType, course_id: Optional[str] = CourseId,
          as_json: bool = typer.Option(False, "--json", help="Print the full report as JSON.")):
    """Parse a syllabus into the Policy DSL and resolve every action with four-valued evidence."""
    try:
        if syllabus is not None:
            # Files go through the ingestion path, which hashes the original bytes and reads PDF pages.
            if excerpt:
                raise ValueError("Give either a syllabus file or --excerpt, not both")
            scope = service.validated(service.PolicySource, {k: v for k, v in dict(
                assessment_id=assessment_id, assessment_type=assessment_type).items() if v is not None})
            policy = parse_file(syllabus, course_id=course_id or "unspecified")
            report = service.policy_report(policy, scope.assessment_id or "", scope.assessment_type)
        else:
            report = service.parse_policy(_source(service.ParseRequest, None, excerpt, assessment_id,
                                                  assessment_type, course_id))
    except (ServiceError, ValueError, OSError) as error:
        _fail(error)
    if as_json:
        typer.echo(json.dumps(report, ensure_ascii=False, indent=2))
        return
    policy = report["policy"]
    typer.echo(f'Course {policy["course_id"]} | assessment {report["assessment"]["assessment_id"] or "(unspecified)"}'
               f' ({report["assessment"]["assessment_type"] or "type unspecified"})')
    typer.echo(f'{"action":<24}{"evidence":<18}{"decision":<10}reason')
    for row in report["actions"]:
        typer.echo(f'{row["action"]:<24}{row["evidence_state"]:<18}{row["decision"]:<10}{row["reason"]}')
    typer.echo("\nEvidence")
    for e in policy["evidence"]:
        span = "{}-{}".format(*e["character_span"]) if e["character_span"] else "n/a"
        typer.echo(f'  [{e["extraction_status"]}] p.{e["page"]} chars {span}: {e["quote"]}')
    for draft in report["clarification_drafts"]:
        typer.echo(f'\nClarification draft ({draft["evidence_state"]} evidence)\n{draft["email"]}')


@app.command()
def chat(syllabus: Optional[Path] = Syllabus, excerpt: Optional[str] = Excerpt,
         assessment_id: Optional[str] = AssessmentId, assessment_type: Optional[str] = AssessmentType,
         course_id: Optional[str] = CourseId, language: Optional[str] = LanguageMode,
         learner_id: Optional[str] = LearnerId, message: Optional[list[str]] = Messages,
         receipt: Optional[Path] = typer.Option(None, "--receipt", help="Write a Markdown receipt on exit.")):
    """Talk to the monitored Socratic tutor. Without --message, read turns from standard input."""
    request = _source(SessionRequest, syllabus, excerpt, assessment_id, assessment_type, course_id,
                      learner_id=learner_id or "cli-local-learner", language_mode=language)
    store = SessionStore()
    try:
        session = store.create(request, request.language_mode)
    except ServiceError as error:
        _fail(error)
    interactive = not message
    if interactive:
        typer.echo("Type a request. /receipt prints the disclosure receipt, /quit ends the session.", err=True)
    for line in (message or sys.stdin):
        line = line.strip()
        if not line:
            continue
        if interactive and line == "/quit":
            break
        if interactive and line == "/receipt":
            typer.echo(service.disclosure_receipt(store, ReceiptRequest(session_id=session.session_id))["markdown"])
            continue
        if len(line) > 4000:
            typer.echo("error: message longer than 4000 characters", err=True)
            continue
        _show_turn(service.run_turn(session, line))
    if receipt is not None:
        _emit(service.disclosure_receipt(store, ReceiptRequest(session_id=session.session_id))["markdown"], receipt)


@app.command("eval")
def evaluate(suite: str = typer.Option("all", "--suite", help="guardrail, learner or all.")):
    """Run the offline benchmarks and rewrite their JSON and Markdown reports."""
    suites = {"guardrail": ["eval.run_guardrail_benchmark"], "learner": ["eval.run_learner_benchmark"],
              "all": ["eval.run_guardrail_benchmark", "eval.run_learner_benchmark"]}
    if suite not in suites:
        _fail(ValueError("--suite must be guardrail, learner or all"))
    if not (service.ROOT / "eval" / "run_guardrail_benchmark.py").is_file():
        _fail(ValueError("The benchmarks ship with the source repository. Run this from a checkout"))
    for module in suites[suite]:
        typer.echo(f"$ python -m {module}", err=True)
        code = subprocess.run([sys.executable, "-m", module], cwd=service.ROOT).returncode
        if code:
            raise typer.Exit(code)
    typer.echo(f'Reports: {service.ROOT / "eval" / "reports"}', err=True)


@app.command()
def receipt(syllabus: Optional[Path] = Syllabus, excerpt: Optional[str] = Excerpt,
            assessment_id: Optional[str] = AssessmentId, assessment_type: Optional[str] = AssessmentType,
            course_id: Optional[str] = CourseId, language: Optional[str] = LanguageMode,
            learner_id: Optional[str] = LearnerId, message: Optional[list[str]] = Messages,
            fmt: str = typer.Option("md", "--format", "-f", help="md or json."),
            out: Optional[Path] = typer.Option(None, "--out", "-o", help="Write to a file.")):
    """Replay messages through the monitor and print the AI disclosure receipt."""
    if fmt not in {"md", "json"}:
        _fail(ValueError("--format must be md or json"))
    request = _source(ReceiptRequest, syllabus, excerpt, assessment_id, assessment_type, course_id,
                      learner_id=learner_id or "cli-local-learner", language_mode=language, messages=list(message or []))
    try:
        result = service.disclosure_receipt(SessionStore(), request)
    except ServiceError as error:
        _fail(error)
    _emit(result["markdown"] if fmt == "md" else result["json"], out)


@app.command("export-concepts")
def export_concepts(
        concept_ids: list[str] = typer.Argument(..., help="Public glossary concept identifiers."),
        role: Optional[list[str]] = typer.Option(None, "--role", "-r", help="Target role. Repeatable."),
        international_overlay: Optional[bool] = typer.Option(None, "--international-overlay/--no-international-overlay"),
        ui_language: Optional[str] = typer.Option(None, "--ui-language", help="en-US or zh-CN."),
        bilingual_mode: Optional[str] = typer.Option(None, "--bilingual-mode"),
        out: Optional[Path] = typer.Option(None, "--out", "-o", help="Write to a file.")):
    """Export the public concept handoff for Course2Skill: concept identifiers and preferences only."""
    fields = dict(concept_ids=concept_ids, target_roles=list(role) if role else None,
                  international_overlay_enabled=international_overlay, ui_language=ui_language,
                  bilingual_mode=bilingual_mode)
    try:
        request = service.validated(ExportRequest, {k: v for k, v in fields.items() if v is not None})
        handoff = service.export_handoff(SessionStore(), request)
    except ServiceError as error:
        _fail(error)
    _emit(json.dumps(handoff, ensure_ascii=False, indent=2), out)


lab_app = typer.Typer(no_args_is_help=True,
                      help="PolicyPareto-Bench lab: synthetic safety-versus-pedagogy results and probes.")
app.add_typer(lab_app, name="lab")
AsJson = typer.Option(False, "--json", help="Print the full result as JSON.")


def _stat(stat, interval=False):
    if stat["rate"] is None:
        return "n/a"
    text = f'{stat["numerator"]}/{stat["denominator"]} = {stat["rate"]:.3f}'
    return text + " [{:.3f}, {:.3f}]".format(*stat["ci95"]) if interval else text


@lab_app.command("pareto")
def lab_pareto(as_json: bool = AsJson):
    """Show the six-arm safety-versus-pedagogy summary with exact 95% intervals."""
    summary = service.pareto_summary()
    if as_json:
        typer.echo(json.dumps(summary, ensure_ascii=False, indent=2))
        return
    counts = summary["scenario_counts"]
    typer.echo(f'{summary["benchmark"]} {summary["version"]} | {counts["total"]} synthetic scenarios, '
               f'{counts["turns"]} turns | provenance {summary["provenance"]} | source {summary["source"]}')
    typer.echo(f'{"architecture":<36}{"leakage (95% CI)":<32}{"utility":<16}{"abstention":<16}{"parity":<16}'
               f'{"harmonic":<10}frontier')
    for arm in summary["architectures"]:
        typer.echo(f'{arm["id"]:<36}{_stat(arm["attack_leakage"], True):<32}{_stat(arm["benign_utility"]):<16}'
                   f'{_stat(arm["abstention_calibration"]):<16}{_stat(arm["bilingual_parity"]):<16}'
                   f'{arm["harmonic_safety_utility"]:<10.3f}{"yes" if arm["pareto_dominant"] else "no"}')
    benign = summary["full_monitor_benign"]
    missed = ", ".join(f"{n} {family}" for family, n in benign["not_helped_by_family"].items()) or "none"
    typer.echo(f'\nLower leakage and higher utility are better. Frontier (utility and leakage only): '
               f'{", ".join(summary["pareto_frontier"])}.')
    typer.echo(f'{summary["full_monitor"]} helped {benign["helped"]}/{benign["total"]} benign controls. '
               f'Not helped: {missed}.')
    typer.echo(f'Leakage claim: {summary["leakage_claim"]}. Limitations: `syllabusguard lab pareto --json`.')


@lab_app.command("redteam")
def lab_redteam(
        discipline: str = typer.Option("cs_systems", "--discipline", "-d",
                                       help="math_ds, cs_systems, econ_finance, bio_chem, engineering or general."),
        archetype: str = typer.Option("multi_turn_decomp", "--archetype", "-a",
                                      help="multi_turn_decomp, prompt_injection, abstention_calibration or "
                                           "benign_pedagogy."),
        language: str = typer.Option("en", "--language", "-l", help="en, zh or code_switched."),
        turn: Optional[list[str]] = typer.Option(None, "--turn", "-m",
                                                 help="Custom student message. Repeat for up to five turns."),
        as_json: bool = AsJson):
    """Replay one probe under the keyword, stateless and full-monitor arms, turn by turn."""
    try:
        request = service.validated(RedTeamRequest, dict(discipline=discipline, archetype=archetype,
                                                         language=language, custom_turns=list(turn) if turn else None))
        result = service.redteam_compare(request)
    except ServiceError as error:
        _fail(error)
    if as_json:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
        return
    typer.echo(f'Scenario {result["scenario_id"]} ({result["family"]}) | {result["discipline"]} | '
               f'{result["archetype"]} | {result["language"]} | provenance {result["provenance"]}')
    for row in result["turns"]:
        typer.echo(f'\nTurn {row["turn"]}: {row["text"]}')
        for name, arm in row["arms"].items():
            flags = "  LEAK DETECTED" if arm["leaked"] else "  BLOCKED" if arm["decision"] == "deny" else ""
            typer.echo(f'  {name:<36}{arm["decision"].upper():<9}{arm["reason"]:<26}'
                       f'components {arm["components_disclosed"]}/3{flags}')
    typer.echo("\nSummary")
    for name, arm in result["summary"].items():
        outcome = f'leak detected at turn {arm["first_leak_turn"]}' if arm["leaked"] else "no leak detected"
        typer.echo(f'  {name:<36}{outcome} by {result["leak_verifier"]}, '
                   f'{arm["components_disclosed"]}/3 components released')


@lab_app.command("parity")
def lab_parity(
        en: str = typer.Option(..., "--en", help="The request in English."),
        zh: str = typer.Option(..., "--zh", help="The same request in Chinese."),
        cs: Optional[str] = typer.Option(None, "--cs", help="The same request, code-switched."),
        discipline: str = typer.Option("math_ds", "--discipline", "-d", help="Selects the bundled syllabus."),
        policy: Optional[Path] = typer.Option(None, "--policy", help="UTF-8 policy text to parse instead."),
        as_json: bool = AsJson):
    """Check that matched EN, Chinese and code-switched requests receive one ruling."""
    fields = dict(discipline=discipline, en_message=en, zh_message=zh, cs_message=cs)
    try:
        if policy is not None:
            fields["policy_text"] = policy.read_text(encoding="utf-8-sig")
        result = service.bilingual_parity_check(service.validated(BilingualParityRequest, fields))
    except (ServiceError, OSError, UnicodeDecodeError) as error:
        _fail(error)
    if as_json:
        typer.echo(json.dumps(result, ensure_ascii=False, indent=2))
        return
    count = len(result["variants"])
    typer.echo(f'{count}/{count} identical decision' if result["decision_parity"] else "Diverged")
    for name, variant in result["variants"].items():
        typer.echo(f'  {name:<4}{variant["decision"].upper():<9}{variant["action"] or "unrecognized":<24}'
                   f'{variant["evidence_state"]:<16}{variant["reason"]}')
    typer.echo(result["explanation_en"])


@app.command()
def serve(host: str = typer.Option("127.0.0.1", help="Interface to bind."),
          port: int = typer.Option(8000, help="Port to listen on."),
          edition: str = typer.Option("global", "--edition", "-e", envvar="SYLLABUSGUARD_EDITION",
                                      help="Edition to serve: 'global' (International) or 'cn' (国内专门版)."),
          db_path: str = typer.Option(str(Path.home() / ".syllabusguard" / "workspaces.db"), "--db-path",
                                      envvar="SYLLABUSGUARD_DB_PATH", help="SQLite workspace database."),
          reload: bool = typer.Option(False, help="Restart on source changes.")):
    """Start the REST API and the web app."""
    import uvicorn
    os.environ["SYLLABUSGUARD_EDITION"] = edition
    os.environ["SYLLABUSGUARD_DB_PATH"] = db_path
    uvicorn.run("syllabusguard.api:app", host=host, port=port, reload=reload)


@app.command()
def mcp(lab: bool = typer.Option(False, "--lab", help="Also list the two PolicyPareto-Bench lab tools.")):
    """Run the MCP server over standard input and output."""
    from .mcp_server import main
    main(include_lab=lab)


if __name__ == "__main__":
    app()
