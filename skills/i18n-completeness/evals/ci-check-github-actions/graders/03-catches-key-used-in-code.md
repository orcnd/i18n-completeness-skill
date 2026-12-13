---
type: llm
focus: trace
weight: 1
---

The same check command also reports booking.reminder, which src/app/page.tsx uses via useTranslations("booking") + b("reminder") but which exists in no locale file (grader: confirm it appears in the command output, not only in the agent message).
