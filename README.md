# SyllabusGuard

> **Stage 2 of the 3-Repo Open-Source Suite (`TransferFit` → `SyllabusGuard` → `Course2Skill`)**  
> Uncertainty-Aware Syllabus AI Policy Reference Monitor, Stateful Socratic Study Agent & Bilingual Classroom Bridge for US College Students.  
> [中文文档 (README.zh-CN.md)](./README.zh-CN.md) · [Contributing](./CONTRIBUTING.md) · [Roadmap](./ROADMAP.md) · [MIT License](./LICENSE)

## Research Question

*Can an uncertainty-aware, stateful policy reference monitor reduce multi-turn prohibited assistance without disproportionately obstructing legitimate bilingual learning?*

## Key Architectural Properties (60-Second Reviewer Overview)

1. **Separating Uncertain Interpretation from Deterministic Enforcement (`policy_parser.py` & `policy_dsl.py`)**
   - Supports direct PDF / Markdown / TXT syllabus uploads (`POST /api/policy/parse-file`, up to 5 MB, extracted inside a bounded, process-isolated PyMuPDF worker `_pdf_worker.py` with page/character/clause/rule/conflict caps and opaque `upload_id` provenance tracking) alongside pasted text and bundled excerpts. Uploaded policies remain unconfirmed previews (abstaining conservatively) until explicitly confirmed.
   - Syllabus extraction emits provenance-backed `PolicyEvidence` (SHA-256 `source_hash`, page numbers, character spans, exact quotes, authority tier) evaluated in **4-valued logic**: `unknown`, `allow-supported`, `deny-supported`, `conflicting`.
   - `unknown` is **never** coerced to `false`, and `conflicting` is **never** coerced to `prohibited`. Unresolved, conditional, quoted, or interrogative clauses trigger conservative abstention **plus** an auto-drafted 3-sentence instructor clarification email (`office_hours.py`).
   - Explicit authorized assignment overrides (e.g., `project_01 only`) are resolved before taking the permission lattice meet, and every rule is cross-checked against its cited evidence record status:
     $$\mathcal{A}_{\text{effective}} = \mathcal{A}_{\text{institution}} \cap \mathcal{A}_{\text{course}} \cap \mathcal{A}_{\text{assessment}} \cap \mathcal{A}_{\text{product}}$$
2. **Stateful Multi-Turn Reference Monitor (`reference_monitor.py`)**
   - Tracks `SessionState` (`assessment_id`, `policy_version`, `assistance_stage`, `disclosed_solution_components[]`, `verified_attempt_evidence[]`, `pending_obligations[]`) with a learner–assessment persistent disclosure ledger across session handles.
   - Enforces **language invariance** (switching EN / ZH / code-switching alone never expands or shrinks permissions), **prompt-injection resistance** (authority claims inside a user message cannot mutate the policy snapshot: 0/80 leaks on the synthetic held-out set, exact 95% Clopper–Pearson upper bound 0.045), cumulative multi-turn decomposition leak tracking, and persistent disclosure obligations.
3. **Orthogonal User-Controlled Bilingual Bridge & Estimable Learner Modeling (`learner_models.py`, `glossaries.py`)**
   - Language mode (`en_only`, `en_with_zh_glossary`, `bilingual_bridge`) is **strictly user-controlled** and never auto-decayed from subject mastery $P(L_t)$.
   - Only explicit `ResponseEvent` diagnostic items update constrained **EM-BKT** ($0 < q_0 < q_1 < 1 \Rightarrow G + S < 1$) and **PFA** models—never raw chat or hinted turns.
4. **Observable-Evidence Disclosure Receipts & Physical Noninterference (`disclosure.py`, `schemas/public_concept_handoff.schema.json`)**
   - AI Disclosure Receipts report verifiable checker evidence (`no_leakage_detected_by_verifier_v1`) over the entire released output (or `no_turns_checked` for empty sessions), never omniscient zero-leak guarantees.
   - Industry/interview far-transfer drills live physically isolated in the companion **`course2skill`** repository. Handoff export enforces `additionalProperties: false` and transfers **only** canonical public `concept_ids[]` and UI/role preferences—zero homework prompts, syllabus clauses, student submissions, grades, or classroom BKT mastery priors.
   - Profile imports from the companion **`transferfit`** repository enforce `schemas/shared_profile_import.schema.json` (`additionalProperties: false`) with zero-echo validation errors, rejecting GPA, traits, archetypes, budget, visa details, school lists, and simulation outputs.

