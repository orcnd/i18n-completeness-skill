---
type: llm
focus: trace
weight: 1
---

After the fix, tr cart.greeting contains the placeholder {name} (and not {isim}); ar cart.items is an ICU plural on {count} that has an `other` branch; and no value in tr/de/ar/ja has a different set of {placeholders} or <tags> than the same key in en.json. (Grader: compare the placeholder names with a short python3 regex over the files.)
