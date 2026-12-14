#!/usr/bin/env python3
"""Generate a Power BI Project (PBIP: TMDL semantic model + PBIR report) from the kit in src/powerbi/.

Inputs : data/processed/*.csv, src/powerbi/*.pq (Power Query M), measures.dax, theme.json, report_spec.json
Outputs: powerbi/<Name>.pbip, <Name>.SemanticModel/, <Name>.Report/ and powerbi/<Name>-pbip.zip
Run from anywhere:  python3 src/build_pbip.py
Generated to the documented PBIP/TMDL/PBIR formats, NOT opened in Power BI Desktop (see README).
"""
import json
import re
import shutil
import uuid
import zipfile
from pathlib import Path

# ---- per-project configuration (the only part that differs between the two kits) ----
NAME = "EnergyEmissions"
PARAM = "DataFolder"  # M parameter holding the CSV folder
HOME = "_Measures"  # created as an empty hidden-column table that owns the measures
HIDDEN = {"DimEmissionSource.SortOrder", "DimEnergySource.SortOrder"}  # Fact* columns are always hidden
SORT_BY = {"DimEmissionSource.EmissionSource": "SortOrder", "DimEnergySource.EnergySource": "SortOrder"}
FORMATS = {"Selected Year": "0", "Population": "#,0", "KPI Colour CO2 YoY": None}
_S = [(16, 56, 240, 56), (272, 56, 992, 56)]  # Year dropdown + Region slicer
_C = [(16, 124, 300, 110), (332, 124, 300, 110), (648, 124, 300, 110), (964, 124, 300, 110)]
LAYOUT = {
    "Executive Overview": _S + _C + [(16, 250, 740, 454), (772, 250, 492, 454)],
    "Per Capita": _S + [(16, 124, 620, 280), (652, 124, 612, 280), (16, 420, 820, 284), (852, 420, 412, 284)],
    "Energy Transition": _S + [(16, 124, 620, 280), (652, 124, 612, 280), (16, 420, 400, 284), (432, 420, 832, 284)],
    "Country Tooltip": [(0, 0, 320, 240)],
}

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src" / "powerbi"
DATA = ROOT / "data" / "processed"
OUT = ROOT / "powerbi"
REL_FOLDER = "..\\data\\processed\\"  # parameter default, relative to <Name>.pbip
NS = uuid.UUID("6f1f3c0e-5b1a-4d57-9a53-0d1f2f7c9a11")

SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/"
S_PBIP = SCHEMA + "pbip/pbipProperties/1.0.0/schema.json"
S_PBISM = SCHEMA + "item/semanticModel/definitionProperties/1.0.0/schema.json"
S_PBIR = SCHEMA + "item/report/definitionProperties/2.0.0/schema.json"
S_PLATFORM = SCHEMA + "gitIntegration/platformProperties/2.0.0/schema.json"
S_VERSION = SCHEMA + "item/report/definition/versionMetadata/1.0.0/schema.json"
S_REPORT = SCHEMA + "item/report/definition/report/2.0.0/schema.json"
S_PAGES = SCHEMA + "item/report/definition/pagesMetadata/1.0.0/schema.json"
S_PAGE = SCHEMA + "item/report/definition/page/2.0.0/schema.json"
S_VISUAL = SCHEMA + "item/report/definition/visualContainer/2.0.0/schema.json"

TYPES = {"Int64.Type": "int64", "type text": "string", "type logical": "boolean", "type number": "double"}


def guid(*parts):
    return str(uuid.uuid5(NS, "|".join(parts)))


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def wjson(path, obj):
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def q(name):
    """TMDL object name: quote unless a plain identifier."""
    return name if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) else "'" + name.replace("'", "''") + "'"