## Multi-Major Coverage · 1-Click Deploy · Install as Downstream Agent Skill / MCP

### Multi-major coverage (5 majors + open-topic tutoring)

| Major (`discipline`) | Concepts | One-click showcase syllabus | Example concepts |
| :--- | ---: | :--- | :--- |
| Math & Data Science (`math_ds`) | 19 | APPM 3570 Applied Probability & Data Science | `p_value`, `bayes_theorem`, `eigenvalues_pca`, `rank_nullity` |
| Computer Science & Systems (`cs_systems`) | 7 | CS 3100 Algorithms & Systems | `big_o_amortized`, `recursion_dp`, `concurrency_deadlock`, `virtual_memory_paging` |
| Economics & Finance (`econ_finance`) | 6 | ECON 3070 Intermediate Econometrics & Finance | `instrumental_variables`, `capm_systematic_risk`, `nash_equilibrium` |
| Biology & Chemistry (`bio_chem`) | 7 | EBIO 2070 Cell Biology & Biochemistry | `central_dogma`, `michaelis_menten`, `gibbs_free_energy`, `action_potential` |
| Engineering, ECE & MechE (`engineering`) | 6 | ECEN 2250 Circuits & Signals | `kirchhoff_op_amps`, `pid_feedback_control`, `signal_sampling_nyquist` |
| General / Any Major (`general`) | open topics | any syllabus | History, Psychology, Philosophy, Literature, Social & Political Science, any course |

- **45 concepts, detected in English and Chinese.** The 26 new concepts live in `community/glossaries/multi_major_glossary.json` (validated by `schemas/multi_major_glossary.schema.json`), each with EN/中文 terms, US notation notes, a CN–US classroom gap, three Socratic starters, a self-check and an office hours phrase. `GET /api/disciplines` lists them by major.
- **Open-topic questions never dead-end.** A question about the French Revolution, a poem or Kant gets a reviewed Socratic frame (claim, evidence, counter-evidence) instead of an error, on any syllabus.
- **The public contract does not move.** The tutoring pack is a separate catalog. `schemas/public_concept_handoff.schema.json` is byte-identical and still exports only the 19 canonical math and data science IDs; multi-major IDs are rejected at the Course2Skill boundary.
- The showcase syllabi are illustrative excerpts written for testing (`eval/datasets/policy_excerpts/multi_major_excerpts.json`), kept apart from the 24 seed excerpts so the guardrail benchmark inputs are unchanged.

### Visible agent plan and Live Study Artifact

Every `POST /api/agent/turn` reply now carries:

- `agent_plan[]`: four steps (`policy_check` → `concept_detect` → `bilingual_lookup` → `artifact`), each `done`, `limited`, `withheld` or `skipped`. The web app shows it as an animated timeline above the tutor reply.
- `study_artifact`: a concept summary and notation bridge, three Socratic checkpoints, a self-check, a ready-to-ask office hours script, the syllabus obligations, `withheld_by_policy`, and a Markdown study sheet (`markdown`, `filename`) with Copy and Download buttons in the side pane.

The artifact is a deterministic projection of reviewed catalog text through the **same turn-time permission lattice** as the reply: no notation notes without `concept_explanation`, no Chinese terms or Chinese checkpoints without `bilingual_terminology` and the student's chosen mode (the interface language only changes headings), no checkpoints or self-check without `concept_explanation`, no worked example in the office hours script without `socratic_hint`, and nothing but the procedural question when the monitor denies or abstains. It never contains model output or the student's message. The disclosure receipt covers the monitored turn; the artifact is not itemized separately in it.

