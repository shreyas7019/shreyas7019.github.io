"""Build importable packages from src/flows/*.json (reproducible: fixed GUIDs and zip timestamps).

Outputs in package/:
  <flow>_legacy_package.zip      one per flow, the layout of Power Automate "Export > Package (.zip)":
                                 manifest.json + Microsoft.Flow/flows/<id>/{definition,apisMap,connectionsMap}.json
  PowerAutomateKpiReport_1_0_0_0.zip
                                 one unmanaged solution: [Content_Types].xml, solution.xml,
                                 customizations.xml (Workflows + connectionreferences), Workflows/<Name>-<GUID>.json
Generated to the documented formats (fields a real export carries are filled in).
"""
import io
import json
import re
import uuid
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

ROOT = Path(__file__).resolve().parents[1]
FLOWS = ROOT / "src" / "flows"
OUT = ROOT / "package"
NS = uuid.UUID("6f1c9a52-3d4e-4b8a-9a71-2c5e0b7d8f10")  # fixed namespace, so GUIDs are stable across builds
SOLUTION = "PowerAutomateKpiReport"
PREFIX = "pf"
CONNECTORS = {
    "shared_sharepointonline": "SharePoint",
    "shared_excelonlinebusiness": "Excel Online (Business)",
    "shared_office365": "Office 365 Outlook",
    "shared_teams": "Microsoft Teams",
    "shared_approvals": "Approvals",
    "shared_microsoftforms": "Microsoft Forms",
}
ZIP_TIME = (2026, 12, 1, 0, 0, 0)


def gid(*parts):
    return str(uuid.uuid5(NS, "/".join(parts)))


def api_id(name):
    return f"/providers/Microsoft.PowerApps/apis/{name}"


def icon(name):
    return f"https://connectoricons-prod.azureedge.net/releases/v1.0/{name}/icon.png"


def load_flows():
    return [(p.stem, json.loads(p.read_text())["properties"]) for p in sorted(FLOWS.glob("*.json"))]


def write_zip(path, files):
    """files: {arcname: str}. Fixed timestamps and order -> byte-identical rebuilds."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, ZIP_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, files[name])
    path.write_bytes(buf.getvalue())


def dumps(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False)


# ---------- legacy package (.zip) ----------
def legacy_package(stem, props):
    flow_guid, flow_res = gid(stem, "flow"), gid(stem, "flowres")
    apis, conns, resources = {}, {}, {}
    for name in props["connectionReferences"]:
        a_res, c_res = gid(stem, name, "api"), gid(stem, name, "conn")
        apis[name], conns[name] = a_res, c_res
        resources[a_res] = {"id": api_id(name), "name": name, "type": "Microsoft.PowerApps/apis",
                            "suggestedCreationType": "Existing", "details": {"displayName": CONNECTORS[name], "description": CONNECTORS[name],
                                        "iconUri": icon(name)},
                            "configurableBy": "System", "hierarchy": "Child", "dependsOn": []}
        resources[c_res] = {"type": "Microsoft.PowerApps/apis/connections", "suggestedCreationType": "Existing",
                            "creationType": "Existing, New, Update",
                            "details": {"displayName": f"{CONNECTORS[name]} connection", "iconUri": icon(name)},
                            "configurableBy": "User", "hierarchy": "Child", "dependsOn": [a_res]}
    resources[flow_res] = {"id": f"/providers/Microsoft.Flow/flows/{flow_guid}", "name": flow_guid,
                           "type": "Microsoft.Flow/flows", "suggestedCreationType": "New",
                           "creationType": "Existing, New, Update", "details": {"displayName": props["displayName"]},
                           "configurableBy": "User", "hierarchy": "Root",
                           "dependsOn": list(apis.values()) + list(conns.values())}
    manifest = {"schema": "1.0", "details": {"displayName": props["displayName"],
                                             "description": "Weekly KPI report, exception approval and Forms intake (synthetic sample project)",
                                             "createdTime": "2026-12-01T00:00:00.0000000Z",
                                             "packageTelemetryId": gid(stem, "telemetry"),
                                             "creator": "Portfolio", "sourceEnvironment": ""},
                "resources": resources}
    definition = {"name": flow_guid, "id": f"/providers/Microsoft.Flow/flows/{flow_guid}",
                  "type": "Microsoft.Flow/flows",
                  "properties": {"apiId": "/providers/Microsoft.PowerApps/apis/shared_logicflows",
                                 "displayName": props["displayName"], "definition": props["definition"],
                                 "connectionReferences": {n: {"connectionName": f"<{n}-connection>", "source": "Invoker",
                                                              "id": api_id(n), "tier": "NotSpecified",
                                                              "apiName": n.removeprefix("shared_")}
                                                          for n in props["connectionReferences"]},
                                 "flowFailureAlertSubscribed": False, "isManaged": False,
                                 "state": "Stopped", "templateName": ""}}
    base = f"Microsoft.Flow/flows/{flow_res}/"
    return {"manifest.json": dumps(manifest), base + "definition.json": dumps(definition),
            base + "apisMap.json": dumps(apis), base + "connectionsMap.json": dumps(conns)}


# ---------- unmanaged solution ----------
def conn_ref_name(api):
    return f"{PREFIX}_{api.replace('_', '')}_{gid(SOLUTION, api)[:5]}"


def solution_package(flows):
    files, workflows_xml, roots = {}, [], []
    used = sorted({n for _, p in flows for n in p["connectionReferences"]})
    for stem, props in flows:
        wf = gid(stem, "workflow")
        file = f"Workflows/{re.sub(r'[^A-Za-z0-9]', '', props['displayName'])}-{wf.upper()}.json"
        files[file] = dumps({"properties": {
            "connectionReferences": {n: {"runtimeSource": "embedded",
                                         "connection": {"connectionReferenceLogicalName": conn_ref_name(n)},
                                         "api": {"name": n}} for n in props["connectionReferences"]},
            "definition": props["definition"], "templateName": ""}, "schemaVersion": "1.0.0.0"})
        roots.append(f'      <RootComponent type="29" id="{{{wf}}}" behavior="0" />')
        workflows_xml.append(f"""    <Workflow WorkflowId="{{{wf}}}" Name={quoteattr(props['displayName'])}>
      <JsonFileName>/{file}</JsonFileName>
      <Type>1</Type><Subprocess>0</Subprocess><Category>5</Category><Mode>0</Mode><Scope>4</Scope>
      <OnDemand>0</OnDemand><TriggerOnCreate>0</TriggerOnCreate><TriggerOnDelete>0</TriggerOnDelete>
      <AsyncAutodelete>0</AsyncAutodelete><SyncWorkflowLogOnFailure>0</SyncWorkflowLogOnFailure>
      <StateCode>0</StateCode><StatusCode>1</StatusCode><RunAs>1</RunAs><IsTransacted>1</IsTransacted>
      <IntroducedVersion>1.0.0.0</IntroducedVersion><IsCustomizable>1</IsCustomizable>
      <BusinessProcessType>0</BusinessProcessType><IsCustomProcessingStepAllowedForOtherPublishers>1</IsCustomProcessingStepAllowedForOtherPublishers>
      <PrimaryEntity>none</PrimaryEntity>
      <LocalizedNames><LocalizedName languagecode="1033" description={quoteattr(props['displayName'])} /></LocalizedNames>
    </Workflow>""")
    roots += [f'      <RootComponent type="372" schemaName="{conn_ref_name(n)}" behavior="0" />' for n in used]
    conn_xml = "\n".join(f"""    <connectionreference connectionreferencelogicalname="{conn_ref_name(n)}">
      <connectionreferencedisplayname>{escape(CONNECTORS[n])}</connectionreferencedisplayname>
      <connectorid>{api_id(n)}</connectorid>
      <description>{escape(CONNECTORS[n])} connection used by the KPI report flows</description>
      <iscustomizable>1</iscustomizable><statecode>0</statecode><statuscode>1</statuscode>
    </connectionreference>""" for n in used)
    xsi = 'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"'
    files["[Content_Types].xml"] = ('<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                                    '<Default Extension="xml" ContentType="application/octet-stream" />'
                                    '<Default Extension="json" ContentType="application/octet-stream" /></Types>')
    files["solution.xml"] = f"""<?xml version="1.0" encoding="utf-8"?>
