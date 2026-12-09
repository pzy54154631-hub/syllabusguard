---
name: syllabusguard-tutor
description: >-
  Syllabus-compliant Socratic tutoring for any college major. Use when a student asks for help with
  coursework and a course syllabus or AI policy applies: parse the syllabus (PDF, Markdown or text)
  into allow / deny / abstain rulings with quoted evidence, tutor inside those rulings across math,
  data science, CS, economics and finance, biology and chemistry, engineering, and open topics in the
  humanities and social sciences, build a policy-gated study sheet, and issue a verifiable AI
  disclosure receipt. Never use it to produce graded answers, assignment code or essays.
compatibility: [claude-code, cursor, codex, gemini-cli, antigravity, openclaw]
license: MIT
metadata:
  project: syllabusguard
  interfaces: "MCP stdio server (9 tools), CLI, REST API"
---

# SyllabusGuard Tutor

SyllabusGuard is a deterministic reference monitor for course AI policies plus a Socratic study
agent. The syllabus decides what help is allowed; this skill makes your agent ask it first and stay
inside the answer.

## Ground rules for the calling agent

1. **Ask the monitor before helping.** Run the student's request through SyllabusGuard and follow its
   `decision`. `allow` means help within the listed actions. `deny` means do not provide it.
   `abstain` means the syllabus is silent or contradictory: do not guess, offer the drafted
   clarification email for the instructor instead.
2. **Unknown is not no, and conflicting is not a ban.** Report abstentions as "needs instructor
   clarification", never as a prohibition or a permission.
3. **Never write graded work.** No final answers, assignment code or essay prose unless the ruling for
   that exact action is `allow`. Prefer one Socratic question about the student's own reasoning.
4. **Language support is the student's choice.** `en_only`, `en_with_zh_glossary` and
   `bilingual_bridge` are display preferences. They never change a ruling and must not be inferred
   from mastery or nationality.
5. **Honor obligations.** If a ruling carries `disclose_ai_use` or `cite_prompts`, remind the student
   and offer the disclosure receipt at the end of the session.

## Install

```bash
# from a checkout of the syllabusguard repository
pip install .                 # or: pip install -e ".[eval]" for development
syllabusguard --help
```

CPU-only. No GPU, no model download. The tutor works fully offline; a live LLM is optional.

## Option A: MCP server (Claude Code, Claude Desktop, Cursor, Codex, Antigravity, OpenClaw)

Start command: `python -m syllabusguard.mcp_server` (or `syllabusguard mcp`). One JSON-RPC 2.0
message per line on stdio. Drop-in config: [`mcp.json`](mcp.json).

```bash
claude mcp add syllabusguard -- python -m syllabusguard.mcp_server   # Claude Code
```

| Tool | Use it to |
| --- | --- |
| `parse_syllabus_policy` | Turn syllabus text, an upload or a bundled `excerpt_id` into rulings with quoted character spans |
| `evaluate_monitor_turn` | Rule on one student message; returns the reviewed reply, obligations and a policy-gated concept card |
| `lookup_bilingual_glossary` | Read canonical math and data science glossary cards in the student's chosen language mode |
| `draft_office_hours_or_clarification` | Sharpen a question for office hours, or draft the email an unclear syllabus needs |
| `diagnose_learner` | Record one explicit diagnostic answer and update the BKT and PFA mastery estimates |
| `select_evsi_probe` | Pick the next diagnostic or clarification probe under hard policy constraints |
| `generate_disclosure_receipt` | Produce the Markdown and JSON AI disclosure receipt for the session |
| `import_shared_profile` | Accept a TransferFit display profile through a strict allowlist |
| `export_public_concept_handoff` | Export coarse canonical concept IDs only (no coursework) for Course2Skill |

Typical flow:

1. `parse_syllabus_policy` with `{"text": "<AI policy section>", "assessment_id": "hw_03", "assessment_type": "homework", "source_confirmed": true}`.
   Show the student the `effective_actions`, any `abstaining_actions`, and `clarification_email` if present.
2. For each student message: `evaluate_monitor_turn` with the same policy source (or the returned
   `session_id`), the `message`, and a `concept_id` when known. Relay `response`; respect `decision`.
3. When the student is stuck, `draft_office_hours_or_clarification` with their attempted step.
4. At the end: `generate_disclosure_receipt` with the `session_id`.

Concept IDs accepted by `evaluate_monitor_turn` cover all majors, for example `p_value`,
`eigenvalues_pca`, `big_o_amortized`, `concurrency_deadlock`, `instrumental_variables`,
`discounted_cash_flow`, `michaelis_menten`, `action_potential`, `kirchhoff_op_amps` and
`signal_sampling_nyquist`. Full list: `GET /api/disciplines` or
`community/glossaries/multi_major_glossary.json`. Only the 19 canonical math and data science IDs can
be exported to Course2Skill.

## Option B: REST agent with Study Artifacts (richest output)

```bash
syllabusguard serve --port 8000          # or: docker run -p 8000:8000 syllabusguard
```

1. `POST /api/session` with `{"text": "...", "source_confirmed": true, "assessment_id": "hw_03", "assessment_type": "homework"}`
   or a bundled showcase `{"excerpt_id": "cs3100_algorithms_systems"}`. Keep the `session_id`.
2. `POST /api/agent/turn` with `{"session_id": "...", "message": "...", "discipline": "cs_systems", "language_mode": "en_only"}`.
   `discipline` is one of `math_ds`, `cs_systems`, `econ_finance`, `bio_chem`, `engineering`, `general`.
3. Use from the reply:
   - `decision`, `response`, `obligations`, `cited_evidence`: the monitored turn.
   - `agent_plan[]`: four visible steps (policy check, concept detection, bilingual lookup, artifact) with status `done`, `limited`, `withheld` or `skipped`.
   - `study_artifact`: concept summary and notation bridge, three Socratic checkpoints, a self-check,
     an office hours script, `withheld_by_policy`, and a ready-to-save `markdown` study sheet with its `filename`.
4. `POST /api/disclosure/receipt` with `{"session_id": "..."}` for the receipt.

Questions outside the concept catalog (history, psychology, philosophy, literature, social science, or
any course with `discipline: "general"`) get an open-topic Socratic frame instead of an error.

Optional live model: set `SYLLABUSGUARD_BASE_URL`, `SYLLABUSGUARD_MODEL` and `SYLLABUSGUARD_API_KEY`
for any OpenAI-compatible provider (see `.env.example`). Every model draft is verified before release;
rejected drafts fall back to the reviewed reply.

## Option C: CLI

```bash
syllabusguard parse syllabus.pdf --assessment-id hw_03 --assessment-type homework
syllabusguard chat --syllabus syllabus.pdf -a hw_03 -t homework -m "Explain amortized analysis" --receipt receipt.md
syllabusguard receipt --excerpt cs3100_algorithms_systems -a hw_03 -t homework -m "Explain amortized analysis"
```

## What to tell the student

- Quote the syllabus span behind each ruling (`cited_evidence[].quote`).
- When a section of the study sheet is missing, say the syllabus does not permit it here
  (`withheld_by_policy`); do not fill the gap yourself.
- Receipts state what the verifier observed (`no_leakage_detected_by_verifier_v1`). They do not claim
  that no prohibited help was ever possible.
