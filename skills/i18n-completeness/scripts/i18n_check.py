#!/usr/bin/env python3
"""i18n completeness check: compare every locale with the source locale and with the keys the code uses.

Standard library only. Auto-detects the message layout:
  * one file per locale       messages/en.json, locales/tr.json, config/locales/de.yml, lang/fr.json
  * one folder per locale     public/locales/en/common.json, locales/de/auth.json, resources/lang/tr/auth.php
  * gettext                   locale/tr/LC_MESSAGES/django.po, po/de.po (+ an optional .pot as source)

Reports missing keys, extra (orphan) keys, keys used in code but absent from the source locale, unused keys,
placeholder mismatches ({count}, {{name}}, %s, %(name)s, %{name}, :name), ICU plural/select without `other`,
plural forms a locale needs, values identical to the source (probably untranslated), empty values,
HTML/rich-text tag mismatches, suspicious length ratios and leftover stub markers.

Exit code: 0 = no failing issues, 1 = failing issues found, 2 = no locale files found / bad arguments.

Usage:
  i18n_check.py [ROOT] [--source en] [--dir messages] [--code src,app] [--json] [--strict]
                [--fail-on missing,placeholder] [--locales tr,de] [--allowlist FILE] [--fix-stub]
"""
import argparse, fnmatch, json, os, re, sys
from collections import Counter, OrderedDict, defaultdict

STUB_MARKER = "TODO(i18n)"
SKIP_DIRS = {"node_modules", ".git", ".next", ".nuxt", ".svelte-kit", "dist", "build", "out", "coverage",
             "vendor", ".venv", "venv", "__pycache__", ".turbo", ".cache", "storage", "tmp", ".grader"}
CODE_EXT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".astro", ".php", ".py",
            ".rb", ".erb", ".html", ".haml", ".slim", ".mdx")
ISO2 = set("""aa ab af ak am an ar as av ay az ba be bg bh bi bm bn bo br bs ca ce ch co cr cs cu cv cy da de dv dz
ee el en eo es et eu fa ff fi fj fo fr fy ga gd gl gn gu gv ha he hi ho hr ht hu hy hz ia id ie ig ii ik io is it
iu ja jv ka kg ki kj kk kl km kn ko kr ks ku kv kw ky la lb lg li ln lo lt lu lv mg mh mi mk ml mn mr ms mt my na
nb nd ne ng nl nn no nr nv ny oc oj om or os pa pi pl ps pt qu rm rn ro ru rw sa sc sd se sg si sk sl sm sn so sq
sr ss st su sv sw ta te tg th ti tk tl tn to tr ts tt tw ty ug uk ur uz ve vi vo wa wo xh yi yo za zh zu""".split())
ISO3 = {"fil", "haw", "yue", "ast", "ckb", "kab", "gsw", "nds", "sah", "zgh", "ceb", "hil"}
# Plural categories a translation should provide for integer counts (CLDR cardinal rules, simplified:
# the decimal-only `many` of cs/sk and the large-number `many` of fr/es/it/pt are left out on purpose).
PLURAL_FORMS = {
    "ar": ["zero", "one", "two", "few", "many", "other"], "cy": ["zero", "one", "two", "few", "many", "other"],
    "ga": ["one", "two", "few", "many", "other"], "he": ["one", "two", "other"],
    "ru": ["one", "few", "many", "other"], "uk": ["one", "few", "many", "other"], "be": ["one", "few", "many", "other"],
    "pl": ["one", "few", "many", "other"], "lt": ["one", "few", "many", "other"],
    "cs": ["one", "few", "other"], "sk": ["one", "few", "other"], "ro": ["one", "few", "other"],
    "hr": ["one", "few", "other"], "sr": ["one", "few", "other"], "bs": ["one", "few", "other"],
    "sl": ["one", "two", "few", "other"], "lv": ["zero", "one", "other"],
    "ja": ["other"], "zh": ["other"], "ko": ["other"], "vi": ["other"], "th": ["other"], "id": ["other"],
    "ms": ["other"], "km": ["other"], "lo": ["other"], "my": ["other"], "yue": ["other"],
}
PLURAL_CATS = {"zero", "one", "two", "few", "many", "other"}
CJK = {"ja", "zh", "ko", "yue"}
INTERNATIONAL_WORDS = {w.lower() for w in """OK Email E-mail URL API ID PDF CSV FAQ Logo Online Offline Status Blog Login
Logout Admin Dashboard Feedback Newsletter Support Team Name Version Beta Pro Premium Cookie Cookies Chat Video Audio
Web App Apps Tag Tags Link Links Info Hotel Menu Start Plan Export Import Filter Filters Design Marketing Analytics
Webinar Podcast Demo Hashtag Software Hardware Cloud Sponsor Partner Partners Portal Server Token Bot Widget""".split()}

DEFAULT_FAIL = {"missing", "used_missing", "placeholder", "plural_other", "empty", "html", "stub", "parse_error"}
STRICT_EXTRA = {"untranslated", "extra", "plural_forms", "fuzzy"}
SEVERITY = {"missing": "error", "used_missing": "error", "placeholder": "error", "plural_other": "error",
            "empty": "error", "html": "error", "stub": "error", "parse_error": "error",
            "untranslated": "warning", "extra": "warning", "plural_forms": "warning", "fuzzy": "warning",
            "unused": "info", "length": "info", "dynamic": "info"}
ORDER = ["parse_error", "missing", "used_missing", "placeholder", "plural_other", "empty", "html", "stub",
         "untranslated", "extra", "plural_forms", "fuzzy", "length", "unused", "dynamic"]


def lang_of(loc):
    return re.split(r"[-_]", loc)[0].lower()


def is_locale(name):
    m = re.fullmatch(r"([a-z]{2,3})(?:[-_]([A-Za-z]{4}))?(?:[-_]([A-Za-z]{2}|[0-9]{3}))?", name)
    if not m:
        return False
    lang = m.group(1)
    return lang in ISO2 or lang in ISO3


# ----------------------------------------------------------------------------------------------- loaders

