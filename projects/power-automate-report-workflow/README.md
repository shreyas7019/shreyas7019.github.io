# Power Automate: weekly KPI report and exception approvals

Three cloud flows that send a weekly order KPI email, route every flagged order to an approver with escalation, and take report requests through a Microsoft Form into a SharePoint list. The business rules live in an Excel Office Script, and a Python script that mirrors the same rules checks them.

Tools: Power Automate, Excel Online and Office Scripts (TypeScript), SharePoint lists, Microsoft Forms, Approvals, Outlook, Teams, Python, Node.

## The question

Can a weekly operations report run end to end with standard Microsoft 365 tools?

1. KPIs are computed from an Excel table and sent out without anyone opening the workbook.
2. Every flagged exception gets a named approver and escalates when nobody answers.
3. Report requests arrive through a form and land in a tracked list, and bad input is rejected.

## Data

Order records generated for this project (data/raw/orders_sample.csv): 240 orders across four regions, also as an Excel workbook with a table named `Orders`, plus 12 form responses (`data/raw/forms_responses.json`).

## Approach

| Flow | Trigger | What it does |
|---|---|---|
| 1. Weekly KPI report | Recurrence, Monday 07:00 Eastern | Runs the `ComputeKpis` Office Script, builds HTML tables, emails a summary (High importance when there are high-severity exceptions), posts to Teams, and logs each exception to the `KPI Exceptions` list unless an open item for that order exists. Emails the owner if the script fails. |
| 2. Exception approval | New item in `KPI Exceptions` | High severity: regional manager, 48 h, then the operations director, 48 h, then `Expired`. Medium: team lead, 72 h, then the regional manager, 72 h, then `Expired`. Writes the outcome back to the item and emails ops. |
| 3. Forms intake | New Forms response | Trims fields, checks the title is not blank and the order ID is empty or looks like `SO-12345`. Valid: creates a `Report Requests` item with a due date (High 2 days, Normal 5, Low 10) and confirms to the requester. Invalid: emails the requester what to fix. |

Business rules, written once in `ComputeKpis.ts` and once in `kpi_sim.py`:

- **LATE**: more than 2 days past the promised date (shipped late, or still open on the report date).
- **HIGH_DISCOUNT**: discount above 20%.
- **MISSING_DATA**: blank customer or region, or amount <= 0.
- **High severity**: amount >= 10,000 or more than 7 days late; otherwise Medium.

Tests: `src/test_kpi_sim.py` covers the grace-day and discount boundaries, severity, KPI arithmetic, escalation timing and intake validation. `src/check_office_script.mjs` runs the Office Script in Node against the CSV and asserts its output equals the Python output. `src/test_packages.py` checks every package zip.

## Results

Report date 2026-11-30, from `data/processed/`:

- 240 orders, revenue $894,017, 219 shipped, **84.0% on time**, average lead time 6.12 days, 21 open (3 overdue).
- **78 exceptions, 14 high severity.** Flags: 55 HIGH_DISCOUNT, 24 LATE, 6 MISSING_DATA (an order can carry more than one).
- On time by region: North 87.0%, South 84.2%, West 83.0%, East 80.0%. Exceptions: North 21, West 21, South 19, East 17.
- Forms intake: 10 of 12 responses accepted, 2 rejected (blank title, malformed order ID `SO-99`).
- The Office Script and the Python code produce identical output on all 240 rows.

## Run it

```bash
cd projects/power-automate-report-workflow
pip install matplotlib openpyxl pytest
python3 src/make_sample_data.py      # xlsx/csv/json -> data/raw/
python3 src/kpi_sim.py               # KPIs, exceptions, intake -> data/processed/
python3 src/build_packages.py        # importable zips -> package/
python3 -m pytest -q src             # logic + package layout tests
node src/check_office_script.mjs     # Office Script vs Python (Node >= 22.13)
python3 src/render_visuals.py        # PNGs -> images/
```

### Import the flows

`package/` holds three single-flow legacy packages (My flows > Import > Import Package (Legacy)) and `PowerAutomateKpiReport_1_0_0_0.zip`, one unmanaged solution with all three flows (Solutions > Import solution). On import, map one connection per connector:

| Connector | Used by |
|---|---|
| SharePoint | flows 1, 2, 3 |
| Excel Online (Business) | flow 1 |
| Office 365 Outlook | flows 1, 2, 3 |
| Microsoft Teams | flow 1 |
| Approvals | flow 2 |
| Microsoft Forms | flow 3 |

Then fill in the `<placeholder>` values (site URL, list IDs, file and script IDs, team and channel IDs, form and question IDs) and the example `@contoso.example` addresses.

### Set up the workbook, lists and form

1. Upload the workbook in `data/raw/` to a SharePoint library. It contains the `Orders` table.
2. In Excel for the web, add `src/office-scripts/ComputeKpis.ts` as a script named `ComputeKpis`. Run it with `reportDate` `2026-11-30`; the `kpis` it returns match `data/processed/summary.json`.
3. Create SharePoint lists. `KPI Exceptions`: Title, OrderID, Region, Severity, Reasons, Outcome, Status (Pending/Closed/Expired), ReportDate as single-line text; Amount and DaysLate as numbers. `Report Requests`: Title; Category, Priority, Status as choices; RelatedOrder and RequestedBy as single-line text; Submitted and DueDate as dates; Details as multiple lines.
4. Create a Form with Title (text), Category (Data correction, New report request, Access request, Bug in summary), Priority (Low, Normal, High), Order ID (optional text) and Details (long text).
5. On each approval action in flow 2, open Settings > Timeout and set `PT48H` or `PT72H`. The escalation actions use Configure run after > "has timed out".
6. Run flow 1 manually, check the email, the Teams post and the `KPI Exceptions` items, then submit the form once with a blank title and once with a valid request.

## File map

```
src/make_sample_data.py           builds the order workbook, CSV and form responses (seeded)
src/kpi_sim.py                    logic check that mirrors the Office Script: KPIs, exceptions, escalation, intake
src/test_kpi_sim.py               pytest unit tests
src/office-scripts/ComputeKpis.ts Office Script called by flow 1
src/check_office_script.mjs       runs the Office Script in Node and compares with Python
src/flows/                        the three flow definitions (JSON)
src/build_packages.py             builds the package zips
src/test_packages.py              validates every package zip
src/render_visuals.py             renders flow diagrams, charts, email image, cover
data/raw/                         orders (xlsx, csv) and form responses (json)
data/processed/                   summary.json, exceptions.csv, region_kpis.csv, weekly_on_time.csv, intake_items.csv
package/                          3 legacy package zips + 1 unmanaged solution zip
images/                           cover, flow diagrams, summary email, KPI charts
```
