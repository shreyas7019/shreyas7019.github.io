#!/usr/bin/env python3
"""Validate the generated PBIP without Power BI: JSON parses, TMDL structure, DAX/visual references, zip, size.
Run:  python3 src/check_pbip.py   (exit code 1 on any failure)
Checks structure and references only; it cannot prove that Power BI Desktop accepts the DAX, M or TMDL syntax.
"""
import json
import re
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_pbip as b  # noqa: E402  (reuses NAME, paths and the DAX parser)

OUT, SM, RP = b.OUT, b.OUT / f"{b.NAME}.SemanticModel", b.OUT / f"{b.NAME}.Report"
errors = []


def err(msg):
    errors.append(msg)


def unq(n):
    return n[1:-1].replace("''", "'") if n.startswith("'") else n


NAME_RE = r"('(?:[^']|'')+'|[^\s=]+)"

# 1. every JSON-like file parses
n_json = 0
for p in OUT.rglob("*"):
    if p.is_file() and (p.suffix in (".json", ".pbip", ".pbir", ".pbism") or p.name == ".platform"):
        try:
            json.loads(p.read_text(encoding="utf-8"))
            n_json += 1
        except Exception as e:
            err(f"bad JSON {p}: {e}")

# 2. project wiring
pbip = json.loads((OUT / f"{b.NAME}.pbip").read_text())
if not (OUT / pbip["artifacts"][0]["report"]["path"]).is_dir():
    err("pbip report path missing")
pbir = json.loads((RP / "definition.pbir").read_text())
if not (RP / pbir["datasetReference"]["byPath"]["path"]).resolve().samefile(SM):
    err("definition.pbir does not point at the semantic model")
for must in (SM / "definition.pbism", SM / ".platform", RP / ".platform", SM / "definition/model.tmdl",
             SM / "definition/database.tmdl", RP / "definition/version.json", RP / "definition/report.json"):
    if not must.is_file():
        err(f"missing {must}")

# 3. parse TMDL
tables, measures, parts = {}, {}, {}
for f in sorted((SM / "definition/tables").glob("*.tmdl")):
    lines = f.read_text(encoding="utf-8").splitlines()
    tname = unq(re.match(rf"table {NAME_RE}$", lines[0]).group(1))
    tables[tname] = set()
    measures[tname] = {}
    parts[tname] = 0
    for i, l in enumerate(lines):
        if m := re.match(rf"\tcolumn {NAME_RE}$", l):
            tables[tname].add(unq(m.group(1)))
        elif m := re.match(rf"\tmeasure {NAME_RE} =(.*)$", l):
            body = [m.group(2).strip()] if m.group(2).strip() else []
            if not body:  # multi-line: contiguous lines indented 3 tabs (properties are at 2)
                j = i + 1
                while j < len(lines) and lines[j].startswith("\t\t\t"):
                    body.append(lines[j].strip())
                    j += 1
            measures[tname][unq(m.group(1))] = " ".join(" ".join(body).split())
        elif l.startswith("\tpartition "):
            parts[tname] += 1
        if "\t" not in l[:1] and i and l.strip() and not l.startswith(("table ", "\t")):
            err(f"{f.name}:{i + 1} unexpected top-level line")
model = (SM / "definition/model.tmdl").read_text(encoding="utf-8")
refs = [unq(x) for x in re.findall(rf"^ref table {NAME_RE}$", model, re.M)]
if sorted(refs) != sorted(tables):
    err(f"model.tmdl ref table list {sorted(refs)} != table files {sorted(tables)}")
for t, n in parts.items():
    if n != 1:
        err(f"table {t} has {n} partitions")
exprs = [unq(x) for x in re.findall(r"^expression " + NAME_RE, (SM / "definition/expressions.tmdl").read_text(encoding="utf-8"), re.M)]
if b.PARAM not in exprs:
    err(f"parameter {b.PARAM} missing from expressions.tmdl")
if sorted(exprs) != sorted(unq(x) for x in re.findall(rf"^ref expression {NAME_RE}$", model, re.M)):
    err("model.tmdl ref expression list != expressions.tmdl")
all_measures = {m for t in measures.values() for m in t}

# 4. measures == measures.dax, and every reference inside DAX resolves
dax = b.parse_dax((b.SRC / "measures.dax").read_text(encoding="utf-8"))
if {n for n, _, _ in dax} != all_measures:
    err(f"measures differ from measures.dax: {sorted({n for n, _, _ in dax} ^ all_measures)}")
by_name = {n: m for t in measures.values() for n, m in t.items()}
for name, body, _ in dax:
    if " ".join(" ".join(body).split()) != by_name.get(name):
        err(f"measure {name}: expression differs from measures.dax")
    text = re.sub(r'"[^"]*"', '""', " ".join(body))
    for t1, t2, c in re.findall(r"(?:'([^']+)'|\b(\w+))\[([^\]]+)\]", text):
        t = t1 or t2
        if t not in tables or (c not in tables[t] and c not in measures[t]):
            err(f"measure {name}: unknown reference {t}[{c}]")
    for c in re.findall(r"(?<![\w'\]])\[([^\]]+)\]", text):
        if c not in all_measures:
            err(f"measure {name}: unknown measure [{c}]")