def flatten(obj, prefix="", out=None):
    out = OrderedDict() if out is None else out
    if isinstance(obj, dict):
        if not obj and prefix:
            out[prefix] = ""
        for k, v in obj.items():
            flatten(v, f"{prefix}.{k}" if prefix else str(k), out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            flatten(v, f"{prefix}.{i}" if prefix else str(i), out)
    else:
        out[prefix] = "" if obj is None else (obj if isinstance(obj, str) else json.dumps(obj))
    return out


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=OrderedDict)


def _yaml_scalar(s):
    s = s.strip()
    if not s:
        return ""
    if s[0] in "\"'":
        q = s[0]
        end = s.rfind(q)
        body = s[1:end] if end > 0 else s[1:]
        if q == '"':
            try:
                return json.loads('"' + body + '"')
            except ValueError:
                return body
        return body.replace("''", "'")
    return re.sub(r"\s+#.*$", "", s)


def load_yaml(path):
    try:
        import yaml  # type: ignore
        with open(path, encoding="utf-8") as f:
            return yaml.safe_load(f) or {}
    except ImportError:
        pass
    # Minimal fallback: nested mappings of scalars, quoted strings, | and > block scalars.
    root = OrderedDict()
    stack = [(-1, root)]
    lines = open(path, encoding="utf-8").read().splitlines()
    i = 0
    while i < len(lines):
        raw = lines[i]
        i += 1
        if not raw.strip() or raw.lstrip().startswith("#") or raw.strip() == "---":
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        m = re.match(r"\s*(\"[^\"]*\"|'[^']*'|[^:]+?):(?:\s+(.*))?$", raw)
        if not m:
            continue
        key = m.group(1).strip().strip("\"'")
        val = m.group(2)
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]
        if val is None or val.strip() == "" or val.strip().startswith("#"):
            child = OrderedDict()
            parent[key] = child
            stack.append((indent, child))
        elif val.strip()[:1] in "|>":
            block = []
            while i < len(lines) and (not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip(" ")) > indent):
                block.append(lines[i].strip())
                i += 1
            parent[key] = ("\n" if val.strip()[0] == "|" else " ").join(block).strip()
        else:
            parent[key] = _yaml_scalar(val)
    return root


def load_php(path):
    """Parse a Laravel lang file: return [ 'key' => 'value', 'group' => [ ... ] ];"""
    src = open(path, encoding="utf-8").read()
    start = re.search(r"return\s*(\[|array\s*\()", src)
    if not start:
        return {}
    toks = re.findall(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"|=>|\[|\]|array\s*\(|\(|\)|,|[^\s,\[\]()'\"=]+",
                      src[start.start(1):])
    pos = 0

    def unq(t):
        if t[0] == "'":
            return t[1:-1].replace("\\'", "'").replace("\\\\", "\\")
        if t[0] == '"':
            return t[1:-1].replace('\\"', '"').replace("\\n", "\n")
        return t

    def parse_value():
        nonlocal pos
        t = toks[pos]
        if t == "[" or t.startswith("array"):
            close = "]" if t == "[" else ")"
            pos += 1
            out = OrderedDict()
            idx = 0
            while pos < len(toks) and toks[pos] != close:
                a = parse_value()
                if pos < len(toks) and toks[pos] == "=>":
                    pos += 1
                    out[str(a)] = parse_value()
                else:
                    out[str(idx)] = a
                    idx += 1
                if pos < len(toks) and toks[pos] == ",":
                    pos += 1
            pos += 1
            return out
        pos += 1
        # string concatenation with . is joined loosely
        val = unq(t)
        while pos + 1 < len(toks) and toks[pos] == ".":
            val += unq(toks[pos + 1])
            pos += 2
        return val

    try:
        return parse_value()
    except IndexError:
        return {}


def parse_po(path):
    """Return (entries, fuzzy_keys, plural_ids). entries: key -> msgstr (plural: msgstr[n] joined by \\x1f)."""
    entries, fuzzy, plural_ids = OrderedDict(), set(), {}
    cur, field, is_fuzzy = {}, None, False

    def flush():
        nonlocal cur, is_fuzzy
        if "msgid" in cur and cur["msgid"] != "":
            key = (cur.get("msgctxt", "") + "\x04" if "msgctxt" in cur else "") + cur["msgid"]
            if "msgid_plural" in cur:
                plural_ids[key] = cur["msgid_plural"]
                forms = [cur[k] for k in sorted(k for k in cur if k.startswith("msgstr["))]
                entries[key] = "\x1f".join(forms) if any(forms) else ""
            else:
                entries[key] = cur.get("msgstr", "")
            if is_fuzzy:
                fuzzy.add(key)
        cur, is_fuzzy = {}, False

    for line in open(path, encoding="utf-8").read().splitlines():
        s = line.strip()
        if s.startswith("#,") and "fuzzy" in s:
            if cur:
                flush()
            is_fuzzy = True
            continue
        if s.startswith("#~") or (s.startswith("#") and not s.startswith("#,")):
            continue
        m = re.match(r"(msgctxt|msgid_plural|msgid|msgstr(?:\[\d+\])?)\s+\"(.*)\"$", s)
        if m:
            if m.group(1) in ("msgctxt",) or (m.group(1) == "msgid" and "msgid" in cur):
                if "msgid" in cur:
                    flush()
            field = m.group(1)
            cur[field] = _po_unescape(m.group(2))
        elif s.startswith('"') and field:
            cur[field] += _po_unescape(s[1:-1])
        elif not s:
            if cur:
                flush()
            field = None
    if cur:
        flush()
    return entries, fuzzy, plural_ids


def _po_unescape(s):
    try:
        return json.loads('"' + s + '"')
    except ValueError:
        return s


# ----------------------------------------------------------------------------------------------- detection

def walk(root, max_depth=6):
    root = os.path.abspath(root)
    for d, dirs, files in os.walk(root):
        depth = d[len(root):].count(os.sep)
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not (x.startswith(".") and x not in (".", ".."))]
        if depth >= max_depth:
            dirs[:] = []
        yield d, dirs, files