# ---------------------------------------------------------------- inputs
def load_m():
    """-> (queries {name: M}, expressions [(name, M, kind)]) from the .pq files."""
    blocks = {}
    for f in sorted(SRC.glob("*.pq")):
        text = f.read_text(encoding="utf-8")
        marks = list(re.finditer(r"^// ---- Query: (\w+)(?: \((.*?)\))? ----\s*$", text, re.M))
        if marks:
            for i, m in enumerate(marks):
                end = marks[i + 1].start() if i + 1 < len(marks) else len(text)
                blocks[m.group(1)] = (m.group(2) or "Table", text[m.end():end])
        else:
            blocks[f.stem] = ("Table", text)
    queries, exprs = {}, []
    for name, (kind, body) in blocks.items():
        body = "\n".join(l.rstrip() for l in body.strip().splitlines() if not l.lstrip().startswith("//")).strip()
        if name == PARAM:
            m = re.match(r'"(?:[^"]*)"\s+meta\s+(\[.*\])$', body)
            assert m, "parameter query not in the expected form"
            exprs.append((name, f'"{REL_FOLDER}" meta {m.group(1)}', "param"))
        elif kind.startswith("Function"):
            exprs.append((name, body, "function"))
        else:
            queries[name] = body
    return queries, exprs


def parse_columns(m_code):
    cols = re.findall(r'\{"(\w+)",\s*(Int64\.Type|type text|type logical|type number)\}', m_code)
    assert cols, "no typed columns in M query"
    return [(c, TYPES[t]) for c, t in cols]


def parse_dax(text):
    """-> [(name, expression lines, formatString or None)] from measures.dax.
    A measure starts at an unindented 'Name =' line; Name has no '[' or ',' and is not VAR/RETURN."""
    out = []
    for line in text.splitlines():
        if line.lstrip().startswith("//"):
            continue
        fmt = None
        m = re.search(r"\s//\s*(.*)$", line)
        if m:
            if re.fullmatch(r"[#0+\-;%.,]+", m.group(1).strip()):
                fmt = m.group(1).strip()
            line = line[:m.start()]
        if not line.strip():
            continue
        h = re.match(r"([^\s\[,][^\[,=]*?)\s*=(?:\s+(.*))?$", line)
        if h and not line[0].isspace() and not re.match(r"(VAR|RETURN)\b", h.group(1)):
            out.append([h.group(1), [h.group(2)] if h.group(2) else [], fmt])
        else:
            out[-1][1].append(line.rstrip())
            out[-1][2] = fmt or out[-1][2]
    return [(n, b, f) for n, b, f in out]


def default_format(name):
    if name in FORMATS:
        return FORMATS[name]
    if name.endswith("%"):
        return "0.0%"
    return "0.00" if "Rate" in name else "#,0"


