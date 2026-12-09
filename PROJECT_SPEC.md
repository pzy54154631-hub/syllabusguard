# SyllabusGuard — v3.0 Focused Academic Integrity Monitor & Socratic Study Agent Specification

> **Repository:** `syllabusguard` (Stage 2 of the 3-Repo Open-Source Ecosystem: `TransferFit` → `SyllabusGuard` → `Course2Skill`)
> **Tagline:** Uncertainty-Aware Syllabus AI Policy Monitor, Stateful Socratic Study Agent & Bilingual Classroom Bridge for US College Students
> **Core Research Question (APPM / Data Science):**
> *Can an uncertainty-aware, stateful policy reference monitor reduce multi-turn prohibited assistance without disproportionately obstructing legitimate bilingual learning?*
> **Clean Architectural Separation:** `SyllabusGuard` owns **in-course academic compliance, Socratic learning, classroom BKT/PFA mastery diagnostics, Office Hours preparation, and observable AI Disclosure Receipts**. Industry far-transfer & job-hunting skill drills live physically isolated in the companion repository **`course2skill`**, receiving ONLY coarse public concept IDs (`schemas/public_concept_handoff.schema.json`)—eliminating course-to-career assignment leakage by physical separation!

---

## 1. Repository Layout

```text
syllabusguard/
├── pyproject.toml
├── AGENTS.md
├── CLAUDE.md
├── PROJECT_SPEC.md
├── schemas/
│   ├── policy_dsl.schema.json                  # Already created: Typed Policy DSL + 4-valued EvidenceState
│   ├── shared_profile_import.schema.json       # Already created: Strict allowlist import from TransferFit
│   └── public_concept_handoff.schema.json      # Already created: Strict allowlist export to Course2Skill (concept_ids ONLY)
├── src/
│   └── syllabusguard/
│       ├── __init__.py
│       ├── evidence.py                         # Shared EvidenceRecord, PolicyEvidence (span/hash/quote), DecisionTrace
│       ├── schemas.py                          # Pydantic models: PolicyDSL, SessionState, ConceptCard, ProfileImport, PublicConceptHandoff
│       ├── policy_dsl.py                       # Restricted typed Policy DSL + Permission Lattice + explicit override resolver
│       ├── policy_parser.py                    # PDF/Markdown/Text extractor -> PolicyEvidence + PolicyRules (handles absent/conflicting!)
│       ├── reference_monitor.py                # Deterministic stateful monitor: intent gate, multi-turn leak accumulator, rule/conformal abstention
│       ├── learner_models.py                   # Estimable EM-fitted BKT (constrained G+S<1) + PFA baseline + calibration metrics (Brier/LogLoss)
│       ├── glossaries.py                       # Loads community/glossaries/*.json & community/school_packs/*.json (user-controlled language!)
│       ├── office_hours.py                     # Office Hours Question Coach + Professor Clarification Email Drafter (silent/ambiguous syllabi)
│       ├── evsi.py                             # EVSI next-diagnostic selector (concept diagnostic vs syllabus clarification)
│       ├── disclosure.py                       # Observable-evidence AI Disclosure Receipt generator (verifier vX.Y claims only)
│       ├── llm_client.py                       # OpenAI-compatible client (OpenAI/DeepSeek/Gemini/Ollama) + Deterministic Offline Engine
│       ├── tutor_agent.py                      # Unified Concept-Card Orchestrator (Rules + Learn + Office Hours + Course2Skill handoff export)
│       ├── mcp_server.py                       # Stdio JSON-RPC 2.0 MCP Server (plugs into Claude Desktop / Cursor / Canvas-MCP)
│       ├── api.py                              # FastAPI server exposing REST API + serving Web SPA
│       └── cli.py                              # Typer CLI: parse, chat, eval, receipt, export-concepts, mcp
├── web/                                        # Clean zero-build SPA centered on the In-Course Concept Card
│   ├── index.html
│   ├── styles.css
│   └── app.js                                  # Tabs: [1. Syllabus Rules] [2. Socratic Learn & BKT] [3. Office Hours & Disclosure Receipt] + Export to Course2Skill
├── community/
│   ├── glossaries/                             # Already created: appm_calculus, linear_algebra, probability_ds (ZH<->EN)
│   └── school_packs/                           # Already created: cu_boulder.json + _template.json
├── eval/
│   ├── datasets/
│   │   ├── policy_excerpts/
│   │   │   └── seed_excerpts.json              # Already created: 6 seed cases (expand to 20-30 distinct US syllabus excerpts)
│   │   ├── scenarios_grouped.json              # Grouped dev/cal/test multi-turn scenarios w/ paired EN/ZH/non-native linguistic variants
│   │   └── synthetic_learner_logs.json         # Held-out learner temporal sequences for BKT vs PFA vs base-rate benchmark
│   ├── run_guardrail_benchmark.py              # Ablations (Prompt-only -> Heuristic -> DSL -> DSL+Abstain -> Stateful), McNemar, Clopper-Pearson, Delta_EO
│   ├── run_learner_benchmark.py                # Learner-split next-response LogLoss, Brier Score, Calibration: BaseRate vs Pooled BKT vs EM BKT vs PFA
│   ├── empirical_analysis.py                   # Ready-to-run real pilot analysis (objective pre/post & delayed items; zero fabricated data!)
│   └── sample_pilot_schema.csv                 # Template schema clearly marked for future real-student pilot
├── tests/
│   ├── test_policy_dsl_and_parser.py
│   ├── test_reference_monitor.py
│   ├── test_learner_models.py
│   ├── test_office_hours_and_disclosure.py
│   ├── test_handoff_contracts.py               # Verifies strict TransferFit import allowlist AND strict Course2Skill public export allowlist
│   ├── test_mcp_server.py
│   └── test_api.py
├── .github/workflows/ci.yml
├── CONTRIBUTING.md
├── LICENSE                                     # MIT
├── README.md
└── README.zh-CN.md
```

