---
name: i18n-completeness
description: Check that every locale of an app has every translation key before it ships, and fill the gaps with real translations. Finds missing and orphan keys, keys used in code (t('a.b'), useTranslations('ns') + t('k'), i18next t("ns:k"), <Trans i18nKey>, __('k'), gettext _()) that exist in no locale, placeholder mismatches ({count}, {{name}}, %s, %{name}, :name), ICU plural/select without `other`, plural forms a locale needs (ar, ru, pl...), values left in English, empty values and broken HTML tags. Works with next-intl, i18next/react-i18next (flat or nested, one file or one folder per locale), vue-i18n, Rails YAML, Laravel lang files and gettext .po. Use it before a deploy or release, after adding or renaming UI strings, when a build fails on i18n/message validation or "missing message", when someone asks "are all languages complete", to translate new keys into the other locales, or to add an i18n check to CI (GitHub Actions). Not for choosing an i18n library or translating free-standing documents.
---

# i18n completeness

UI strings drift. A developer adds a key to `en.json`, maybe `tr.json`, and the other five
locales never hear of it. Nobody notices until the build's message validation fails on deploy
day, or a user in Warsaw sees `cart.checkout` on a button. The usual fix is worse than the bug:
paste the English text into every locale so the check passes, and the gap becomes invisible.

This skill does two things: a script finds every gap mechanically, and you close each gap with
a real translation that keeps the placeholders, plural forms and markup intact.

The script is `scripts/i18n_check.py` next to this file (Python 3, standard library only).
Below, `<skill-dir>` means the folder that holds this SKILL.md.

## 1. Run the check

```bash
python3 <skill-dir>/scripts/i18n_check.py <project-root>          # human table, exit 1 on failures
python3 <skill-dir>/scripts/i18n_check.py <project-root> --json   # for parsing / CI annotations
```

It finds the message folder itself (`messages/<locale>.json`, `locales/<locale>/<ns>.json`,
`public/locales/...`, `config/locales/*.yml`, `resources/lang/<locale>/*.php`, `*.po`), picks
`en` as the source (override with `--source`), scans the code for translation calls and prints a
per-locale table plus the details. Read the first line: it says which layout and folder it used.
If that is wrong, pass `--dir path/to/messages`; if code lives outside the root, `--code src,app`.

Run it rather than eyeballing JSON files: with 5 locales x 100 keys, reading misses things the
script cannot miss (a key present in 4 of 5 files, `{name}` renamed to `{isim}`, an Arabic plural
without `other`). Quote its findings in your report, then add judgment on top.

## 2. Understand what it reports

| Category | Fails CI by default | What it means |
|---|---|---|
| `missing` | yes | key in source, absent in the locale |
| `used_missing` | yes | code calls the key, the source locale does not have it (so no locale has it) |
| `placeholder` | yes | variable set differs: `{name}` vs `{isim}`, a lost `%s`, `{{count}}` dropped |
| `plural_other` | yes | ICU `plural`/`select` (or an i18next `_one/_other` group) without `other`: crashes or shows raw text for unmatched counts |
| `empty` | yes | value is `""` |
| `html` | yes | tags differ: `<b>`, `<1>`, `<link>` rich-text chunks missing or renamed |
| `stub` | yes | a `TODO(i18n)` marker from `--fix-stub` is still there |
| `untranslated` | `--strict` | value identical to the source; probably copied English |
| `extra` | `--strict` | key only in the locale: renamed or deleted in source |
| `plural_forms` | `--strict` | locale needs more plural categories (ar: zero one two few many other; ru/uk/pl: one few many other) |
| `unused` | no | source key no code references; check before deleting |
| `dynamic` | no | `t(\`plans.${tier}.name\`)`, `t(variable)`: cannot verify statically |
| `length` | no | translation far shorter/longer than the source: truncated or wrong string |

How to read the noisy ones:

- **Dynamic keys are "cannot verify", not "missing".** The script lists the prefix and how many
  source keys sit under it, and keeps those keys out of `unused`. Say so in your report. If the
  set of values is known (a `Tier` union type, an enum), check each concrete key by hand.
- **Identical values are not always mistakes.** Brand and product names, `OK`, `Email`, `API`,
  numbers and URLs are expected to match. The script skips acronyms, numbers, URLs, a short list
  of international words and anything in the project's allowlist file (`.i18n-allowlist` or
  `i18n-allowlist.txt` in the root: one value per line, or `key:<glob>` such as `key:brand.*`). A
  sentence identical to English is a real gap. When you decide a value legitimately stays the
  same, add it to the allowlist instead of ignoring the warning every week.
- **i18next plural suffixes** (`items_one`, `items_few`, `items_many`) are grouped. A Polish
  `items_few` is not an orphan key, and Japanese without `items_one` is not missing.