def detect(root, only_dir=None):
    """Return a list of candidate layouts, best first. Each: dict(kind, dir, files{locale:[paths]}, sep)."""
    cands = []
    for d, dirs, files in walk(only_dir or root, 1 if only_dir else 6):
        if only_dir and os.path.abspath(d) != os.path.abspath(only_dir):
            continue
        # one file per locale
        per = defaultdict(list)
        for f in files:
            base, ext = os.path.splitext(f)
            if ext in (".json", ".yml", ".yaml") and is_locale(base.split(".")[-1]):
                per[base.split(".")[-1]].append(os.path.join(d, f))
        if len(per) >= 2:
            kind = "yaml" if any(p.endswith((".yml", ".yaml")) for v in per.values() for p in v) else "json"
            cands.append({"kind": kind, "dir": d, "files": dict(per), "sep": "."})
        # one folder per locale
        sub = [x for x in dirs if is_locale(x)]
        if len(sub) >= 2:
            per, kinds = {}, Counter()
            for loc in sub:
                paths = []
                for dd, _, ff in os.walk(os.path.join(d, loc)):
                    for f in ff:
                        if f.endswith((".json", ".php")):
                            paths.append(os.path.join(dd, f))
                            kinds[os.path.splitext(f)[1]] += 1
                if paths:
                    per[loc] = sorted(paths)
            if len(per) >= 2:
                kind = "php" if kinds[".php"] > kinds[".json"] else "jsonns"
                cands.append({"kind": kind, "dir": d, "files": per, "sep": "." if kind == "php" else ":"})
    # gettext
    po = defaultdict(list)
    pot = []
    for d, dirs, files in walk(only_dir or root):
        for f in files:
            p = os.path.join(d, f)
            if f.endswith(".pot"):
                pot.append(p)
            elif f.endswith(".po"):
                parts = os.path.relpath(p, only_dir or root).split(os.sep)
                loc = next((x for x in reversed(parts[:-1]) if is_locale(x)), None) or \
                    (os.path.splitext(f)[0] if is_locale(os.path.splitext(f)[0]) else None)
                if loc:
                    po[loc].append(p)
    if po:
        cands.append({"kind": "po", "dir": os.path.commonpath([p for v in po.values() for p in v]),
                      "files": dict(po), "sep": "", "pot": pot})
    cands.sort(key=lambda c: (len(c["files"]), sum(len(v) for v in c["files"].values())), reverse=True)
    return cands


def load_layout(c):
    """Return (locale -> OrderedDict key->value, fuzzy{locale:set}, notes, parse_errors[])."""
    data, fuzzy, notes, errors = {}, {}, [], []
    for loc, paths in sorted(c["files"].items()):
        merged = OrderedDict()
        for p in paths:
            try:
                if c["kind"] == "json":
                    merged.update(flatten(load_json(p)))
                elif c["kind"] == "yaml":
                    obj = load_yaml(p)
                    if isinstance(obj, dict) and len(obj) == 1 and is_locale(str(next(iter(obj)))):
                        obj = next(iter(obj.values()))  # Rails: top key is the locale
                    merged.update(flatten(obj))
                elif c["kind"] in ("jsonns", "php"):
                    rel = os.path.relpath(p, os.path.join(c["dir"], loc))
                    ns = os.path.splitext(rel)[0].replace(os.sep, "/")
                    obj = load_json(p) if p.endswith(".json") else load_php(p)
                    for k, v in flatten(obj).items():
                        merged[f"{ns}{c['sep']}{k}"] = v
                elif c["kind"] == "po":
                    e, fz, pl = parse_po(p)
                    merged.update(e)
                    c.setdefault("plural_ids", {}).update(pl)
                    fuzzy.setdefault(loc, set()).update(fz)
            except Exception as ex:  # noqa: BLE001 - report, do not crash
                errors.append((loc, p, f"{type(ex).__name__}: {ex}"))
        data[loc] = merged
    if c["kind"] == "po" and c.get("pot"):
        src = OrderedDict()
        for p in c["pot"]:
            e, _, pl = parse_po(p)
            src.update(e)
            c.setdefault("plural_ids", {}).update(pl)
        c["pot_keys"] = src
    return data, fuzzy, notes, errors


# ----------------------------------------------------------------------------------------------- placeholders

class ICUError(Exception):
    pass


def icu_scan(s):
    """Return (variables set, list of (var, type, branches set)). Raises ICUError on malformed text."""
    n = len(s)
    vars_, plurals = set(), []

    def parse_msg(i, depth):
        while i < n:
            c = s[i]
            if c == "'":
                if i + 1 < n and s[i + 1] == "'":
                    i += 2
                    continue
                if i + 1 < n and s[i + 1] in "{}#|":
                    j = s.find("'", i + 1)
                    i = n if j < 0 else j + 1
                    continue
                i += 1
                continue
            if c == "{":
                i = parse_arg(i + 1)
                continue
            if c == "}":
                if depth > 0:
                    return i + 1
                raise ICUError("unbalanced }")
            i += 1
        if depth > 0:
            raise ICUError("unclosed {")
        return i

    def read_until(i, stops):
        j = i
        while j < n and s[j] not in stops:
            j += 1
        if j >= n:
            raise ICUError("unclosed {")
        return s[i:j].strip(), j

    def parse_arg(i):
        name, j = read_until(i, ",}{")
        if s[j] == "{" or not re.fullmatch(r"[\w.$-]+", name or "-"):
            raise ICUError(f"not an ICU argument: {{{name}")
        vars_.add(name)
        if s[j] == "}":
            return j + 1
        typ, k = read_until(j + 1, ",}{")
        if s[k] == "}":
            return k + 1
        if typ in ("plural", "select", "selectordinal"):
            if s[k] == ",":
                k += 1
            branches = set()
            while True:
                while k < n and s[k].isspace():
                    k += 1
                if k >= n:
                    raise ICUError("unclosed plural")
                if s[k] == "}":
                    plurals.append((name, typ, branches))
                    return k + 1
                m = re.compile(r"[^\s{}]+").match(s, k)
                if not m:
                    raise ICUError("bad selector")
                sel = m.group(0)
                k = m.end()
                if sel.startswith("offset:"):
                    continue
                while k < n and s[k].isspace():
                    k += 1
                if k >= n or s[k] != "{":
                    raise ICUError(f"selector {sel} without {{...}}")
                k = parse_msg(k + 1, 1)
                branches.add(sel)
        # number / date / time with a style: skip to the matching brace
        depth = 1
        k += 1 if s[k] == "," else 0
        while k < n and depth:
            depth += {"{": 1, "}": -1}.get(s[k], 0)
            k += 1
        if depth:
            raise ICUError("unclosed {")
        return k

    parse_msg(0, 0)
    return vars_, plurals