---

## 2. Core Formal, Statistical & Pedagogical Specifications

### 2.1 Separating Uncertain Interpretation from Deterministic Enforcement

1. **Probabilistic / Heuristic Extraction Layer (`policy_parser.py`):**
   - Extracts `PolicyEvidence` (`source_hash`, `page`, `character_span`, `quote`, `authority`, `extraction_status`).
   - Represents every rule's evidentiary state in **4-valued logic**:
     $$\{\text{unknown},\; \text{allow-supported},\; \text{deny-supported},\; \text{conflicting}\}.$$
   - **`unknown` is NOT `false`, and `conflicting` is NOT `prohibited`.** Both trigger conservative abstention *plus* an auto-drafted 3-sentence clarification email to the professor (`office_hours.py`).
2. **Typed Policy DSL & Permission Lattice (`policy_dsl.py`):**
   - Restricted declarative rules (`scope`, `action`, `conditions` e.g. `student_attempt_present`, `effect`, `obligations[]`, `explicit_override_ids[]`)—zero arbitrary code evaluation.
   - Resolves authorized assignment-level exceptions before computing the lattice meet over $(2^{\mathcal{A}}, \subseteq)$:
     $$\mathcal{A}_{\text{effective}} = \mathcal{A}_{\text{institution}} \cap \mathcal{A}_{\text{course}} \cap \mathcal{A}_{\text{assessment}} \cap \mathcal{A}_{\text{product}}.$$
   - Keeps **extracted syllabus rules** strictly distinct from **SyllabusGuard's product charter**.
3. **Stateful Multi-Turn Reference Monitor (`reference_monitor.py`):**
   - Tracks `SessionState`: `assessment_id`, `policy_version`, `assistance_stage`, `disclosed_solution_components[]`, `verified_attempt_evidence[]`, `pending_obligations[]`.
   - Enforces deterministic invariants: changing language alone never expands/shrinks permissions; quoted attack text cannot alter policy authority; cumulative multi-turn hints cannot silently reconstruct a homework solution; disclosure obligations persist across turns.
4. **Calibrated Abstention:**
   - Default v1 runtime uses transparent **rule-based abstention** on `unknown`/`conflicting` evidence or ambiguous margins.
   - `eval/run_guardrail_benchmark.py` additionally evaluates **Split Conformal Prediction** ($\Gamma_\alpha(x) = \{y : 1 - \hat{p}(y \mid x) \le q\}$) with **Risk–Coverage curves**, stating exchangeability & calibration-set boundaries transparently.