- **Unused keys** are information. Keys may be read by another app, a CMS, or built at runtime.
  Do not delete them unless asked.

## 3. Report

When asked to check (not fix), report per category with locale, key and the concrete detail
(the source text, the wrong placeholder, the file:line for code references). Separate what
fails the build from warnings and from things the script cannot verify. Keep "no problem here"
items out of the problem list: a brand name on the allowlist or a dynamic key with matching
source keys is not a finding.

## 4. Fill the gaps

Fix in this order, re-running the script after each round:

1. **Keys used in code but missing in the source.** Read the component to learn what the string
   is (button label, heading, badge, error) and write the source text first. Then add it to every
   locale: it is missing everywhere. If you cannot tell what the string should say, ask.
2. **Missing keys.** Translate from the source value *and* its context: open the file:line that
   uses it, look at sibling keys in the same namespace for tone and terminology. A key named
   `cta` on a hero section is a short imperative button label, not a sentence.
3. **Placeholders and plurals.** The variable names are code, not text: `{name}` stays `{name}`
   in every language even if the word means nothing there; only the text around it changes.
   Keep `#`, `{{count}}`, `%s`, `%{name}`, `:name` and tags exactly. Every plural and select
   needs `other`. Give each locale the plural categories its language uses; see
   `references/plural-rules.md` (Arabic has six, Russian/Polish/Ukrainian four, Japanese/Chinese
   one). Word order may move a placeholder; that is fine.
4. **Untranslated values.** Translate them, or allowlist them if they really stay the same.

Rules that keep the fixes honest:

- **Never close a gap by copying the source text.** English in `de.json` passes the missing-key
  check and fails the user. The script reports it as `untranslated`; a gap "fixed" this way is
  not fixed. If you cannot produce a translation for a locale (a language you would get wrong,
  legal text that needs a reviewer), leave the key missing or run `--fix-stub` (writes
  `TODO(i18n) <source>` markers that keep failing CI) and list those keys for a human.
- Keep the file's structure: nested stays nested, key order follows the source, same
  indentation, UTF-8 without `\u` escapes, trailing newline.
- Match register per locale: if `de.json` says "du", do not add a "Sie" string; Turkish UI
  usually uses the polite imperative (-in/-ın), Japanese UI usually です/ます form.
- RTL (ar, he, fa, ur): translate the text only. Do not insert direction marks or reverse
  punctuation by hand; layout direction belongs to `dir="rtl"` on the page. Keep placeholders
  and tags as they are; the browser orders them.
- Numbers, dates, currencies: never format them inside the message (`"$29"`, `"12/31"`). Pass
  the raw value and format with `Intl.NumberFormat` / `Intl.DateTimeFormat` (next-intl
  `useFormatter`, ICU `{price, number, ::currency/EUR}`, i18next `{{value, number}}`), so each
  locale gets its own separators, order and currency position.
- SEO strings (`metadata.title`, `description`, `og:*`) are per locale too: translate them,
  keep titles under about 60 characters and descriptions under about 155, keep the brand name.
- Finally, run the script again and show the final RESULT line. Run with `--strict` before you
  call the work done so leftover English and missing plural forms show up.

`references/filling-gaps.md` has worked examples (ICU plural in Arabic and Polish, i18next
suffix plurals, rich-text tags, a placeholder renamed by a translator).

## 5. Add it to CI

CI machines do not have this skill installed, so the script goes into the repo:

1. Copy `<skill-dir>/scripts/i18n_check.py` to the project (e.g. `scripts/i18n_check.py`). It is
   standard-library Python, so the job needs no `pip install`.
2. Copy `<skill-dir>/assets/i18n-check.yml` to `.github/workflows/i18n-check.yml`, or add its
   step to the existing workflow. Adjust `--dir`/`--code` if auto-detection needs help. The job
   runs on pull requests and pushes to main, and fails when the script exits 1.
3. Run the exact command from the workflow locally. If the repo already has gaps, the new job
   will fail on its first run; say so and list the gaps, rather than weakening the check
   (`--fail-on` with fewer categories) without the user's agreement.
4. Optional: `--strict` in CI also fails on copied English; `--json` lets a later step post
   annotations. Tell the user a failing job only blocks merges once it is a required status
   check in the branch protection rules.

Exit codes: 0 no failing issues, 1 failing issues, 2 no locale files found or bad arguments.

## Limits

The code scan is regex-based. It understands the common call shapes listed above; custom
wrappers (`const tr = myT`) are not followed, so add them by renaming or pass `--no-code` and
check usage another way. A bare `t('k')` in a file with no namespace declaration (t passed in as
a prop) is reported as dynamic when some namespace has `k`, and as missing when none does. Keys resolved through a variable, and Rails lazy lookups
(`t('.title')`), are reported as dynamic rather than guessed. Plural requirements use a CLDR table for integer counts; decimal-only categories are
left out.