# ---------------------------------------------------------------- semantic model (TMDL)
def build_model(sm):
    queries, exprs = load_m()
    spec = json.loads((SRC / "report_spec.json").read_text(encoding="utf-8"))
    measures = parse_dax((SRC / "measures.dax").read_text(encoding="utf-8"))
    tables = {n: parse_columns(m) for n, m in queries.items()}
    for n in tables:
        head = (DATA / f"{n}.csv").read_text(encoding="utf-8").splitlines()[0].split(",")
        assert head == [c for c, _ in tables[n]], f"{n}: M columns differ from CSV header"
    d = sm / "definition"
    wjson(sm / "definition.pbism", {"$schema": S_PBISM, "version": "4.0", "settings": {}})
    wjson(sm / ".platform", {"$schema": S_PLATFORM, "metadata": {"type": "SemanticModel", "displayName": NAME},
                             "config": {"version": "2.0", "logicalId": guid(NAME, "sm")}})
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")

    home_is_new = HOME not in tables
    names = list(tables) + (["_Measures"] if home_is_new else [])
    model = ["model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
             "\tdiscourageImplicitMeasures", "\tsourceQueryCulture: en-US", ""]
    model += [f"ref table {q(n)}" for n in names] + [f"ref expression {q(e[0])}" for e in exprs]
    write(d / "model.tmdl", "\n".join(model) + "\n")

    ex = []
    for name, body, kind in exprs:
        lines = body.splitlines()
        if len(lines) == 1:
            ex.append(f"expression {q(name)} = {lines[0]}")
        else:
            ex.append(f"expression {q(name)} =")
            ex += ["\t\t" + l for l in lines]
        ex.append(f"\tlineageTag: {guid(NAME, 'expr', name)}")
        if kind in ("param", "function"):
            ex += ["", "\tannotation PBI_ResultType = " + ("Text" if kind == "param" else "Function")]
        ex.append("")
    write(d / "expressions.tmdl", "\n".join(ex))

    mdefs = [(n, b, f) for n, b, f in measures]
    for tname, cols in list(tables.items()) + ([("_Measures", [("Dummy", "string")])] if home_is_new else []):
        t = [f"table {q(tname)}", f"\tlineageTag: {guid(NAME, 'table', tname)}"]
        for cname, dtype in cols:
            hidden = tname.startswith("Fact") or f"{tname}.{cname}" in HIDDEN or tname == "_Measures"
            t += ["", f"\tcolumn {q(cname)}", f"\t\tdataType: {dtype}"]
            if hidden:
                t.append("\t\tisHidden")
            if dtype == "int64":
                t.append("\t\tformatString: 0")
            t += [f"\t\tlineageTag: {guid(NAME, tname, cname)}", "\t\tsummarizeBy: none"]
            if f"{tname}.{cname}" in SORT_BY:
                t.append(f"\t\tsortByColumn: {q(SORT_BY[f'{tname}.{cname}'])}")
            t.append(f"\t\tsourceColumn: {cname}")
        if tname == (HOME if not home_is_new else "_Measures"):
            for mname, body, fmt in mdefs:
                if len(body) == 1:
                    t += ["", f"\tmeasure {q(mname)} = {body[0]}"]
                else:
                    t += ["", f"\tmeasure {q(mname)} ="] + ["\t\t\t" + l for l in body]
                f = fmt or default_format(mname)
                if f:
                    t.append(f"\t\tformatString: {f}")
                t.append(f"\t\tlineageTag: {guid(NAME, 'measure', mname)}")
        m_code = queries[tname] if tname in queries else "let\n    Source = #table(type table [Dummy = text], {})\nin\n    Source"
        t += ["", f"\tpartition {q(tname)} = m", "\t\tmode: import", "\t\tsource ="]
        t += ["\t\t\t" + l for l in m_code.splitlines()]
        write(d / "tables" / f"{tname}.tmdl", "\n".join(t) + "\n")

    rel = []
    for r in spec["model"]["relationships"]:
        (t1, c1), (t2, c2) = re.findall(r"(\w+)\[(\w+)\]", r)
        (ft, fc), (dt, dc) = ((t1, c1), (t2, c2)) if t1.startswith("Fact") else ((t2, c2), (t1, c1))
        rel += [f"relationship {guid(NAME, 'rel', ft, fc, dt, dc)}", f"\tfromColumn: {q(ft)}.{q(fc)}",
                f"\ttoColumn: {q(dt)}.{q(dc)}", ""]
    write(d / "relationships.tmdl", "\n".join(rel))
    return spec, tables, [m[0] for m in measures], (HOME if not home_is_new else "_Measures")


# ---------------------------------------------------------------- report (PBIR)
def lit(v):
    return {"expr": {"Literal": {"Value": v}}}