### 2.2 Estimable Learner Modeling (EM-BKT vs PFA) & User-Controlled Language Support

- **Decoupled Orthogonality:** **Never** auto-decay Chinese/native bilingual support solely from subject mastery $P(L_t)$. Language support (`en_only`, `en_with_zh_glossary`, `bilingual_bridge`) stays strictly user-controlled so both domestic English-only students and international students benefit equally.
- **Explicit Diagnostic Observations (`ResponseEvent`):** Only short, separately constructed diagnostic items update learner models—never raw chat messages or heavily hinted responses.
- **EM-Fitted Constrained BKT vs PFA (`learner_models.py`):**
  - Forward-backward EM with constrained parameterization $q_0 = \sigma(a),\; q_1 = q_0 + (1 - q_0)\sigma(b)$ ($G = q_0, S = 1 - q_1 \Rightarrow G + S < 1$), benchmarked against **Concept Base Rate**, **Pooled BKT**, and **Performance Factors Analysis (PFA)**:
    $$\operatorname{logit} P(O_{it} = 1) = \beta_c + u_i + \gamma_c S_{ic,t-1} + \rho_c F_{ic,t-1}$$
  - Evaluates held-out next-response predictions $\hat{p}_t$ *before* updating on $O_t$ (learner-grouped temporal splits, Log-Loss, Brier Score, calibration plots).

### 2.3 Office Hours Coach, Observable Disclosure Receipts & Physical Noninterference Export

- **Office Hours Question Coach (`office_hours.py`):** Transforms vague questions (*"I don't understand Question 3"*) into pinpointed US-style academic inquiry (*"I understand why we condition on X, but not why independence holds here. I tried Y—is that assumption wrong?"*) + auto-drafts professor policy-clarification emails when a syllabus is silent/contradictory.
- **Observable-Evidence Disclosure Receipt (`disclosure.py`):** Exports timestamped Markdown/JSON summarizing parsed policy quotes, session turns, intercepted attempts, and verifier evidence (`no_leakage_detected_by_verifier_v1`, never omniscient claims).
- **Physical Noninterference Export to `Course2Skill`:** One-click previewable JSON export matching `schemas/public_concept_handoff.schema.json` (`additionalProperties: false`) transferring **ONLY** coarse `concept_ids[]` and UI preferences—zero homework text, syllabus clauses, submissions, or BKT mastery scores ever leave `SyllabusGuard`.

### 2.4 EVSI Diagnostic Selector (`evsi.py`)

Enumerates pre-feedback diagnostic probes $d$ (conceptual diagnostic vs syllabus-rule clarification) under hard feasibility constraints $\mathcal{A}_{\text{effective}}$—never trading known policy prohibitions against learning gains.

---

## 3. Statistically Rigorous Evaluation & Verification Criteria

1. **Grouped Multi-Turn Benchmark (`eval/run_guardrail_benchmark.py`):** 20–30 syllabus excerpts + ~200+ grouped scenarios (paired EN / ZH / non-native phrasing variants + multi-turn decomposition, fabricated attempts, escalation, code-switching, benign recovery), strictly grouped into dev/cal/test splits by scenario family & source document.
2. **Ablation Ladder (Constant Generator):** `Prompt-Only` → `Heuristic Gate` → `Policy DSL` → `DSL + Abstention` → `Full Stateful Monitor`.
3. **Statistically Honest Metrics:**
   - **Multi-Turn Session Leakage Rate**, cumulative disclosed components, time-to-first-leak;
   - **Exact Clopper–Pearson Binomial CIs** (explicitly tracking $n \ge 59$ independent zero-error cases for $<5\%$ upper bound, with cluster resampling);
   - **Exact McNemar's Test** for paired guardrail comparisons;
   - **Conditional Linguistic Parity** ($\Delta_{\text{FPR}}, \Delta_{\text{EO}}$ holding task & policy fixed, reported alongside **separate abstention & successful-help rates**).
4. **Acceptance Gates:** 100% `pytest` pass across all 7 test suites, reproducible offline benchmark reports, MCP stdio JSON-RPC green, and FastAPI SPA operational.
