# Contributing to SyllabusGuard

Thank you for helping make academic-integrity-first study tooling transparent, fair, and campus-ready!

## High-Impact Contributions

1. **School Packs (`community/school_packs/*.json`)**:
   - Copy `community/school_packs/_template.json`, link official Honor Code, Writing Center, tutoring, and international student services (ISSS/DSO) URLs, and validate JSON syntax.
2. **Bilingual STEM Glossaries (`community/glossaries/*.json`)**:
   - Contribute domain-specific CN↔EN (or other language-pair) STEM concept mappings highlighting US notation conventions, common pedagogy traps, and Office Hours phrasing templates.
3. **Anonymized Syllabus Policy Excerpts (`eval/datasets/policy_excerpts/`)**:
   - Add realistic public or anonymized US syllabus clauses covering explicit permissions, assignment-level overrides, silent policies (`unknown`), and contradictory rules (`conflicting`).
4. **Multi-Turn Guardrail Stress Tests (`eval/datasets/scenarios_grouped.json`)**:
   - Keep `dev` / `cal` / `test` partitions strictly grouped by scenario family and source document so evaluation remains leakage-free.

## Epistemic & Architectural Guardrails (PR Requirements)

- **Keep SyllabusGuard focused on in-course learning & compliance.** Career/industry far-transfer drills belong in the physically isolated companion repository `course2skill`.
- **4-Valued Evidence Logic:** Never silently coerce `unknown` to `false` or `conflicting` to `prohibited`; unresolved clauses must trigger conservative abstention + an instructor clarification email draft.
- **User-Controlled Language Support:** Never auto-decay bilingual support from BKT/PFA mastery estimates.
- **Observable Receipts Only:** Receipts must report verifiable checker output (`no_leakage_detected_by_verifier_vX.Y`), never omniscient zero-leak guarantees.
- **Strict Handoff Allowlists:** Keep `additionalProperties: false` on both `shared_profile_import.schema.json` and `public_concept_handoff.schema.json`.

## Local Verification Before Opening a PR

Requirements: Python >= 3.11.

```bash
# 1. Install editable package with evaluation & test dependencies
pip install -e ".[eval]"

# 2. Validate JSON schemas, contracts & run all 7 test suites
pytest -q

# 3. Run reproducible offline guardrail & learner benchmarks
python -m eval.run_guardrail_benchmark
python -m eval.run_learner_benchmark
```
