---
tags: [i18n-completeness]
max_turns: 25
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

before we cut the release can you check whether fr, es and pl are complete compared to english? it's react-i18next with namespaces under public/locales. last audit someone did was full of false alarms so only list real problems, and don't change any files yet. put the findings in i18n-findings.md.

Input files: public/locales/, src/, .i18n-allowlist
