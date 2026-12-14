"""Generate SYNTHETIC sample data (seeded, reproducible).

Writes:
  data/raw/orders_sample.xlsx   - workbook with an Excel table named "Orders" (the flow's input)
  data/raw/orders_sample.csv    - same rows as CSV (read by the Python simulator)
  data/raw/forms_responses.json - sample Microsoft Forms responses for the intake flow
None of this is real business data.
"""
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path

from openpyxl import Workbook
from openpyxl.worksheet.table import Table, TableStyleInfo

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
REPORT_DATE = date(2026, 11, 30)
REGIONS = {"North": 0.88, "South": 0.80, "East": 0.70, "West": 0.84}  # chance an order ships on time
COLUMNS = ["OrderID", "Region", "Customer", "OrderDate", "PromisedDate", "ShippedDate", "Amount", "DiscountPct"]


def make_orders(n=240, seed=7):
    rng = random.Random(seed)
    rows = []
    for i in range(n):
        region = rng.choice(list(REGIONS))
        order = REPORT_DATE - timedelta(days=rng.randint(3, 60))
        promised = order + timedelta(days=rng.randint(3, 10))
        if rng.random() < REGIONS[region]:
            shipped = promised - timedelta(days=rng.randint(0, 2))
        else:
            shipped = promised + timedelta(days=rng.choice([1, 2, 3, 4, 6, 9, 12]))
        if shipped >= REPORT_DATE:
            shipped = None  # still open on the report date
        amount = round(rng.lognormvariate(8.0, 0.7), 2)
        discount = rng.choice([0, 0, 0, 0.05, 0.1, 0.1, 0.15, 0.2, 0.25, 0.3]) if rng.random() < 0.9 else 0.35
        customer = f"Customer {rng.randint(100, 160)}"
        if rng.random() < 0.02:  # a few rows with missing data, so the MISSING_DATA rule has something to catch
            customer = ""
        rows.append([f"SO-{10001 + i}", region, customer, order, promised, shipped, amount, discount])
    return rows


def make_forms(seed=11):
    rng = random.Random(seed)
    cats = ["Data correction", "New report request", "Access request", "Bug in summary"]
    out = []
    for i in range(12):
        r = {
            "responder": f"user{i:02d}@contoso.example",
            "submitDate": f"2026-11-{rng.randint(20, 29)}T{rng.randint(8, 17):02d}:15:00Z",
            "title": f"Sample request {i + 1}",
            "category": rng.choice(cats),
            "priority": rng.choice(["Low", "Normal", "High"]),
            "orderId": rng.choice(["", f"SO-{rng.randint(10001, 10240)}"]),
            "details": "Synthetic sample text.",
        }
        if i == 4:
            r["title"] = ""  # invalid on purpose: intake must reject it
        if i == 9:
            r["orderId"] = "SO-99"  # invalid format on purpose
        out.append(r)
    return out


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    rows = make_orders()
    wb = Workbook()
    ws = wb.active
    ws.title = "Orders"
    ws.append(COLUMNS)
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=2, min_col=4, max_col=6):
        for c in row:
            c.number_format = "yyyy-mm-dd"
    tab = Table(displayName="Orders", ref=f"A1:H{len(rows) + 1}")
    tab.tableStyleInfo = TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)
    ws.add_table(tab)
    wb.save(RAW / "orders_sample.xlsx")
    with open(RAW / "orders_sample.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLUMNS)
        for r in rows:
            w.writerow([x.isoformat() if isinstance(x, date) else ("" if x is None else x) for x in r])
    (RAW / "forms_responses.json").write_text(json.dumps(make_forms(), indent=2))
    print(f"wrote {len(rows)} synthetic orders and 12 synthetic form responses to {RAW}")


if __name__ == "__main__":
    main()
