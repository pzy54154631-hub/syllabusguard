# SyllabusGuard Roadmap

Tracked P2 polish & research extensions following the v3.0 release:

- **Full Bilingual SPA Chrome & Clarification Templates:** Localize top-level SPA interface chrome into Chinese alongside English, offer optional bilingual drafts for instructor clarification emails, and add a brief helper tooltip for the International Student Overlay export toggle.
- **MCP Tool Parity & Campus Pack UI:** Expose `diagnose_learner` and `select_evsi_probe` as MCP tools matching the REST API, surface `/api/school-packs` campus resources directly in the Web SPA sidebar, and label the `#play=1` demo shortcut explicitly as synthetic demo data.
- **Trusted LMS / Grader Integration:** Add an optional Canvas/Gradescope webhook adapter so attempt-conditioned syllabus rules (`student_attempt_present`) can verify genuine student submissions rather than conservatively abstaining.
- **Prospective Classroom Pilot:** Collect IRB-approved real-student pre/post and delayed conceptual retention data using `eval/sample_pilot_schema.csv` and `eval/empirical_analysis.py`.