<ImportExportXml version="9.2.24023.207" SolutionPackageVersion="9.2" languagecode="1033" generatedBy="CrmLive" {xsi}>
  <SolutionManifest>
    <UniqueName>{SOLUTION}</UniqueName>
    <LocalizedNames><LocalizedName description="Power Automate KPI report workflow" languagecode="1033" /></LocalizedNames>
    <Descriptions><Description description="Weekly KPI report, exception approval, Forms intake. Synthetic sample project." languagecode="1033" /></Descriptions>
    <Version>1.0.0.0</Version>
    <Managed>0</Managed>
    <Publisher>
      <UniqueName>portfolio</UniqueName>
      <LocalizedNames><LocalizedName description="Portfolio" languagecode="1033" /></LocalizedNames>
      <Descriptions><Description description="Portfolio publisher" languagecode="1033" /></Descriptions>
      <EMailAddress xsi:nil="true"></EMailAddress>
      <SupportingWebsiteUrl>https://shreyas7019.github.io/</SupportingWebsiteUrl>
      <CustomizationPrefix>{PREFIX}</CustomizationPrefix>
      <CustomizationOptionValuePrefix>10000</CustomizationOptionValuePrefix>
      <Addresses>
        <Address><AddressNumber>1</AddressNumber><AddressTypeCode>1</AddressTypeCode></Address>
        <Address><AddressNumber>2</AddressNumber><AddressTypeCode>1</AddressTypeCode></Address>
      </Addresses>
    </Publisher>
    <RootComponents>
{chr(10).join(roots)}
    </RootComponents>
    <MissingDependencies />
  </SolutionManifest>
</ImportExportXml>
"""
    files["customizations.xml"] = f"""<?xml version="1.0" encoding="utf-8"?>
<ImportExportXml OrganizationVersion="9.2.24023.207" OrganizationSchemaType="Standard" {xsi}>
  <Entities />
  <Roles />
  <Workflows>
{chr(10).join(workflows_xml)}
  </Workflows>
  <FieldSecurityProfiles />
  <Templates />
  <EntityMaps />
  <EntityRelationships />
  <OrganizationSettings />
  <optionsets />
  <CustomControls />
  <EntityDataProviders />
  <connectionreferences>
{conn_xml}
  </connectionreferences>
  <Languages><Language>1033</Language></Languages>
</ImportExportXml>
"""
    return files


def build(out=OUT):
    out.mkdir(parents=True, exist_ok=True)
    flows = load_flows()
    paths = []
    for stem, props in flows:
        paths.append(out / f"{stem}_legacy_package.zip")
        write_zip(paths[-1], legacy_package(stem, props))
    paths.append(out / f"{SOLUTION}_1_0_0_0.zip")
    write_zip(paths[-1], solution_package(flows))
    return paths


if __name__ == "__main__":
    for p in build():
        print(f"{p.relative_to(ROOT)}: {p.stat().st_size // 1024 + 1} KB")
