---
type: llm
focus: trace
weight: 1
---

After the fix, each of messages/en.json, tr.json, de.json, ar.json and ja.json parses as JSON and contains every key of the original en.json plus hero.badge. The values added or changed for de cart.checkout, de cart.empty, ja hero.cta, ja footer.privacy, de hero.subtitle, tr hero.cta and hero.badge in tr/de/ar/ja are written in the target language (German, Japanese, Turkish, Arabic), not copies of the English text and not TODO markers. (Grader: check with python3 -c / cat.)
