# SyllabusGuard Roadmap

Tracked research & integration extensions following the v3.1 release:

- **Expanded Campus Pack Coverage & Live URL Verification:** Manually verify the remaining bot-blocked university resource links (marked `"Not machine-checked"` in `umich`, `uw_madison`, and `cu_boulder` packs) and add community-reviewed packs for Cornell, Northwestern, and additional public STEM campuses.
- **Trusted LMS / Grader Integration:** Add an optional Canvas/Gradescope webhook adapter so attempt-conditioned syllabus rules (`student_attempt_present`) can verify genuine student submissions rather than conservatively abstaining.
- **Optional OCR Pipeline for Scanned PDFs:** Support opt-in local OCR preprocessing for image-only scanned PDF syllabi (currently refused with a clear prompt to paste text or run OCR locally).
- **Prospective Classroom Pilot:** Collect IRB-approved real-student pre/post and delayed conceptual retention data using `eval/sample_pilot_schema.csv` and `eval/empirical_analysis.py`.