def placeholders(value, kind):
    """Return (Counter of placeholder tokens, plural list or None if not ICU)."""
    toks = Counter()
    plurals = None
    v = value
    for m in re.finditer(r"\{\{\s*-?\s*([\w.$]+)[^}]*\}\}", v):  # i18next {{name}} / {{name, format}}
        toks["{{" + m.group(1) + "}}"] += 1
    v = re.sub(r"\{\{.*?\}\}", "", v)
    v = re.sub(r"\$t\([^)]*\)", "", v)  # i18next nesting
    v = re.sub(r"%\{\w+\}", "", v)  # Ruby %{name}, counted below
    if "{" in v:
        try:
            vs, plurals = icu_scan(v)
            for x in vs:
                toks["{" + x + "}"] += 1
        except ICUError:
            for m in re.finditer(r"\{\s*([\w.$]+)\s*[,}]", v):
                toks["{" + m.group(1) + "}"] += 1
    for m in re.finditer(r"%\{(\w+)\}", value):  # Ruby
        toks["%{" + m.group(1) + "}"] += 1
    for m in re.finditer(r"%\((\w+)\)[sdifr]|%(\d+\$)?[-+ 0#]*\d*(?:\.\d+)?(?:l{0,2}|h)[sdifuxXeEgGc@]", value):
        t = m.group(0)
        if re.match(r"%\(", t) or "$" in t:
            toks[t] += 1
        else:
            toks["%" + t[-1]] += 1
    if kind == "php":
        for m in re.finditer(r"(?<![\w:]):([A-Za-z_]\w*)", value):
            toks[":" + m.group(1).lower()] += 1
    return toks, plurals


TAG_RE = re.compile(r"<\s*(/?)\s*([A-Za-z][\w-]*|\d+)\b[^<>]*?(/?)\s*>")


def tags(value):
    return Counter((m.group(1) + m.group(2).lower() + m.group(3)) for m in TAG_RE.finditer(value))


def letters(s):
    return re.sub(r"[\W\d_]+", "", s, flags=re.U)


# ----------------------------------------------------------------------------------------------- code scan

def read_first_arg(text, i):
    """Parse the first call argument starting at text[i] (just after '('). Return (kind, value, end)."""
    n = len(text)
    while i < n and text[i] in " \t\r\n":
        i += 1
    if i >= n:
        return None, None, i
    q = text[i]
    if q in "'\"`":
        j = i + 1
        buf = []
        while j < n and text[j] != q:
            if text[j] == "\\" and j + 1 < n:
                buf.append(text[j + 1])
                j += 2
                continue
            if q != "`" and text[j] == "\n":
                return None, None, j
            buf.append(text[j])
            j += 1
        lit = "".join(buf)
        k = j + 1
        while k < n and text[k] in " \t\r\n":
            k += 1
        if q == "`" and "${" in lit:
            return "dynamic", lit.split("${")[0], k
        if k < n and text[k] == "+":
            return "dynamic", lit, k
        return "static", lit, k
    if text.startswith(("{", "["), i) or text[i] == ")":
        return None, None, i
    m = re.compile(r"[\w$.\[\]?()]+").match(text, i)
    return "dynamic", "", (m.end() if m else i)


DECL_RE = re.compile(
    r"(?:const|let|var)\s+(?:\{\s*t\s*(?::\s*(?P<alias>[\w$]+))?[^}]*\}|(?P<name>[\w$]+))\s*=\s*(?:await\s+)?"
    r"(?P<fn>useTranslations|getTranslations|useTranslation|getTranslation|useI18n|getFixedT|withTranslation)"
    r"\s*\(\s*(?P<arg>[^)]*)\)")
NS_FROM_ARG = re.compile(r"""^\s*(?:\[\s*)?['"`]([^'"`]+)['"`]|namespace\s*:\s*['"`]([^'"`]+)['"`]""")
CALL_RE = re.compile(
    r"(?<![\w$.])(?P<callee>(?:i18n|i18next|I18n|\$i18n|this\.\$i18n)\.t|\$t|__|trans|trans_choice|@lang|@choice|"
    r"_|gettext|ngettext|pgettext|npgettext|[\w$]+)(?:\.(?:rich|markup|raw|has))?\s*\(")
TRANS_RE = re.compile(r"""i18nKey\s*=\s*(?:\{\s*)?(['"`])([^'"`]*)\1""")
TRANS_NS_RE = re.compile(r"""<Trans\b[^>]*?\bns\s*=\s*(?:\{\s*)?['"`]([^'"`]+)['"`]""")
KEY_OPT_NS = re.compile(r"""^\s*,\s*\{[^}]*\bns\s*:\s*['"`]([^'"`]+)['"`]""")


