"""Python simulator of the three flows' business logic.

Mirrors src/office-scripts/ComputeKpis.ts (KPIs + exceptions), the routing rules in
flows/2-exception-approval.json and the validation/mapping in flows/3-forms-intake.json,
so the logic can be tested here without a Microsoft 365 tenant.
Input is SYNTHETIC sample data from make_sample_data.py.
"""
import csv
import json
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT_DATE = date(2026, 11, 30)

# Same constants as ComputeKpis.ts and the approval flow. Change both together.
LATE_GRACE_DAYS = 2
DISCOUNT_LIMIT = 0.20
HIGH_AMOUNT = 10000
HIGH_LATE_DAYS = 7
ESCALATION = {  # severity -> [(hours waiting before this stage, approver)]
    "High": [(0, "Regional manager"), (48, "Operations director"), (96, "Expired")],
    "Medium": [(0, "Team lead"), (72, "Regional manager"), (144, "Expired")],
}
CATEGORIES = {"Data correction", "New report request", "Access request", "Bug in summary"}
DUE_DAYS = {"High": 2, "Normal": 5, "Low": 10}


def load_orders(path):
    rows = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            rows.append({
                "OrderID": r["OrderID"], "Region": r["Region"], "Customer": r["Customer"],
                "OrderDate": date.fromisoformat(r["OrderDate"]),
                "PromisedDate": date.fromisoformat(r["PromisedDate"]),
                "ShippedDate": date.fromisoformat(r["ShippedDate"]) if r["ShippedDate"] else None,
                "Amount": float(r["Amount"]), "DiscountPct": float(r["DiscountPct"]),
            })
    return rows


def days_late(o, report_date=REPORT_DATE):
    end = o["ShippedDate"] or report_date
    return max(0, (end - o["PromisedDate"]).days)


def find_exceptions(orders, report_date=REPORT_DATE):
    out = []
    for o in orders:
        late = days_late(o, report_date)
        reasons = []
        if late > LATE_GRACE_DAYS:
            reasons.append("LATE")
        if o["DiscountPct"] > DISCOUNT_LIMIT:
            reasons.append("HIGH_DISCOUNT")
        if not o["Customer"] or not o["Region"] or o["Amount"] <= 0:
            reasons.append("MISSING_DATA")
        if reasons:
            high = o["Amount"] >= HIGH_AMOUNT or late > HIGH_LATE_DAYS
            out.append({"OrderID": o["OrderID"], "Region": o["Region"], "Amount": o["Amount"],
                        "DaysLate": late, "Reasons": "|".join(reasons),
                        "Severity": "High" if high else "Medium"})
    return out


def _kpis(orders, report_date):
    shipped = [o for o in orders if o["ShippedDate"]]
    on_time = sum(o["ShippedDate"] <= o["PromisedDate"] for o in shipped)
    lead = [(o["ShippedDate"] - o["OrderDate"]).days for o in shipped]
    return {
        "orders": len(orders),
        "revenue": round(sum(o["Amount"] for o in orders), 2),
        "shipped": len(shipped),
        "on_time_pct": round(100 * on_time / len(shipped), 1) if shipped else None,
        "avg_lead_days": round(sum(lead) / len(lead), 2) if lead else None,
        "open_backlog": len(orders) - len(shipped),
        "open_overdue": sum(1 for o in orders if not o["ShippedDate"] and o["PromisedDate"] < report_date),
    }


def compute(orders, report_date=REPORT_DATE):
    """Same shape as the Office Script's return value."""
    exc = find_exceptions(orders, report_date)
    regions = defaultdict(list)
    for o in orders:
        regions[o["Region"]].append(o)
    by_region = []
    for r in sorted(regions):
        k = _kpis(regions[r], report_date)
        k["exceptions"] = sum(e["Region"] == r for e in exc)
        by_region.append({"region": r, **k})
    total = _kpis(orders, report_date)
    total["exceptions"] = len(exc)
    total["high_severity"] = sum(e["Severity"] == "High" for e in exc)
    return {"reportDate": report_date.isoformat(), "kpis": total, "byRegion": by_region, "exceptions": exc}


def weekly(orders):
    """On-time % by ISO week of the promised date (chart input; not part of the flow)."""
    weeks = defaultdict(list)
    for o in orders:
        if o["ShippedDate"]:
            monday = o["PromisedDate"] - timedelta(days=o["PromisedDate"].weekday())
            weeks[monday].append(o["ShippedDate"] <= o["PromisedDate"])
    return [{"week": w.isoformat(), "shipped": len(v), "on_time_pct": round(100 * sum(v) / len(v), 1)}
            for w, v in sorted(weeks.items())]


def approver_at(severity, hours_waiting):
    """Who holds the approval after `hours_waiting` hours with no response (flow 2)."""
    stage = None
    for start, who in ESCALATION[severity]:
        if hours_waiting >= start:
            stage = who
    return stage


def intake(resp):
    """Validate one Forms response and map it to a SharePoint list item (flow 3).
    Returns (item, errors); item is None when errors is non-empty."""
    errors = []
    title = (resp.get("title") or "").strip()
    if not title:
        errors.append("Title is required")
    if resp.get("category") not in CATEGORIES:
        errors.append("Unknown category")
    if resp.get("priority") not in DUE_DAYS:
        errors.append("Unknown priority")
    oid = (resp.get("orderId") or "").strip()
    if oid and not re.fullmatch(r"SO-[1-9]\d{4}", oid):  # same test as the flow expression
        errors.append("Order ID must look like SO-12345")
    if errors:
        return None, errors
    submitted = date.fromisoformat(resp["submitDate"][:10])
    return {
        "Title": title[:255], "Category": resp["category"], "Priority": resp["priority"],
        "RelatedOrder": oid, "RequestedBy": resp["responder"], "Submitted": submitted.isoformat(),
        "DueDate": (submitted + timedelta(days=DUE_DAYS[resp["priority"]])).isoformat(), "Status": "New",
    }, []


def _write_csv(path, rows):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main():
    out = ROOT / "data" / "processed"
    out.mkdir(parents=True, exist_ok=True)
    orders = load_orders(ROOT / "data" / "raw" / "orders_sample.csv")
    res = compute(orders)
    (out / "summary.json").write_text(json.dumps(res, indent=2))
    _write_csv(out / "exceptions.csv", res["exceptions"])
    _write_csv(out / "region_kpis.csv", res["byRegion"])
    _write_csv(out / "weekly_on_time.csv", weekly(orders))
    forms = json.loads((ROOT / "data" / "raw" / "forms_responses.json").read_text())
    items = []
    for r in forms:
        item, errs = intake(r)
        items.append(item or {"Title": r.get("title", ""), "Category": r.get("category"), "Priority": r.get("priority"),
                              "RelatedOrder": r.get("orderId", ""), "RequestedBy": r["responder"],
                              "Submitted": r["submitDate"][:10], "DueDate": "", "Status": "Rejected: " + "; ".join(errs)})
    _write_csv(out / "intake_items.csv", items)
    print(json.dumps(res["kpis"], indent=2))
    print("intake:", sum(i["Status"] == "New" for i in items), "accepted,",
          sum(i["Status"] != "New" for i in items), "rejected")


if __name__ == "__main__":
    main()
