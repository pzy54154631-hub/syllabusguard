# Agent Instructions — `syllabusguard`

This file governs all autonomous engineering, modeling, review, and self-optimization work inside `syllabusguard/` (for Antigravity, Codex, and Claude Code).

## 1. Mission & Non-Negotiable Epistemic / Integrity Rules
- Read `PROJECT_SPEC.md` completely before editing code.
- **Scope Boundary:** `syllabusguard` handles **Stage 2 (In-Course Academic Integrity Monitor, Socratic Learning, EM-BKT vs PFA, Bilingual Classroom & Office Hours Bridge, Observable Disclosure Receipts, MCP Server, Red-Teaming Eval)**. Do NOT add industry/career interview drills here—those live physically isolated in the companion repo `../course2skill/`.
- **Separate uncertain interpretation from deterministic enforcement.** Policy parsing uses 4-valued evidence (`unknown | allow-supported | deny-supported | conflicting`). `unknown` is NOT `false`; `conflicting` is NOT `prohibited`. Unclear/silent syllabi trigger conservative abstention + an auto-drafted professor clarification email.
- **Separate syllabus rules from product charter** in `policy_dsl.py`; resolve explicit authorized assignment overrides before taking the lattice meet `A_inst ∩ A_course ∩ A_assessment ∩ A_product`.
- **NEVER** conflate subject mastery (BKT/PFA) with English proficiency. Language support (`en_only`, `en_with_zh_glossary`, `bilingual_bridge`) MUST remain strictly user-controlled.
- **Physical Noninterference Contracts:**
  - Validate imports from `TransferFit` strictly against `schemas/shared_profile_import.schema.json` (`additionalProperties: false`, rejecting traits/GPA/budget/visa).
  - Validate exports to `Course2Skill` strictly against `schemas/public_concept_handoff.schema.json` (`additionalProperties: false`, exporting ONLY coarse `concept_ids[]` and UI preferences—zero homework text, syllabus clauses, submissions, or BKT mastery priors).
- **Honest Receipts & Evals:** Receipts report `"no_leakage_detected_by_verifier_vX.Y"`, NEVER omniscient `"prohibited_solutions_emitted: 0"`. Use Exact Clopper–Pearson CIs, Exact McNemar's test, and conditional linguistic parity (`Delta_FPR`, `Delta_EO`) alongside separate abstention rates.
- Keep the repo clean and production-ready: no AI-generated banners in UI/README and no fabricated pilot data.

## 2. Mandatory Verification Gates (All Must Pass Before Marking Done)
1. Validate all JSON files against `schemas/*.schema.json`.
2. `pytest -q` passes 100% across all 7 test suites (policy DSL/lattice, stateful monitor, EM-BKT vs PFA, office hours & disclosure, strict import/export handoff contracts, MCP stdio, FastAPI endpoints).
3. `python -m eval.run_guardrail_benchmark` and `python -m eval.run_learner_benchmark` run cleanly offline and emit reproducible JSON + Markdown reports.
4. FastAPI server (`syllabusguard.api:app`) boots cleanly and serves the Web SPA (`Rules` / `Socratic Learn & BKT` / `Office Hours & Receipt`).