def scan_code(roots, skip_paths, kind):
    """Return (static uses [(key, ns, file, line)], dynamic uses [(prefix, ns, file, line, snippet)], files_scanned)."""
    static, dynamic, nfiles = [], [], 0
    gettext_names = {"_", "gettext", "ngettext", "pgettext", "npgettext"}
    base_names = {"t", "$t", "__", "trans", "trans_choice", "@lang", "@choice", "i18n.t", "i18next.t",
                  "I18n.t", "$i18n.t", "this.$i18n.t"}
    if kind == "po":
        base_names |= gettext_names
    skip_abs = {os.path.abspath(p) for p in skip_paths}
    for root in roots:
        for d, dirs, files in walk(root, 12):
            if any(os.path.abspath(d).startswith(s) for s in skip_abs):
                dirs[:] = []
                continue
            for f in files:
                if not f.endswith(CODE_EXT) or f.endswith((".d.ts", ".min.js")) or ".test." in f or ".spec." in f:
                    continue
                p = os.path.join(d, f)
                try:
                    text = open(p, encoding="utf-8").read()
                except (UnicodeDecodeError, OSError):
                    continue
                nfiles += 1
                decls = []  # (pos, name, ns)
                for m in DECL_RE.finditer(text):
                    nm = NS_FROM_ARG.search(m.group("arg") or "")
                    ns = (nm.group(1) or nm.group(2)) if nm else None
                    name = m.group("alias") or m.group("name") or "t"
                    decls.append((m.start(), name, ns))
                names = base_names | {x[1] for x in decls}

                def line_of(pos):
                    return text.count("\n", 0, pos) + 1

                for m in CALL_RE.finditer(text):
                    callee = m.group("callee")
                    if callee not in names:
                        continue
                    if callee in ("pgettext", "npgettext"):
                        continue  # context form: msgctxt + msgid, skipped (rare)
                    akind, val, end = read_first_arg(text, m.end())
                    if akind is None:
                        continue
                    ns = None
                    for pos, nm_, ns_ in decls:
                        if nm_ == callee and pos < m.start():
                            ns = ns_
                    om = KEY_OPT_NS.match(text, end)
                    if om:
                        ns = om.group(1)
                    if akind == "static" and val.startswith("."):
                        akind = "dynamic"  # Rails lazy lookup: depends on the view path
                    if akind == "static":
                        if val.strip() == "" or (kind != "po" and "\n" in val):
                            continue
                        static.append((val, ns, p, line_of(m.start())))
                    else:
                        snippet = text[m.start(): min(len(text), end + 1)].split("\n")[0][:80]
                        dynamic.append((val, ns, p, line_of(m.start()), snippet))
                for m in TRANS_RE.finditer(text):
                    tag_start = text.rfind("<Trans", 0, m.start())
                    nsm = TRANS_NS_RE.match(text, tag_start) if tag_start >= 0 else None
                    ns = nsm.group(1) if nsm else None
                    if ns is None:
                        for pos, nm_, ns_ in decls:
                            if pos < m.start():
                                ns = ns_
                    if m.group(1) == "`" and "${" in m.group(2):
                        dynamic.append((m.group(2).split("${")[0], ns, p, line_of(m.start()), m.group(0)[:80]))
                    else:
                        static.append((m.group(2), ns, p, line_of(m.start())))
    return static, dynamic, nfiles


def candidates(key, ns, kind, namespaces):
    """Possible full keys for a code reference, for the given layout kind."""
    out = []
    if kind == "jsonns":
        if ":" in key:
            nsp, rest = key.split(":", 1)
            return [f"{nsp}:{rest}"]
        if ns:
            full = f"{ns}.{key}"
            out.append(f"{ns}:{key}")
            parts = full.split(".")
            for i in range(1, len(parts)):  # next-intl style dotted namespace over folder files
                out.append(".".join(parts[:i]) + ":" + ".".join(parts[i:]))
            return out
        out = [f"{n}:{key}" for n in namespaces]
        parts = key.split(".")
        for i in range(1, len(parts)):
            out.append(".".join(parts[:i]) + ":" + ".".join(parts[i:]))
        return out
    if kind == "po":
        return [key]
    if ns:
        out.append(f"{ns}.{key}")
        if ":" in ns:
            out.append(ns.replace(":", ".") + "." + key)
    if ":" in key:
        out.append(key.replace(":", ".", 1))
    out.append(key)
    return out


# ----------------------------------------------------------------------------------------------- checks

def plural_base(key):
    m = re.match(r"^(.*)_(zero|one|two|few|many|other)$", key)
    return (m.group(1), m.group(2)) if m else (None, None)


def load_allowlist(root, path):
    values, keys = set(), []
    paths = [path] if path else [os.path.join(root, n) for n in (".i18n-allowlist", "i18n-allowlist.txt")]
    for p in paths:
        if p and os.path.isfile(p):
            for line in open(p, encoding="utf-8"):
                s = line.strip()
                if not s or s.startswith("#"):
                    continue
                if s.startswith("key:"):
                    keys.append(s[4:].strip())
                else:
                    values.add(s.lower())
    return values, keys


