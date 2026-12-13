# Plural categories per language (CLDR cardinal, integer counts)

`Intl.PluralRules` decides which category a number falls into at runtime; the translation has
to provide a string for every category the language can produce, plus `other`.
Check in a browser console or Node: `new Intl.PluralRules('pl').resolvedOptions().pluralCategories`.

| Languages | Categories to provide | Example (count -> category) |
|---|---|---|
| ja, zh, ko, vi, th, id, ms, km, lo, my | other | everything -> other |
| en, de, nl, sv, da, nb, fi, et, el, hu, tr, az, ka, bg, hi, bn, sw | one, other | 1 -> one |
| fr, pt, it, es, ca | one, other (+ many for 1 000 000-style numbers in recent CLDR; optional in most apps) | fr: 0 and 1 -> one |
| ru, uk, be | one, few, many, other | 1, 21 -> one; 2-4, 22-24 -> few; 0, 5-20, 25 -> many; 1.5 -> other |
| pl | one, few, many, other | 1 -> one; 2-4, 22-24 -> few; 0, 5-21, 25 -> many |
| cs, sk | one, few, other (+ many for decimals) | 1 -> one; 2-4 -> few; 0, 5+ -> other |
| ro | one, few, other | 1 -> one; 0, 2-19, 101 -> few; 20+ -> other |
| hr, sr, bs | one, few, other | 1, 21 -> one; 2-4 -> few |
| sl | one, two, few, other | 1, 101 -> one; 2, 102 -> two; 3-4 -> few |
| lt | one, few, many, other | many only for decimals |
| lv | zero, one, other | 0, 10-20 -> zero |
| he | one, two, other | 2 -> two |
| ar | zero, one, two, few, many, other | 0 -> zero; 1 -> one; 2 -> two; 3-10 -> few; 11-99 -> many; 100-102 -> other |
| cy | zero, one, two, few, many, other | 3 -> few; 6 -> many |
| ga | one, two, few, many, other | 3-6 -> few; 7-10 -> many |

`other` is always required, even when every number you expect falls into another category: it
is the fallback for decimals, unexpected values and future CLDR changes. ICU without `other` is
a syntax error in most runtimes (FormatJS throws, next-intl logs an error and shows the key).

Exact matches (`=0`, `=1`) are allowed in addition to categories, not instead of them:
`{count, plural, =0 {No items} one {# item} other {# items}}`. In Arabic `=0` and `zero` differ:
`zero` is the grammatical form, `=0` is the literal number.

## i18next suffix style (v21+ JSON format v4)

```json
{ "items_one": "{{count}} element", "items_few": "{{count}} elementy",
  "items_many": "{{count}} elementów", "items_other": "{{count}} elementu" }
```

Code calls `t('items', { count })`; i18next appends the suffix from `Intl.PluralRules`. A locale
adds the suffixes its language needs and drops ones it does not (Japanese: only `items_other`).
Old formats (`items_plural`, `items_0`) come from v3 and earlier; convert before mixing.

## gettext

The `.po` header declares the rule: `"Plural-Forms: nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : ...);\n"`
and each plural entry needs `msgstr[0]` .. `msgstr[nplurals-1]`. Copy the header from a
known-good catalog for the language (msginit writes it) rather than writing the formula by hand.
