# Filling gaps: worked examples

## Placeholder renamed by a translator

```json
en: "greeting": "Welcome back, {name}!"
tr: "greeting": "Tekrar hoş geldin, {isim}!"     <- wrong: code passes {name}
tr: "greeting": "Tekrar hoş geldin, {name}!"     <- right
```

The variable name is part of the code contract. Only the words around it are translated.

## ICU plural in Arabic

```json
en: "items": "{count, plural, one {# item} other {# items}}"
ar: "items": "{count, plural, zero {لا توجد عناصر} one {عنصر واحد} two {عنصران} few {# عناصر} many {# عنصرًا} other {# عنصر}}"
```

Arabic needs six branches. `one` and `two` usually spell the number out (no `#`), which is fine:
`#` is optional per branch. Missing `other` is an error in every language.

## ICU plural in Polish and Russian

```json
pl: "{count, plural, one {# plik} few {# pliki} many {# plików} other {# pliku}}"
ru: "{count, plural, one {# файл} few {# файла} many {# файлов} other {# файла}}"
```

## Rich-text tags

```json
en: "remove": "Remove <b>{product}</b> from your cart?"
de: "remove": "<b>{product}</b> aus dem Warenkorb entfernen?"
ja: "remove": "<b>{product}</b>をカートから削除しますか？"
```

Tags may move with word order; their names and count stay. i18next `<Trans>` uses numbered tags
(`<1>...</1>`) that map to child indexes: keep the numbers.

## A key used in code that no locale has

```tsx
const t = useTranslations('hero');
{/* small pill above the headline announcing the new feature */}
<span className="badge">{t('badge')}</span>
```

Write the source string from the context (a badge: one or two words, "New"), then add the key to
every locale in the same position as in the source file:

```
en "New"   tr "Yeni"   de "Neu"   ar "جديد"   ja "新機能"
```

## Values that should stay identical

Brand and product names (`Acme Cloud`), plan names used as proper nouns, code samples, units.
Add them to `.i18n-allowlist` so the check stops flagging them:

```
# same in every locale on purpose
Acme Cloud
key:legal.companyName
```

## When you cannot translate well

Legal text, marketing slogans in a language you would get wrong, or a locale the team reviews:
run `i18n_check.py --fix-stub`. It writes `"TODO(i18n) <source text>"` into the missing keys of
JSON files; the check keeps failing on `stub` until someone translates them. List those keys in
your reply. This is honest; copying the English is not.