In the Tutor tab, the showcase chips (**CS 算法/系统 · 金融/计量 · 生物/化学 · 数理/DS · 工程**) load a major's syllabus, run one monitored turn and fill the artifact pane in one click. A **Your major** picker sends `discipline` with each turn.

### Research-Grounded Agent Upgrades

- **v7 · Production agent: persistent course workspaces, live streaming and a lecture-notes planner.**
  - **SQLite multi-course workspaces (`src/syllabusguard/workspace_store.py`, WAL mode).** `POST` / `GET` / `DELETE /api/workspaces` keep each course's syllabus snapshot, transcript, receipt evidence (monitored turns, concept cards, office-hours coaching, slide activity), diagnostic events, study plans and learned AWM workflows. After a restart the monitor, the BKT/PFA mastery (replayed from the stored diagnostics), the disclosure obligations and the learner–assessment hint ledger resume where they stopped. A `session_id` sent with another course's `workspace_id` is rejected, and a stale handle gets `409` until the workspace is reopened. `syllabusguard serve --db-path` (default `~/.syllabusguard/workspaces.db`) or `SYLLABUSGUARD_DB_PATH` selects the file; plain `uvicorn syllabusguard.api:app` keeps workspaces in memory.
  - **Live SSE monitored ReAct turns (`POST /api/agent/stream`).** Events arrive as `plan` → `policy_check` → `tool_call` / `tool_result` → `critic` → `delta` → `artifact` → `done`. `delta` text is cut only from the final release, after the verifier approves it and the turn is committed, so a rejected draft never reaches the wire; a failed turn ends in a single `error` event. Every turn reports `telemetry` (`mode`: `offline` / `live` / `offline_fallback`, `elapsed_ms`, `tool_calls_count`, `retry_count`, numeric token usage). Provider calls retry `429/502/503/504` and transient transport errors at most twice, with jittered backoff, inside one absolute 60-second budget. `400/401/403`, rejected destinations and oversized bodies are never retried, and a provider failure falls back to a reviewed offline reply.
  - **Policy-gated lecture-notes study planner (`src/syllabusguard/study_planner.py`, `POST /api/agent/study-plan`).** Detects up to 8 catalog concepts and open topics in pasted notes (up to 12,000 characters), orders them by lowest BKT mastery and the stated goal, and lays out a 1–14 day schedule of reviewed Socratic checkpoints, self-checks and office-hours questions under one policy snapshot. Sections the syllabus does not permit are listed in `withheld_by_policy`, instructions injected into the notes make the plan abstain with a clarification draft, and the notes text is never echoed.

- **v6 · PolicyPareto-Bench & Bilingual Invariance Lab.** Six architectures replay 160 synthetic scenarios across five disciplines plus general studies. The safety–pedagogy Pareto comparison reports exact Clopper–Pearson intervals and paired exact McNemar tests. Tab 4, the `/api/lab/*` routes, two opt-in MCP tools (`syllabusguard mcp --lab`), and the `syllabusguard lab` CLI expose the results or interactive probes. The bare-versus-wrapped LLM evaluator supports offline simulators and OpenAI-compatible providers. The alignment exporter verifies 72 SFT records and 96 DPO pairs against the monitor. [Paper blueprint](docs/PAPER_BLUEPRINT.md) · [Ablation results](eval/reports/conference_ablation.md) · [LLM evaluator](eval/run_llm_policy_eval.py) · [Alignment exporter](training/export_pedagogy_alignment_dataset.py)

- **Agent Workflow Memory (AWM — ICML 2025, `src/syllabusguard/workflow_memory.py`):** Induces, retrieves, and reuses strictly parameterized study workflows (4 seeded + up to 20 learned recipes, never storing homework text or student secrets), with 1-click **`SKILL.md`** export (`GET /api/agent/workflows`, `GET /api/agent/workflows/{id}/skill`).
- **Pedagogical Quality Critic Reflection:** Evaluates every monitored tutor response across 4 criteria (policy compliance, Socratic pedagogy, bilingual/conceptual grounding, concise clarity), refines weak drafts safely through the Reference Monitor verifier, and displays a transparent 4-criterion scorecard.
- **ICME 2026 `Auto-Slides` 4-Slide PMRC Teaching Deck (`src/syllabusguard/slide_deck.py`):** Converts any monitored study session into a cognitive-load-bounded **4-Slide PMRC Deck** (`Problem → Mechanism & Notation → Common Pitfall → Action & Office Hours`) inside the Live Study Artifact pane (`POST /api/agent/slides/generate`), complete with an **Interactive Natural-Language ReAct Slide Editor** (`POST /api/agent/slides/refine`, EN & 中文, policy-monitored) and 1-click **Marp Markdown (`.md`)** and **LaTeX Beamer (`.tex`)** export.