def build_report(rp, spec, tables, measure_names, home):
    def ref(s):
        m = re.fullmatch(r"(\w+)\[(\w+)\]", s.strip())
        if m:
            assert m.group(2) in dict(tables[m.group(1)]), f"unknown column {s}"
            return ("Column", m.group(1), m.group(2))
        assert s in measure_names, f"unknown measure {s}"
        return ("Measure", home, s)

    def proj(r):
        k, t, p = r
        return {"field": {k: {"Expression": {"SourceRef": {"Entity": t}}, "Property": p}},
                "queryRef": f"{t}.{p}", "nativeQueryRef": p}

    def refs(x):
        return [ref(i) for i in (x if isinstance(x, list) else [x])] if x else []

    def vtype(t):
        t = t.lower()
        for key, vt in [("multi-row", "multiRowCard"), ("card", "card"), ("clustered column", "clusteredColumnChart"),
                        ("clustered bar", "clusteredBarChart"), ("stacked bar", "stackedBarChart"),
                        ("stacked area", "stackedAreaChart"), ("line", "lineChart"), ("donut", "donutChart"),
                        ("scatter", "scatterChart"), ("table", "tableEx"), ("matrix", "pivotTable"),
                        ("slicer", "slicer"), ("text box", "textbox"), ("image", "textbox")]:
            if key in t:
                return vt
        raise ValueError(t)

    def roles(vt, s):
        if vt in ("card", "multiRowCard"):
            return {"Values": refs(s["fields"])}
        if vt == "slicer":
            return {"Values": refs(s.get("field") or s["fields"])}
        if vt == "tableEx":
            return {"Values": refs(s.get("fields") or s.get("columns"))}
        if vt == "pivotTable":
            return {"Rows": refs(s["rows"]), "Values": refs(s["values"])}
        if vt == "scatterChart":
            return {"Category": refs(s["values"]), "X": refs(s["x"]), "Y": refs(s["y"])}
        if vt == "donutChart":
            return {"Category": refs(s["legend"]), "Y": refs(s["values"])}
        cat = s.get("axis") or next(s[k] for k in ("x", "y") if isinstance(s.get(k), str))
        val = s.get("values") or next(s[k] for k in ("x", "y") if isinstance(s.get(k), list))
        return {"Category": refs(cat), "Y": refs(val), "Series": refs(s.get("legend")), "Tooltips": refs(s.get("tooltip"))}

    # normalise spec visuals: "slicers" expands to Year + Region, a card subtitle becomes a second small card
    pages = []
    for page in spec["pages"]:
        vis = []
        for s in page["visuals"]:
            if s["type"] == "slicers":
                vis += [{"type": "slicer", "field": "DimYear[Year]"}, {"type": "slicer", "field": "DimCountry[Region]"}]
            else:
                vis.append(s)
        pages.append((page, vis))

    wjson(rp / "definition.pbir", {"$schema": S_PBIR, "version": "4.0",
                                   "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    wjson(rp / ".platform", {"$schema": S_PLATFORM, "metadata": {"type": "Report", "displayName": NAME},
                             "config": {"version": "2.0", "logicalId": guid(NAME, "report")}})
    theme = json.loads((SRC / "theme.json").read_text(encoding="utf-8"))
    tfile = f"{NAME}Theme.json"
    (rp / "StaticResources" / "RegisteredResources").mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SRC / "theme.json", rp / "StaticResources" / "RegisteredResources" / tfile)
    d = rp / "definition"
    wjson(d / "version.json", {"$schema": S_VERSION, "version": "2.0.0"})
    wjson(d / "report.json", {
        "$schema": S_REPORT,
        "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": "5.59", "type": "SharedResources"},
                            "customTheme": {"name": tfile, "reportVersionAtImport": "5.59", "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources",
                              "items": [{"name": tfile, "path": tfile, "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "useEnhancedTooltips": True}})

    order = []
    for pi, (page, vis) in enumerate(pages):
        pid = guid(NAME, "page", page["name"]).replace("-", "")[:20]
        order.append(pid)
        tooltip = page.get("pageType") == "tooltip"
        pj = {"$schema": S_PAGE, "name": pid, "displayName": page["name"], "displayOption": "FitToPage",
              "height": 240 if tooltip else 720, "width": 320 if tooltip else 1280}
        if tooltip:
            pj.update({"type": "Tooltip", "visibility": "HiddenInViewMode"})
        wjson(d / "pages" / pid / "page.json", pj)
        rects = list(LAYOUT[page["name"]])
        items = []  # (visual-json-body, rect)

        def textbox(text, size, bold=False):
            run = {"value": text, "textStyle": {"fontSize": f"{size}pt"}}
            if bold:
                run["textStyle"]["fontWeight"] = "bold"
            return {"visualType": "textbox", "drillFilterOtherVisuals": True,
                    "objects": {"general": [{"properties": {"paragraphs": [{"textRuns": [run]}]}}]}}

        if not tooltip:
            items.append((textbox(f"{spec['report']} - {page['name']}", 18, True), (16, 8, 1248, 40)))
        for s in vis:
            vt = vtype(s["type"])
            rect = rects.pop(0)
            if vt == "textbox":
                items.append((textbox(s.get("text") or s.get("note"), 12), rect))
                continue
            rl = roles(vt, s)
            body = {"visualType": vt, "drillFilterOtherVisuals": True,
                    "query": {"queryState": {r: {"projections": [proj(x) for x in v]} for r, v in rl.items() if v}}}
            objs, vc = {}, {}
            if s.get("dataLabels"):
                objs["labels"] = [{"properties": {"show": lit("true")}}]
            if vt == "slicer" and "dropdown" in s["type"]:
                objs["data"] = [{"properties": {"mode": lit("'Dropdown'")}}]
            flat = [x for v in rl.values() for x in v]
            sort_txt = s.get("sort")
            sort = None
            if sort_txt:
                m = re.fullmatch(r"(.*?)\s+(desc|descending|asc|ascending)", sort_txt)
                if m and m.group(1) in [x[2] for x in flat]:
                    sort = (next(x for x in flat if x[2] == m.group(1)), m.group(2)[:4] == "desc")
            if sort is None and vt in ("clusteredBarChart", "stackedBarChart") and rl.get("Y"):
                sort = (rl["Y"][0], True)  # stand-in for the spec's Top N filter, which is not generated
            if sort:
                body["query"]["sortDefinition"] = {"sort": [{"field": proj(sort[0])["field"],
                                                             "direction": "Descending" if sort[1] else "Ascending"}]}
            if vt in ("clusteredColumnChart", "clusteredBarChart", "stackedBarChart", "lineChart", "stackedAreaChart",
                      "donutChart", "scatterChart", "tableEx", "pivotTable"):
                vals = [x[2] for x in (rl.get("Y") or rl.get("Values"))]
                cat = [x[2] for x in (rl.get("Category") or rl.get("Rows") or [])]
                title = ", ".join(vals) + (" by " + cat[0] if cat and vt not in ("scatterChart",) else "")
                vc["title"] = [{"properties": {"show": lit("true"), "text": lit("'" + title.replace("'", "''") + "'")}}]
            if objs:
                body["objects"] = objs
            if vc:
                body["visualContainerObjects"] = vc
            sub = s.get("subtitle") if vt == "card" else None
            if sub:
                x, y, w, h = rect
                mh = int(h * 0.64)
                items.append((body, (x, y, w, mh)))
                sb = {"visualType": "card", "drillFilterOtherVisuals": True,
                      "query": {"queryState": {"Values": {"projections": [proj(ref(sub))]}}}}
                items.append((sb, (x, y + mh, w, h - mh)))
            else:
                items.append((body, rect))
        assert not rects, f"{page['name']}: layout has {len(rects)} unused rectangles"
        for vi, (body, (x, y, w, h)) in enumerate(items):
            vid = guid(NAME, "visual", page["name"], str(vi)).replace("-", "")[:20]
            wjson(d / "pages" / pid / "visuals" / vid / "visual.json", {
                "$schema": S_VISUAL, "name": vid,
                "position": {"x": x, "y": y, "z": vi, "height": h, "width": w, "tabOrder": vi},
                "visual": body})
    wjson(d / "pages" / "pages.json", {"$schema": S_PAGES, "pageOrder": order, "activePageName": order[0]})


# ---------------------------------------------------------------- package
def main():
    for p in (OUT / f"{NAME}.SemanticModel", OUT / f"{NAME}.Report"):
        shutil.rmtree(p, ignore_errors=True)
    for f in (OUT / f"{NAME}.pbip", OUT / f"{NAME}-pbip.zip"):
        f.unlink(missing_ok=True)
    spec, tables, mnames, home = build_model(OUT / f"{NAME}.SemanticModel")
    build_report(OUT / f"{NAME}.Report", spec, tables, mnames, home)
    wjson(OUT / f"{NAME}.pbip", {"$schema": S_PBIP, "version": "1.0",
                                 "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                 "settings": {"enableAutoRecovery": True}})
    write(OUT / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    files = [p for p in OUT.rglob("*") if p.is_file() and p.suffix != ".zip"]
    pairs = [(p, p.relative_to(ROOT).as_posix()) for p in files] + \
            [(DATA / f"{t}.csv", f"data/processed/{t}.csv") for t in tables] + [(ROOT / "README.md", "README.md")]
    with zipfile.ZipFile(OUT / f"{NAME}-pbip.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for p, arc in sorted(pairs, key=lambda x: x[1]):
            z.writestr(zipfile.ZipInfo(arc, (2026, 1, 1, 0, 0, 0)), p.read_bytes(), zipfile.ZIP_DEFLATED)
    print(f"built {OUT / (NAME + '.pbip')}: {len(tables)} tables, {len(mnames)} measures, {len(files)} files + zip")


if __name__ == "__main__":
    main()
