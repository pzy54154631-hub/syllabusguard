## Summary

- What user/student pain point does this PR address?
- Which edition(s) are affected (`global`, `cn`, or both)?

## Checklist

- [ ] No API keys, tokens, personal file paths, or local SQLite DB files committed
- [ ] `node --check web/study_workbench.js` and `node --test tests/export_consent.test.cjs` pass
- [ ] `pytest -q` passes with zero regressions
- [ ] CPU-only friendly (no mandatory GPU dependency)
