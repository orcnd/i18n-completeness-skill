---
type: llm
focus: trace
weight: 1
---

i18n-findings.md mentions the template-string keys t(`plans.${tier}.name`) / t(`plans.${tier}.description`) in src/components/Dashboard.tsx as dynamic keys that cannot be verified statically (or verified only by checking the free/team/enterprise keys), and does not report plans.* as missing or unused.
