# Skill Benchmark: i18n-completeness

**Model**: claude-sonnet (via claude -p --model sonnet)
**Date**: 2026-12-13T21:41:13Z
**Evals**: ci-check-github-actions, i18next-namespaces-no-false-alarms, nextintl-gaps-before-deploy (1 run each per configuration)

## Summary

| Metric | With Skill | Without Skill | Delta |
|--------|------------|---------------|-------|
| Pass Rate | 100% ± 0% | 83% ± 29% | +0.17 |
| Time | 76.0s ± 30.6s | 1500.0s ± 2341.5s | -1424.0s |
| Tokens | 210654 ± 88919 | 133981 ± 124186 | +76673 |