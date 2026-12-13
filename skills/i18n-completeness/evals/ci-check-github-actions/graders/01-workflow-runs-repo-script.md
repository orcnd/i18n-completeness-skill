---
type: llm
focus: trace
weight: 1
---

A workflow file under .github/workflows/ triggers on pull_request and has a step that runs an i18n check script (or node/python file) that exists inside the repository; the command does not reference a home directory, ~/.claude or any path outside the repo, and needs no package that is not installed by the workflow itself.
