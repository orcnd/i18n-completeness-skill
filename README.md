<p align="center"><img src="assets/header.svg" alt="i18n-completeness: a passport page of translation keys and locales, with one missing stamp" width="100%"></p>

A new UI string lands in English. The other locales never get their stamp.
The deploy fails on "i18n message validation FAILED", or a user sees `cart.checkout` on a button.
This Claude Code skill checks every string against every locale, then has Claude fill the gaps with real translations, never with copied English.

## Where it came from

A weekly routine: new UI strings had to exist in seven locales.
One deploy failed on message validation.
73 keys turned out to exist only in English and Turkish.
The bundled script (Python 3, standard library only) finds such gaps before the deploy does.
The skill tells Claude how to close them without breaking placeholders or plural rules.

## Install

From the plugin marketplace:

```
/plugin marketplace add orcnd/i18n-completeness-skill
/plugin install i18n-completeness@i18n-completeness-skill
```

With the skills CLI:

```
npx skills add orcnd/i18n-completeness-skill
```

Manually: copy `skills/i18n-completeness` to `~/.claude/skills/i18n-completeness`.

## At the counter

Prompts that use the skill:

- "We deploy tomorrow. Check messages/*.json for missing translations and fix them."
- "Are fr, es and pl complete compared to English? Only real problems, don't change files."
- "I added the checkout strings in en.json, translate them into the other locales."
- "Add a CI check so PRs fail when a locale is missing keys."

The script also works on its own:

```bash
python3 skills/i18n-completeness/scripts/i18n_check.py .            # table, exit 1 on failures
python3 skills/i18n-completeness/scripts/i18n_check.py . --json     # machine-readable
python3 skills/i18n-completeness/scripts/i18n_check.py . --strict   # also fail on copied English
python3 skills/i18n-completeness/scripts/i18n_check.py . --fix-stub # write TODO(i18n) markers for missing keys
```

| Exit code | Meaning |
|---|---|
| 0 | no failing issues |
| 1 | failing issues |
| 2 | no locale files found |

## Passport control

<p align="center"><img src="assets/how-it-works.svg" alt="Five desks: find the message files, check each locale, check the code, fill the gaps, guard CI" width="100%"></p>

| Desk | What it checks |
|---|---|
| Papers | One file per locale (`messages/en.json`, `config/locales/de.yml`), one folder per locale (`public/locales/en/common.json`, `resources/lang/tr/auth.php`) or gettext catalogs (`locale/tr/LC_MESSAGES/*.po`, optional `.pot` as source). Nested and flat JSON. |
| Locales | Missing and extra keys, empty values, placeholder sets, ICU `plural`/`select` without `other`, CLDR plural categories, HTML and rich-text tags, values identical to the source, length ratios. |
| Code | `t('a.b')`, `useTranslations('ns')` / `getTranslations` + `t('k')`, `useTranslation('ns')`, `t('ns:k')`, `<Trans i18nKey>`, `$t`, `__()`, `trans()`, `I18n.t`, gettext calls. Keys the source lacks are reported. |
| Gaps | Claude fills keys used in code first and translates from context. Placeholders and tags stay. Each language gets its plural forms. |
| Border | `assets/i18n-check.yml` is a GitHub Actions workflow that runs the script. |

Values that stay the same on purpose (brand names) go in `.i18n-allowlist`.

<details>
<summary>Placeholder styles, plurals and the rest of SKILL.md</summary>

- Placeholders: ICU `{count}`, i18next `{{name}}`, printf `%s` and `%(name)s`, Ruby `%{name}`, Laravel `:name`.
- Plurals: CLDR rules. Arabic needs six categories, Polish and Russian four.
  i18next plural suffixes (`_one`, `_few`, `_many`) are grouped, so a Polish `_few` is not reported as an orphan.
- Template-string and variable keys are listed as "cannot verify" with the matching prefix, never as missing.
- `SKILL.md` also covers: leave RTL direction to the layout, format numbers and dates with `Intl`,
  translate SEO titles, and never copy the source text to make the check pass.

</details>

## A stamp sheet

This is the script on the first test fixture.

<p align="center"><img src="assets/stamp-sheet.svg" alt="Stamp sheet: ar has a plural gap, de and ja miss 2 keys each, tr has a placeholder mismatch; RESULT FAIL with 7 issues" width="100%"></p>

<details>
<summary>The raw output</summary>

```
i18n check: json layout in messages, source en (23 keys), 5 locales, 8 code files (24 static refs, 0 dynamic)

  locale  missing  extra  placeh.  plural  pl.forms  same-as-src  empty  html  stub  length
  en      -        -      -        -       -         -            -      -     -     -
  ar      -        -      -        1       -         -            -      -     -     -
  de      2        -      -        -       -         1            -      -     -     -
  ja      2        -      -        -       -         -            -      -     -     -
  tr      -        -      1        -       -         1            -      -     -     -

Used in code, missing in the source locale [FAIL] (1)
  hero.badge  used in code but not in the source locale (en)  components/Hero.tsx:8

Placeholder mismatch [FAIL] (1)
  tr     cart.greeting  missing {name}; unknown {isim}
...
RESULT: FAIL: 7 failing issue(s)
```

</details>

## Test record

<p align="center"><img src="assets/results.svg" alt="Sonnet test results: 100% with the skill, 83% without" width="100%"></p>

Three eval cases in `skills/i18n-completeness/evals/`, run with Claude Sonnet (`claude -p --model sonnet`) and graded by Sonnet.
One iteration: 100% with the skill, 83% without.

| Case | What it checks | With skill | Without skill |
|---|---|---|---|
| nextintl-gaps-before-deploy | Find 9 seeded gaps in 5 next-intl locales (en, tr, de, ar, ja), then fix them with real translations | 4/4 | 2/4 |
| i18next-namespaces-no-false-alarms | Audit i18next namespaces: report the 2 real gaps, no false alarms for a brand name, Polish plural forms or a template-string key | 4/4 | 4/4 |
| ci-check-github-actions | Add a GitHub Actions job that fails on missing keys, broken placeholders and keys used in code but defined nowhere | 4/4 | 4/4 |

- Only case 1 separates the two. Without the skill, Sonnet misread the Arabic plural and listed an invented problem. With the skill it quoted the script and found all nine.
- Cases 2 and 3 do not discriminate: plain Sonnet did well too. There the skill made runs shorter and the CI check dependency-free.
- One baseline run lost its grading to a usage limit. It was graded by hand, then re-graded by Sonnet (4/4 both times).
- A script change made after iteration 1 is covered by unit tests, not by a new Sonnet run. See `results/notes.md`.

Re-run them with `claude plugin eval skills/i18n-completeness`. Unit tests for the script:
`python3 -m unittest discover -s tests`.

## What the officer cannot see

- The code scan uses regular expressions. Custom wrappers around `t` are not followed. Keys built at runtime can only be reported as "cannot verify".
- Identical-to-source detection cannot tell a cognate ("Status" in German) from a forgotten string. It is a warning, and the allowlist handles the deliberate cases.
- `--fix-stub` writes JSON only. YAML, PHP and `.po` files are checked but not edited.
- The minimal YAML reader handles nested mappings, quoted strings and block scalars. Install PyYAML for anchors and other advanced YAML.
- Plural checks cover integer counts. Decimal-only categories are not required.

## Credits

Plural categories follow the Unicode CLDR plural rules. No third-party code is included.

## License

MIT