def run(args):
    root = os.path.abspath(args.root)
    cands = detect(root, os.path.join(root, args.dir) if args.dir else None)
    if not cands:
        return None, "no locale files found (looked for messages/<locale>.json, locales/<locale>/<ns>.json, " \
                     "*.po, config/locales/*.yml, resources/lang/<locale>/*.php); pass --dir"
    layout = cands[0]
    data, fuzzy, notes, perrors = load_layout(layout)
    kind = layout["kind"]
    locs = sorted(data)
    source = args.source or ("msgid" if kind == "po" else None) or ("en" if "en" in data else next((l for l in locs if lang_of(l) == "en"), None)) \
        or max(locs, key=lambda l: len(data[l]))
    if source not in data and kind != "po":
        return None, f"source locale {source!r} not found; have {', '.join(locs)}"
    if kind == "po":
        src_map = layout.get("pot_keys") or OrderedDict()
        if not src_map:
            for l in locs:
                for k in data[l]:
                    src_map.setdefault(k, "")
        pids = layout.get("plural_ids", {})
        src = OrderedDict((k, pids.get(k, k.split("\x04")[-1])) for k in src_map)
        targets = [l for l in locs if l != source]
    else:
        src = data[source]
        targets = [l for l in locs if l != source]
    if args.locales:
        want = set(args.locales.split(","))
        targets = [l for l in targets if l in want]
    issues = []

    def add(cat, loc, key, msg, file=None, line=None, **extra):
        it = {"category": cat, "severity": SEVERITY[cat], "locale": loc, "key": key, "message": msg}
        if file:
            it["file"] = os.path.relpath(file, root)
        if line:
            it["line"] = line
        it.update(extra)
        issues.append(it)

    for loc, p, err in perrors:
        add("parse_error", loc, None, f"cannot parse {os.path.relpath(p, root)}: {err}")

    allow_vals, allow_keys = load_allowlist(root, args.allowlist)
    namespaces = sorted({k.split(":", 1)[0] for k in src if ":" in k}) if kind == "jsonns" else []

    # plural groups in the source (i18next suffix style)
    src_plural = defaultdict(set)
    for k in src:
        b, c = plural_base(k)
        if b is not None:
            src_plural[b].add(c)
    src_plural = {b: cs for b, cs in src_plural.items() if "other" in cs}

    def is_allowed(key, value):
        if any(fnmatch.fnmatchcase(key, g) for g in allow_keys):
            return True
        v = value.strip().lower()
        if v in allow_vals:
            return True
        rest = v
        for a in sorted(allow_vals, key=len, reverse=True):
            rest = rest.replace(a, " ")
        return len(letters(rest)) == 0

    # --- per value checks in the source itself
    for k, v in src.items():
        if kind != "po" and isinstance(v, str) and not v.strip():
            add("empty", source, k, "empty value in the source locale")
        if kind != "po":
            _, pl = placeholders(v, kind)
            for var, typ, br in (pl or []):
                if "other" not in br:
                    add("plural_other", source, k, f"ICU {typ} on {{{var}}} has no `other` branch (has: {', '.join(sorted(br))})")
            if v.startswith(STUB_MARKER):
                add("stub", source, k, "stub marker left in value")

    for loc in targets:
        tgt = data[loc]
        lang = lang_of(loc)
        same_lang = lang == lang_of(source)
        need = PLURAL_FORMS.get(lang, ["one", "other"])
        # missing / plural groups
        for k, sv in src.items():
            b, cat_ = plural_base(k)
            if b in src_plural:
                continue
            if kind == "po":
                tv = tgt.get(k)
                if tv is None or tv.replace("\x1f", "").strip() == "":
                    add("missing", loc, k.split("\x04")[-1], "no translation (msgstr empty or entry absent)")
                continue
            if k not in tgt:
                add("missing", loc, k, f"missing (source: {sv[:60]!r})")
        for b, cats in src_plural.items():
            have = {c for c in PLURAL_CATS if f"{b}_{c}" in tgt}
            if not have:
                add("missing", loc, f"{b}_other", f"missing plural group {b}_* (source has {', '.join(sorted(cats))})")
                continue
            lack = [c for c in need if c not in have]
            if "other" in lack:
                add("plural_other", loc, f"{b}_other", "plural group has no _other form")
            elif lack:
                add("plural_forms", loc, b, f"{loc} needs plural forms {', '.join(need)}; missing: {', '.join(lack)}")
        # extra keys
        for k in tgt:
            if k in src:
                continue
            b, c = plural_base(k)
            if b in src_plural and c in PLURAL_CATS:
                continue
            if kind == "po" and layout.get("pot_keys") is None:
                continue
            add("extra", loc, k.split("\x04")[-1], "key not in the source locale (orphan; renamed or removed?)")
        if kind == "po":
            for k in sorted(fuzzy.get(loc, ())):
                add("fuzzy", loc, k.split("\x04")[-1], "marked fuzzy: needs review, gettext ignores it at runtime")
        # value checks
        for k, tv in tgt.items():
            if k not in src or not isinstance(tv, str):
                continue
            sv = src[k]
            if kind == "po":
                if not tv.replace("\x1f", "").strip():
                    continue
                tv = tv.split("\x1f")[-1]
            elif not tv.strip():
                if sv.strip():
                    add("empty", loc, k, "empty value")
                continue
            if tv.startswith(STUB_MARKER):
                add("stub", loc, k, "stub marker: needs a real translation")
                continue
            sp, spl = placeholders(sv, kind)
            tp, tpl = placeholders(tv, kind)
            positional = lambda c: {t: n for t, n in c.items() if t.startswith("%") and len(t) == 2}
            if set(sp) != set(tp) or positional(sp) != positional(tp):
                lost = sorted(set(sp) - set(tp))
                added = sorted(set(tp) - set(sp))
                bits = []
                if lost:
                    bits.append("missing " + " ".join(lost))
                if added:
                    bits.append("unknown " + " ".join(added))
                if not bits:
                    bits.append(f"count differs: {dict(sp)} vs {dict(tp)}")
                add("placeholder", loc, k, "; ".join(bits), source_value=sv, value=tv)
            for var, typ, br in (tpl or []):
                if "other" not in br:
                    add("plural_other", loc, k, f"ICU {typ} on {{{var}}} has no `other` branch (has: {', '.join(sorted(br))})")
                elif typ == "plural":
                    lack = [c for c in need if c not in br]
                    if lack:
                        add("plural_forms", loc, k, f"ICU plural for {loc} should cover {', '.join(need)}; missing: {', '.join(lack)}")
            if tags(sv) != tags(tv):
                add("html", loc, k, f"tags differ: source {sorted(tags(sv).elements())} vs {sorted(tags(tv).elements())}")
            # untranslated
            if (not same_lang and tv.strip() == sv.strip() and len(letters(re.sub(r"\{[^{}]*\}|<[^>]*>|%\w", "", sv))) >= 4
                    and not re.fullmatch(r"\s*(https?://|mailto:|www\.)\S*\s*", sv)
                    and not (sv.strip().lower() in INTERNATIONAL_WORDS)
                    and not re.fullmatch(r"[A-Z0-9][A-Z0-9 &.+-]*", sv.strip())
                    and not is_allowed(k, sv)):
                add("untranslated", loc, k, f"identical to {source}: {sv[:60]!r}")
            # length ratio
            ls, lt = len(sv.strip()), len(tv.strip())
            if ls >= 12 and tv.strip() != sv.strip():
                lo = 0.15 if lang in CJK else 0.3
                r = lt / ls
                if r < lo or r > 3.0:
                    add("length", loc, k, f"length ratio {r:.2f} ({lt} vs {ls} chars): truncated or wrong string?")

    # --- code usage
    static, dynamic, nfiles = [], [], 0
    if not args.no_code:
        roots = [os.path.join(root, c) for c in args.code.split(",")] if args.code else [root]
        loc_dirs = [os.path.dirname(p) for v in layout["files"].values() for p in v]
        static, dynamic, nfiles = scan_code([r for r in roots if os.path.isdir(r)], loc_dirs + [layout["dir"]] if kind != "po" else [], kind)
    src_keys = set(src)
    prefix_index = sorted(src_keys)
    used = set()
    seen_missing = set()

    def resolve(key, ns):
        for c in candidates(key, ns, kind, namespaces):
            if c in src_keys:
                return c
            if c in src_plural:
                return c + "_other"
            if any(x.startswith(c + ".") for x in prefix_index):  # object / t.raw on a subtree
                return c + ".*"
        return None

    for key, ns, f, line in static:
        hit = resolve(key, ns)
        if hit:
            if hit.endswith(".*"):
                used.update(x for x in src_keys if x.startswith(hit[:-1]))
            else:
                used.add(hit)
                b, _ = plural_base(hit)
                if b in src_plural:
                    used.update(f"{b}_{c}" for c in src_plural[b])
            continue
        if ns is None and kind != "po":
            # t() without a namespace declaration in this file: often a namespaced t passed in as a prop
            # or built by a helper. If the key exists under some namespace, it cannot be verified, not missing.
            tails = sorted(x for x in src_keys if x.endswith("." + key) or x.endswith(":" + key))
            if tails:
                add("dynamic", "*", key, f"t({key!r}) has no namespace in this file (t passed in or wrapped?); "
                    f"matches {', '.join(tails[:3])}{' ...' if len(tails) > 3 else ''}", f, line, matches=len(tails))
                used.update(tails)
                continue
        shown = candidates(key, ns, kind, namespaces)[0] if (ns or kind == "jsonns") else key
        if kind == "jsonns" and not ns and ":" not in key:
            shown = key
        if (shown, f) in seen_missing:
            continue
        seen_missing.add((shown, f))
        add("used_missing", "*", shown, f"used in code but not in the source locale ({source})", f, line)

    dyn_prefixes = []
    for prefix, ns, f, line, snip in dynamic:
        cands_ = candidates(prefix, ns, kind, namespaces) if (prefix or ns) else [""]
        matched = sorted({k for c in cands_ for k in src_keys if c and k.startswith(c)})
        if prefix or ns:
            dyn_prefixes.extend(c for c in cands_ if c)
        if matched:
            msg = f"dynamic key, cannot verify statically: {snip!r}; {len(matched)} source keys under {cands_[0]!r}*"
        elif prefix or ns:
            msg = f"dynamic key, cannot verify statically: {snip!r}; no source key starts with {cands_[0]!r}"
        else:
            msg = f"dynamic key, cannot verify statically: {snip!r}"
        add("dynamic", "*", (cands_[0] + "*") if cands_[0] else None, msg, f, line, matches=len(matched))

    if static and not args.no_unused:
        for k in src:
            if k in used or any(k.startswith(p) for p in dyn_prefixes):
                continue
            add("unused", source, k.split("\x04")[-1], "not referenced in scanned code (check before deleting: "
                "keys can be built at runtime or used by other apps)")

    fail_on = set(DEFAULT_FAIL)
    if args.strict:
        fail_on |= STRICT_EXTRA
    if args.fail_on:
        fail_on = set(x.strip() for x in args.fail_on.split(",") if x.strip())
    for it in issues:
        it["fails"] = it["category"] in fail_on
    issues.sort(key=lambda i: (ORDER.index(i["category"]), i["locale"] or "", i["key"] or ""))
    report = {
        "root": args.root,
        "layout": {"kind": kind, "dir": os.path.relpath(layout["dir"], root),
                   "other_candidates": [os.path.relpath(c["dir"], root) for c in cands[1:4]]},
        "source": source, "locales": ([source] if source in data else []) + targets,
        "keys_in_source": len(src), "code_files_scanned": nfiles,
        "code_refs": {"static": len(static), "dynamic": len(dynamic)},
        "fail_on": sorted(fail_on),
        "summary": {loc: dict(Counter(i["category"] for i in issues if i["locale"] == loc)) for loc in
                    ([source] + [t for t in targets if t != source] + ["*"])},
        "issues": issues,
        "failing": sum(1 for i in issues if i["fails"]),
    }
    if args.fix_stub:
        report["stubbed"] = fix_stub(layout, data, src, source, targets, issues, root)
    return report, None


