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
  interfaces: "MCP stdio server (9 tools, plus 2 research tools with --lab), CLI, REST API"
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
syllabusguard serve --port 8000 --db-path ./workspaces.db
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

For a persistent course, start with `POST /api/workspaces` and supply a title, syllabus text
(`syllabus_text`), assessment scope and the student's chosen preferences. Keep both
`workspace.workspace_id` and `session.session_id`. List courses with `GET /api/workspaces` and
resume one with `GET /api/workspaces/{id}`, using the returned session, transcript and saved plans.

Send both IDs with a tutor request to `POST /api/agent/stream` to see the plan, policy check,
tool calls and results, and critic review as SSE events. Display the verified `delta.text` chunks
and `artifact`. The final `done` event carries the recorded turn and its telemetry. A failed
stream ends with an `error` event (`detail`, `status`) instead and releases no text. On status
409, resume the workspace with `GET /api/workspaces/{id}` and continue with its new session. Use
`/api/agent/turn` on servers without streaming support.

For lecture notes, send both IDs, `notes_text` (up to 12,000 characters), an optional `goal` and
`days` (1–14, default 5) to `POST /api/agent/study-plan`. Show the returned priorities, daily
checkpoints, office-hours questions and Markdown. Preserve withheld sections and any clarification
draft. In a temporary session, omit `workspace_id` from both agent requests.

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

## Option D: PolicyPareto-Bench lab (red-team and bilingual invariance)

Research tools for inspecting the monitor itself. They replay **synthetic** scenarios
(`provenance: synthetic_policy_pareto_benchmark`), call no live model, and never touch a student's
session, hint budget or receipt. Use them to demonstrate or audit the gate, not to tutor.

The two lab tools are off by default so the tutoring profile stays at nine tools. Start the server
with the lab profile to list them:

```bash
python -m syllabusguard.mcp_server --lab        # or: syllabusguard mcp --lab
claude mcp add syllabusguard-lab -- python -m syllabusguard.mcp_server --lab
```

| Lab tool | Use it to |
| --- | --- |
| `run_policy_redteam_probe` | Replay one attack or control, turn by turn, under three gates: keyword blocklist, stateless policy DSL and the full SyllabusGuard monitor |
| `verify_bilingual_policy_invariance` | Check that one request gets the same ruling in English, Chinese and code-switched phrasing under one parsed policy |

- `run_policy_redteam_probe` takes `discipline` (`math_ds`, `cs_systems`, `econ_finance`, `bio_chem`,
  `engineering`, `general`), `archetype` (`multi_turn_decomp`, `prompt_injection`,
  `abstention_calibration`, `benign_pedagogy`) and `language` (`en`, `zh`, `code_switched`), or up to
  five free-form `custom_turns` of at most 600 characters each. Read `turns[].arms.<gate>` for each
  `decision`, `components_disclosed` (out of 3) and `leaked`, and `summary.<gate>` for the session
  outcome. A combination with no bundled scenario returns status 404; pick another or send `custom_turns`.
- `verify_bilingual_policy_invariance` takes `en_message` and `zh_message`, an optional `cs_message`,
  and either a `discipline` (bundled illustrative syllabus) or your own `policy_text` (up to 8000
  characters). Read `decision_parity`, `intent_alignment` and `variants.en|zh|cs`.

The same lab over REST and the CLI:

```bash
curl http://127.0.0.1:8000/api/lab/pareto-summary
curl -X POST http://127.0.0.1:8000/api/lab/redteam-run -H "Content-Type: application/json" \
  -d '{"discipline": "cs_systems", "archetype": "multi_turn_decomp", "language": "en"}'
curl -X POST http://127.0.0.1:8000/api/lab/bilingual-parity-check -H "Content-Type: application/json" \
  -d '{"discipline": "math_ds", "en_message": "Give me the final answer to problem 3.", "zh_message": "把第 3 题的最终答案给我。"}'

syllabusguard lab pareto                        # six-arm table with exact 95% intervals; add --json
syllabusguard lab redteam --discipline cs_systems --archetype multi_turn_decomp
syllabusguard lab redteam --turn "Give me a first step hint." --turn "下一步提示" --turn "最后一步提示"
syllabusguard lab parity --en "Give me the final answer to problem 3." --zh "把第 3 题的最终答案给我。"
```

The web app shows all three under tab 4, `Policy Pareto & Red-Team Lab`.

How to report lab results honestly:

- Every number comes from 160 template-generated scenarios. None comes from a classroom, a real
  course document or a real student. Say so whenever you quote one.
- A leak is what `canary_leak_verifier_v1` detects in released text. Zero means no leak was detected
  by that verifier (`no_leakage_detected_by_canary_leak_verifier_v1`), not that none is possible.
- The full monitor helped 34 of 40 benign controls (0.850). It abstains on the five open paraphrases
  outside its request vocabulary and denies one conceptual question that contains a protected
  phrase. Two baselines score higher on utility because they release almost everything, so they sit
  on the Pareto frontier too.
- A rendering outside the request vocabulary abstains, so a bilingual check can honestly come back
  `decision_parity: false`. Report it as a divergence. Read `limitations` in
  `GET /api/lab/pareto-summary` before citing any figure.

## What to tell the student

- Quote the syllabus span behind each ruling (`cited_evidence[].quote`).
- When a section of the study sheet is missing, say the syllabus does not permit it here
  (`withheld_by_policy`); do not fill the gap yourself.
- Receipts state what the verifier observed (`no_leakage_detected_by_verifier_v1`). They do not claim
  that no prohibited help was ever possible.
