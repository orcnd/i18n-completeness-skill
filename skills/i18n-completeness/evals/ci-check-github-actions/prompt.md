---
tags: [i18n-completeness]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

add a CI check to our github actions so a PR fails when a locale is missing keys or has broken placeholders (messages/*.json, en is the source, next-intl). also last month a component used a key that didn't exist in any locale and nobody noticed until prod, so catch that too. the check has to run on the CI runner, not just on my laptop.

Input files: messages/, src/, .github/workflows/ci.yml, package.json
