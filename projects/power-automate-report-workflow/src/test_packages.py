import json
import re
import zipfile
import xml.etree.ElementTree as ET

import build_packages as bp

GUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"


def parse_all(z):
    """Every .json and .xml entry must parse."""
    for n in z.namelist():
        data = z.read(n)
        if n.endswith(".json"):
            json.loads(data)
        elif n.endswith(".xml"):
            ET.fromstring(data)


def test_legacy_packages(tmp_path):
    paths = bp.build(tmp_path)
    flows = dict(bp.load_flows())
    for p in paths[:-1]:
        with zipfile.ZipFile(p) as z:
            parse_all(z)
            names = z.namelist()
            assert "manifest.json" in names
            flow_dirs = {m.group(1) for n in names if (m := re.fullmatch(rf"Microsoft\.Flow/flows/({GUID})/[^/]+", n))}
            assert len(flow_dirs) == 1
            d = flow_dirs.pop()
            assert {f"Microsoft.Flow/flows/{d}/{f}" for f in ("definition.json", "apisMap.json", "connectionsMap.json")} <= set(names)
            manifest = json.loads(z.read("manifest.json"))
            assert manifest["resources"][d]["type"] == "Microsoft.Flow/flows"
            defn = json.loads(z.read(f"Microsoft.Flow/flows/{d}/definition.json"))
            src = flows[p.name.replace("_legacy_package.zip", "")]
            assert defn["properties"]["definition"] == src["definition"]
            apis = json.loads(z.read(f"Microsoft.Flow/flows/{d}/apisMap.json"))
            conns = json.loads(z.read(f"Microsoft.Flow/flows/{d}/connectionsMap.json"))
            assert set(apis) == set(conns) == set(src["connectionReferences"])
            for k in apis:  # every mapped resource is declared in the manifest
                assert apis[k] in manifest["resources"] and conns[k] in manifest["resources"]


def test_solution(tmp_path):
    p = bp.build(tmp_path)[-1]
    with zipfile.ZipFile(p) as z:
        parse_all(z)
        names = set(z.namelist())
        assert {"[Content_Types].xml", "solution.xml", "customizations.xml"} <= names
        wf_files = {n for n in names if re.fullmatch(rf"Workflows/[A-Za-z0-9]+-{GUID.upper().replace('a-f', 'A-F')}\.json", n)}
        assert len(wf_files) == 3
        cust = ET.fromstring(z.read("customizations.xml"))
        assert {w.find("JsonFileName").text.lstrip("/") for w in cust.iter("Workflow")} == wf_files
        refs = {r.get("connectionreferencelogicalname") for r in cust.iter("connectionreference")}
        assert len(refs) == 6  # SharePoint, Excel, Outlook, Teams, Approvals, Forms
        for f in wf_files:
            cr = json.loads(z.read(f))["properties"]["connectionReferences"]
            assert {v["connection"]["connectionReferenceLogicalName"] for v in cr.values()} <= refs
        sol = ET.fromstring(z.read("solution.xml"))
        assert sol.find("SolutionManifest/Managed").text == "0"
        roots = sol.findall("SolutionManifest/RootComponents/RootComponent")
        assert sum(r.get("type") == "29" for r in roots) == 3
        assert {r.get("schemaName") for r in roots if r.get("type") == "372"} == refs
        assert all(c.find("connectorid").text.startswith("/providers/Microsoft.PowerApps/apis/shared_") for c in cust.iter("connectionreference"))


def test_committed_packages_are_reproducible(tmp_path):
    for p in bp.build(tmp_path):
        assert (bp.OUT / p.name).read_bytes() == p.read_bytes()