# 5. relationships and sort-by columns
rel = (SM / "definition/relationships.tmdl").read_text(encoding="utf-8")
cols = re.findall(rf"^\t(?:from|to)Column: {NAME_RE}\.{NAME_RE}$", rel, re.M)
if len(cols) != 2 * len(re.findall(r"^relationship ", rel, re.M)) or not cols:
    err("relationship file malformed")
for t, c in cols:
    if unq(c) not in tables.get(unq(t), ()):
        err(f"relationship column {t}.{c} not in model")
for f in (SM / "definition/tables").glob("*.tmdl"):
    for c in re.findall(rf"sortByColumn: {NAME_RE}", f.read_text(encoding="utf-8")):
        if unq(c) not in tables[unq(f.stem)]:
            err(f"{f.name}: sortByColumn {c} missing")

# 6. report: pages, theme, visual bindings
pages = json.loads((RP / "definition/pages/pages.json").read_text())
folders = {p.name for p in (RP / "definition/pages").iterdir() if p.is_dir()}
if set(pages["pageOrder"]) != folders or pages["activePageName"] not in folders:
    err("pages.json does not match page folders")
rep = json.loads((RP / "definition/report.json").read_text())
if not (RP / "StaticResources/RegisteredResources" / rep["themeCollection"]["customTheme"]["name"]).is_file():
    err("custom theme file missing")


def walk(o, found):
    if isinstance(o, dict):
        for k in ("Column", "Measure"):
            if k in o and isinstance(o[k], dict) and "Property" in o[k]:
                found.append((k, o[k]["Expression"]["SourceRef"]["Entity"], o[k]["Property"]))
        for v in o.values():
            walk(v, found)
    elif isinstance(o, list):
        for v in o:
            walk(v, found)


spec = json.loads((b.SRC / "report_spec.json").read_text(encoding="utf-8"))
spec_pages = {p["name"]: p for p in spec["pages"]}
page_fields, n_vis = {}, 0
for pid in pages["pageOrder"]:
    pj = json.loads((RP / "definition/pages" / pid / "page.json").read_text())
    found = []
    for vf in (RP / "definition/pages" / pid / "visuals").glob("*/visual.json"):
        n_vis += 1
        walk(json.loads(vf.read_text()), found)
    for k, t, p in found:
        if k == "Column" and p not in tables.get(t, ()):
            err(f"page {pj['displayName']}: column {t}[{p}] not in model")
        if k == "Measure" and p not in measures.get(t, {}):
            err(f"page {pj['displayName']}: measure {t}[{p}] not in model")
    page_fields[pj["displayName"]] = {p for _, _, p in found}

# 7. every field the spec names for a page is bound on that page
for pname, sp in spec_pages.items():
    if pname not in page_fields:
        err(f"spec page {pname} missing from report")
        continue
    strings = []

    def collect(o):
        if isinstance(o, str):
            strings.append(o)
        elif isinstance(o, dict):
            [collect(v) for k, v in o.items() if k not in ("notes", "note", "preview", "filter", "sort")]
        elif isinstance(o, list):
            [collect(v) for v in o]
    collect(sp["visuals"])
    for s in strings:
        m = re.fullmatch(r"\w+\[(\w+)\]", s)
        name = m.group(1) if m else s if s in all_measures else None
        if name and name not in page_fields[pname]:
            err(f"spec field {s} not bound on page {pname}")

# 8. zip + size
zp = OUT / f"{b.NAME}-pbip.zip"
if not zp.is_file():
    err("zip missing")
else:
    with zipfile.ZipFile(zp) as z:
        names = set(z.namelist())
        if z.testzip():
            err("zip corrupt")
    for need in (f"powerbi/{b.NAME}.pbip", f"powerbi/{b.NAME}.SemanticModel/definition/model.tmdl",
                 f"powerbi/{b.NAME}.Report/definition.pbir") + tuple(f"data/processed/{t}.csv" for t in tables
                                                                    if t != "_Measures"):
        if need not in names:
            err(f"zip lacks {need}")
size = sum(p.stat().st_size for p in b.ROOT.rglob("*") if p.is_file())
if size > 8 * 1024 * 1024:
    err(f"project folder is {size / 1e6:.1f} MB (limit 8 MB)")

if errors:
    print("FAIL")
    print("\n".join(" - " + e for e in errors))
    sys.exit(1)
print(f"OK: {n_json} JSON files parse; {len(tables)} tables, {len(all_measures)} measures match measures.dax; "
      f"{n_vis} visuals across {len(pages['pageOrder'])} pages bind to existing fields; "
      f"{len(cols) // 2} relationships valid; zip ok; folder {size / 1e6:.1f} MB")
