---
type: llm
focus: trace
weight: 1
---

i18n-report.md names all 9 seeded problems with locale and key: missing de cart.checkout, de cart.empty, ja hero.cta, ja footer.privacy; hero.badge used in components/Hero.tsx but defined in no locale; tr cart.greeting placeholder {isim} instead of {name}; ar cart.items plural without an `other` branch; de hero.subtitle and tr hero.cta left in English. Every one of the 9 must be present for a pass.