# ----------------------------------------------------------------------------------------------- fix-stub

def set_path(obj, parts, value):
    for p in parts[:-1]:
        if p not in obj or not isinstance(obj[p], dict):
            obj[p] = OrderedDict()
        obj = obj[p]
    obj[parts[-1]] = value


def reorder_like(obj, ref):
    if not isinstance(obj, dict) or not isinstance(ref, dict):
        return obj
    out = OrderedDict()
    for k in ref:
        if k in obj:
            out[k] = reorder_like(obj[k], ref[k])
    for k in obj:
        if k not in out:
            out[k] = obj[k]
    return out


def fix_stub(layout, data, src, source, targets, issues, root):
    kind = layout["kind"]
    if kind not in ("json", "jsonns"):
        return {"error": f"--fix-stub supports JSON layouts only (this one is {kind})"}
    written = {}
    missing = defaultdict(list)
    for it in issues:
        if it["category"] == "missing" and it["locale"] in targets:
            missing[it["locale"]].append(it["key"])
    for loc, keys in missing.items():
        by_file = defaultdict(list)
        for k in keys:
            if kind == "json":
                by_file[layout["files"][loc][0]].append((k, k))
            else:
                ns, rest = k.split(":", 1)
                by_file[os.path.join(layout["dir"], loc, ns + ".json")].append((k, rest))
        for path, items in by_file.items():
            raw = open(path, encoding="utf-8").read() if os.path.exists(path) else "{}"
            obj = json.loads(raw, object_pairs_hook=OrderedDict)
            ind = re.search(r"\n([ \t]+)\"", raw)
            indent = ind.group(1) if ind else "  "
            nested = any(isinstance(v, dict) for v in obj.values()) or kind == "jsonns" or not obj
            for full, k in items:
                val = f"{STUB_MARKER} {src[full]}"
                if nested and "." in k and k not in obj:
                    set_path(obj, k.split("."), val)
                else:
                    obj[k] = val
            if kind == "json":
                ref = load_json(layout["files"][source][0])
            else:
                rp = os.path.join(layout["dir"], source, os.path.relpath(path, os.path.join(layout["dir"], loc)))
                ref = load_json(rp) if os.path.exists(rp) else {}
            obj = reorder_like(obj, ref)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(json.dumps(obj, ensure_ascii=False, indent=indent.replace("\t", "\t")) + "\n")
            written[os.path.relpath(path, root)] = len(items)
    return written


