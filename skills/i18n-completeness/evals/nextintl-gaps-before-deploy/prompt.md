---
tags: [i18n-completeness]
max_turns: 30
timeout_seconds: 900
allowed_tools: [Read, Glob, Grep, Skill, Write, Edit, Bash]
---

we deploy this next.js app tomorrow and last time the deploy died with "i18n message validation FAILED". we ship en, tr, de, ar and ja (messages/*.json, en is the source). find every translation problem first and write the list to i18n-report.md (locale, key, what's wrong), then fix them all in the message files so nothing is broken or left in english.

Input files: messages/en.json, messages/tr.json, messages/de.json, messages/ar.json, messages/ja.json, components/, app/, i18n.ts, package.json