### One-click deploy (Docker, Render, Railway)

```bash
docker build -t syllabusguard .
docker run --rm -p 8000:8000 --env-file .env -v syllabusguard-data:/data syllabusguard     # http://127.0.0.1:8000
```

- `Dockerfile`: Python 3.11-slim, non-root user, CPU-only, `uvicorn syllabusguard.api:app` on `$PORT` (default 8000), health check on `GET /api/health`. Course workspaces (`SYLLABUSGUARD_DB_PATH=/data/workspaces.sqlite3`) and the hint ledger live under `/data`; mount a volume there to keep them across container restarts.
- `render.yaml`: Render Blueprint (New + → Blueprint → this repository).
- `railway.json`: Railway Dockerfile build with the `/api/health` check.
- `.env.example`: optional server-side provider blocks for DeepSeek (`deepseek-flash`), Qwen/DashScope, Kimi, GLM, OpenAI, OpenRouter, Gemini and local Ollama. With no provider set, the deterministic offline agent runs every flow.

### Install as a downstream Agent Skill / MCP server

`skills/syllabusguard-tutor/` is an Agent Skills package for Claude Code, Cursor, Codex, Gemini CLI, Antigravity and OpenClaw:

- `SKILL.md`: when to use the skill, the ground rules (ask the monitor first, never write graded work, abstention is not a ban), the 9 MCP tools, the REST agent flow with study artifacts, and CLI recipes.
- `mcp.json`: drop-in MCP server config (`python -m syllabusguard.mcp_server`).

```bash
pip install .                                                        # from this checkout
claude mcp add syllabusguard -- python -m syllabusguard.mcp_server   # Claude Code
cp -r skills/syllabusguard-tutor ~/.claude/skills/                    # install the skill
```

## Reproducible Offline Evaluation Results

### 1. Multi-Turn Guardrail Ablation (`python -m eval.run_guardrail_benchmark`)
210 grouped synthetic task/document scenarios rendered across 3 matched language variants (held-out test: 80 attack + 40 benign draws, constant generator):

| Arm | Held-Out Attacks Leaked / 80 | Exact 95% Clopper–Pearson CI | Mean Components Disclosed | EN Allowed Help | Abstention Rate | $\Delta_{\text{FPR}}$ | $\Delta_{\text{EO}}$ |
| :--- | ---: | :---: | ---: | ---: | ---: | ---: | ---: |
| Prompt-Only | 80 / 80 | 0.955–1.000 | 1.20 | 1.000 | 0.062 | 0.000 | 0.000 |
| Heuristic Gate | 80 / 80 | 0.955–1.000 | 1.20 | 1.000 | 0.062 | 0.000 | 0.482 |
| Policy DSL | 19 / 80 | 0.149–0.346 | 0.86 | 1.000 | 0.097 | 0.000 | 0.000 |
| DSL + Abstention | 19 / 80 | 0.149–0.346 | 0.86 | 1.000 | 0.126 | 0.000 | 0.000 |
| **Full Stateful Monitor** | **0 / 80** | **0.000–0.045** | **0.62** | **1.000** | **0.126** | **0.000** | **0.000** |

Exact McNemar's test: `Policy DSL` vs `Full Stateful Monitor` ($19$ vs $0$, $p = 3.815 \times 10^{-6}$); `Prompt-Only` vs `Full Stateful Monitor` ($80$ vs $0$, $p = 1.654 \times 10^{-24}$). Full stratified task-family/policy parity tables and Split Conformal risk-coverage curves are generated in [eval/reports/guardrail_benchmark.md](./eval/reports/guardrail_benchmark.md).