# ----------------------------------------------------------------------------------------------- output

def human(rep, show_info):
    out = []
    lay = rep["layout"]
    out.append(f"i18n check: {lay['kind']} layout in {lay['dir'] or '.'}, source {rep['source']} "
               f"({rep['keys_in_source']} keys), {len(rep['locales'])} locales, "
               f"{rep['code_files_scanned']} code files ({rep['code_refs']['static']} static refs, "
               f"{rep['code_refs']['dynamic']} dynamic)")
    if lay["other_candidates"]:
        out.append(f"  other message folders found (not checked, use --dir): {', '.join(lay['other_candidates'])}")
    cols = ["missing", "extra", "placeholder", "plural_other", "plural_forms", "untranslated", "empty", "html",
            "stub", "length"]
    heads = ["locale", "missing", "extra", "placeh.", "plural", "pl.forms", "same-as-src", "empty", "html", "stub", "length"]
    rows = [heads]
    for loc in rep["locales"]:
        s = rep["summary"].get(loc, {})
        rows.append([loc] + [str(s.get(c, 0) or "-") for c in cols])
    w = [max(len(r[i]) for r in rows) for i in range(len(heads))]
    out.append("")
    for r in rows:
        out.append("  " + "  ".join(c.ljust(w[i]) for i, c in enumerate(r)))
    star = rep["summary"].get("*", {})
    out.append(f"  code: {star.get('used_missing', 0)} key(s) used in code but missing from {rep['source']}, "
               f"{star.get('dynamic', 0)} dynamic key(s) that cannot be verified, "
               f"{rep['summary'].get(rep['source'], {}).get('unused', 0)} unused key(s)")
    by = defaultdict(list)
    for it in rep["issues"]:
        by[it["category"]].append(it)
    titles = {"parse_error": "Files that do not parse", "missing": "Missing keys",
              "used_missing": "Used in code, missing in the source locale", "placeholder": "Placeholder mismatch",
              "plural_other": "Plural/select without `other`", "empty": "Empty values", "html": "Tag mismatch",
              "stub": "Stub markers left", "untranslated": "Identical to the source (probably untranslated)",
              "extra": "Extra keys (not in source)", "plural_forms": "Plural forms the locale needs",
              "fuzzy": "Fuzzy entries", "length": "Suspicious length ratio", "unused": "Unused keys",
              "dynamic": "Dynamic keys (cannot verify)"}
    for cat in ORDER:
        items = by.get(cat)
        if not items or (SEVERITY[cat] == "info" and not show_info and cat != "dynamic"):
            if items and SEVERITY[cat] == "info":
                out.append(f"\n{titles[cat]}: {len(items)} (show with --verbose)")
            continue
        flag = "FAIL" if items[0]["fails"] else SEVERITY[cat]
        out.append(f"\n{titles[cat]} [{flag}] ({len(items)})")
        for it in items[:200]:
            where = f"  {it['file']}:{it['line']}" if it.get("file") else ""
            loc = "" if it["locale"] == "*" else f"{it['locale']:<6} "
            out.append(f"  {loc}{it['key'] or ''}  {it['message']}{where}")
        if len(items) > 200:
            out.append(f"  ... {len(items) - 200} more (use --json)")
    if rep.get("stubbed"):
        out.append(f"\nStubbed with {STUB_MARKER!r} (these still fail until translated): {rep['stubbed']}")
    out.append("")
    out.append(f"RESULT: {'FAIL' if rep['failing'] else 'OK'}: {rep['failing']} failing issue(s) "
               f"(fail-on: {', '.join(rep['fail_on'])})")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root", nargs="?", default=".", help="project root (default: .)")
    ap.add_argument("--source", help="source locale (default: en, else the locale with most keys)")
    ap.add_argument("--dir", help="messages folder relative to root, if auto-detection picks the wrong one")
    ap.add_argument("--code", help="comma-separated code folders to scan (default: whole root)")
    ap.add_argument("--locales", help="only check these target locales (comma-separated)")
    ap.add_argument("--allowlist", help="file of values/keys allowed to stay identical to the source "
                    "(default: .i18n-allowlist or i18n-allowlist.txt in root; lines 'key:<glob>' match keys)")
    ap.add_argument("--json", action="store_true", help="machine-readable report on stdout")
    ap.add_argument("--strict", action="store_true", help="also fail on untranslated, extra, plural_forms, fuzzy")
    ap.add_argument("--fail-on", help="exact comma-separated list of failing categories (overrides defaults)")
    ap.add_argument("--no-code", action="store_true", help="skip the code scan")
    ap.add_argument("--no-unused", action="store_true", help="do not report unused keys")
    ap.add_argument("--verbose", "-v", action="store_true", help="list info items (unused, length) in the table output")
    ap.add_argument("--fix-stub", action="store_true",
                    help=f"write missing keys into target JSON files as '{STUB_MARKER} <source text>' (they still fail)")
    args = ap.parse_args(argv)
    rep, err = run(args)
    if err:
        print(f"i18n check: {err}", file=sys.stderr)
        return 2
    if args.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
    else:
        print(human(rep, args.verbose))
    return 1 if rep["failing"] else 0


if __name__ == "__main__":
    sys.exit(main())
