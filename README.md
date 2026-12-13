# i18n-completeness

![demo](docs/demo.gif)

A Claude Code skill that checks every locale of an app against the source locale and against the
keys the code actually uses, then has Claude fill the gaps with real translations. It came from a
weekly routine: new UI strings had to exist in seven locales, a deploy failed on "i18n message
validation FAILED", and 73 keys turned out to exist only in English and Turkish. The bundled script
(Python 3, standard library only) finds such gaps before the deploy does. The skill tells Claude how
to close them without breaking placeholders or plural rules, and never by pasting English into the
other locales.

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

## Usage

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

Example output on the first test fixture:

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

## How it works

1. The script finds the message files: one file per locale (`messages/en.json`,
   `config/locales/de.yml`), one folder per locale (`public/locales/en/common.json`,
   `resources/lang/tr/auth.php`) or gettext catalogs (`locale/tr/LC_MESSAGES/*.po`, with an
   optional `.pot` as the source). Nested and flat JSON both work.
2. It compares each locale with the source: missing and extra keys, empty values, placeholder sets
   (ICU `{count}`, i18next `{{name}}`, printf `%s` and `%(name)s`, Ruby `%{name}`, Laravel `:name`),
   ICU `plural`/`select` without `other`, plural categories per language (CLDR: Arabic needs six,
   Polish and Russian four), HTML and rich-text tags, values identical to the source, and length
   ratios. i18next plural suffixes (`_one`, `_few`, `_many`) are grouped, so a Polish `_few` is not
   reported as an orphan.
3. It scans the code for `t('a.b')`, `useTranslations('ns')` / `getTranslations` + `t('k')`,
   `useTranslation('ns')`, `t('ns:k')`, `<Trans i18nKey>`, `$t`, `__()`, `trans()`, `I18n.t` and
   gettext calls, and reports keys the source locale lacks. Template-string and variable keys are
   listed as "cannot verify" with the matching prefix, never as missing.
4. Values that stay the same on purpose (brand names) go in `.i18n-allowlist`.
5. `SKILL.md` covers the rest: fill keys used in code first, translate from context, keep
   placeholders and tags, give each language its plural forms, leave RTL direction to the layout,
   format numbers and dates with `Intl`, translate SEO titles, and never copy the source text to
   make the check pass. `assets/i18n-check.yml` is a GitHub Actions workflow that runs the script.

Exit codes: 0 no failing issues, 1 failing issues, 2 no locale files found.

## Tests

Three eval cases in `skills/i18n-completeness/evals/`, run with Claude Sonnet (`claude -p --model sonnet`)
and graded by Sonnet.

| Case | What it checks | With skill | Without skill |
|---|---|---|---|
| nextintl-gaps-before-deploy | Find 9 seeded gaps in 5 next-intl locales (en, tr, de, ar, ja), then fix them with real translations | 4/4 | 2/4 |
| i18next-namespaces-no-false-alarms | Audit i18next namespaces: report the 2 real gaps, no false alarms for a brand name, Polish plural forms or a template-string key | 4/4 | 4/4 |
| ci-check-github-actions | Add a GitHub Actions job that fails on missing keys, broken placeholders and keys used in code but defined nowhere | 4/4 | 4/4 |

One iteration: 100% with the skill, 83% without. Without the skill, Sonnet read the Arabic plural
wrong (it reported a wrong `other` form where the branch was missing) and listed that invented
problem; with the skill it quoted the script and found all nine. In the other two cases plain
Sonnet also did well; there the skill made the runs shorter and the CI check dependency-free. One
baseline run lost its grading to a usage limit and was graded again afterwards; see `results/notes.md`.

Re-run them with `claude plugin eval skills/i18n-completeness`. Unit tests for the script:
`python3 -m unittest discover -s tests`.

## Credits

Plural categories follow the Unicode CLDR plural rules. No third-party code is included.

## Limitations

- The code scan uses regular expressions. Custom wrappers around `t` are not followed, and keys
  built at runtime can only be reported as "cannot verify".
- Identical-to-source detection cannot tell a cognate ("Status" in German) from a forgotten
  string; it is a warning, and the allowlist handles the deliberate cases.
- `--fix-stub` writes JSON only. YAML, PHP and `.po` files are checked but not edited.
- The minimal YAML reader handles nested mappings, quoted strings and block scalars; install
  PyYAML for anchors and other advanced YAML.
- Plural checks cover integer counts; decimal-only categories are not required.

## License

MIT