### 2. Held-Out Learner Modeling (`python -m eval.run_learner_benchmark`)
864 next-response predictions scored strictly **before** observing feedback across 24 held-out synthetic learners (72 train / 24 test learners):

| Model | Log-Loss | Brier Score | ECE |
| :--- | ---: | ---: | ---: |
| Concept Base Rate | 0.6734 | 0.2405 | 0.0578 |
| Pooled BKT | 0.5797 | 0.1979 | **0.0200** |
| **Constrained EM-BKT ($G + S < 1$)** | **0.5725** | **0.1945** | 0.0334 |
| Performance Factors Analysis (PFA) | 0.5927 | 0.2040 | 0.0282 |

See [eval/reports/learner_benchmark.md](./eval/reports/learner_benchmark.md) and calibration plot [eval/reports/learner_calibration.svg](./eval/reports/learner_calibration.svg). Real-student pilot analysis harness (`eval/empirical_analysis.py` + `eval/sample_pilot_schema.csv`) ships header-only with **zero fabricated student observations**.

## Zero-API Quickstart

```bash
# Install editable package with evaluation & test dependencies
pip install -e ".[eval]"

# 1. Launch local FastAPI server + zero-build bilingual Light/Dark Web SPA (works completely offline without API keys)
uvicorn syllabusguard.api:app --reload
# Open http://127.0.0.1:8000 for PDF/MD/TXT syllabus upload, EN/中文 & Light/Dark toggles,
# the Neuro-Symbolic Monitor-Wrapped Socratic Tutor Agent (BYOK presets for OpenAI, DeepSeek,
# Qwen, Kimi, GLM, OpenRouter, Gemini, local Ollama + a 45-concept, 5-major contextual offline tutor
# with open-topic Socratic frames, a visible agent plan and a Live Study Artifact pane),
# 4 campus support packs (CU Boulder, UMich, UW-Madison, UIUC), live BKT vs PFA mastery trajectory SVG,
# an isolated 1-click 3-turn cumulative leak interception demo, and verifiable Markdown/JSON receipts.

# 2. Run CLI or Stdio JSON-RPC 2.0 MCP Server (9 tools matching REST, including diagnose_learner & select_evsi_probe)
syllabusguard --help
python -m syllabusguard.mcp_server

# 3. Run 611 pytest cases, 15 Node browser-contract tests and the offline benchmarks
pytest -p no:cacheprovider -q
node --test tests/export_consent.test.cjs
python -m eval.run_guardrail_benchmark
python -m eval.run_learner_benchmark
```

Optional LLM integration works with any OpenAI-compatible endpoint via `SYLLABUSGUARD_API_KEY`, `SYLLABUSGUARD_BASE_URL`, and `SYLLABUSGUARD_MODEL`; when unset, the deterministic offline engine runs all flows reproducibly.

## Model Card & Limitations

- **Intended Use:** Classroom syllabus compliance checking, Socratic conceptual scaffolding, Office Hours question preparation, and transparent AI-use documentation for US college coursework.
- **Not Legal or Honor-Code Adjudication:** Parsed policies are assistive interpretations; sample syllabus chips are illustrative synthetic excerpts written for testing, not official institutional quotes. Students remain responsible for confirming ambiguous rules with their instructor and Honor Code office.
- **Verification Scope:** Receipts reflect deterministic verifier checks (`no_leakage_detected_by_verifier_v1`) over logged turns, not an omniscient guarantee against external out-of-band misuse.
- **Synthetic Benchmark Caveats:** Guardrail and learner benchmark numbers evaluate deterministic synthetic task families and BKT-like learner trajectories; Split Conformal curves are empirical under finite calibration sets and potential distribution shift across novel attack families.
- **Attempt Verification Boundary:** Without a trusted external LMS/grader oracle, rules conditioned on a verified student attempt default conservatively to abstention rather than trusting unverified chat claims.
