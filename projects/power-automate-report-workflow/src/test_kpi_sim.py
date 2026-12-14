from datetime import date

import kpi_sim as k

RD = date(2026, 11, 30)


def order(oid="SO-10001", shipped=date(2026, 11, 10), promised=date(2026, 11, 10), amount=500.0,
          discount=0.0, customer="Customer 101", region="North"):
    return {"OrderID": oid, "Region": region, "Customer": customer, "OrderDate": date(2026, 11, 1),
            "PromisedDate": promised, "ShippedDate": shipped, "Amount": amount, "DiscountPct": discount}


def test_days_late_shipped_and_open():
    assert k.days_late(order(shipped=date(2026, 11, 13))) == 3
    assert k.days_late(order(shipped=date(2026, 11, 8))) == 0
    assert k.days_late(order(shipped=None, promised=date(2026, 11, 25)), RD) == 5


def test_late_grace_boundary():
    assert k.find_exceptions([order(shipped=date(2026, 11, 12))], RD) == []  # 2 days = within grace
    e = k.find_exceptions([order(shipped=date(2026, 11, 13))], RD)
    assert e[0]["Reasons"] == "LATE" and e[0]["Severity"] == "Medium"


def test_discount_missing_and_severity():
    e = k.find_exceptions([order(discount=0.25, customer="", amount=12000)], RD)[0]
    assert e["Reasons"] == "HIGH_DISCOUNT|MISSING_DATA" and e["Severity"] == "High"
    assert k.find_exceptions([order(discount=0.20)], RD) == []  # limit is exclusive
    assert k.find_exceptions([order(shipped=date(2026, 11, 18))], RD)[0]["Severity"] == "High"  # 8 days late


def test_compute_kpis():
    orders = [order(), order("SO-2", shipped=date(2026, 11, 15)), order("SO-3", shipped=None)]
    r = k.compute(orders, RD)["kpis"]
    assert r["orders"] == 3 and r["shipped"] == 2 and r["on_time_pct"] == 50.0
    assert r["open_backlog"] == 1 and r["open_overdue"] == 1
    assert r["avg_lead_days"] == 11.5  # (9 + 14) / 2
    assert r["exceptions"] == 2


def test_escalation():
    assert k.approver_at("High", 0) == "Regional manager"
    assert k.approver_at("High", 47.9) == "Regional manager"
    assert k.approver_at("High", 48) == "Operations director"
    assert k.approver_at("High", 100) == "Expired"
    assert k.approver_at("Medium", 80) == "Regional manager"


def test_intake():
    good = {"responder": "a@x.example", "submitDate": "2026-11-20T09:00:00Z", "title": " Fix ",
            "category": "Data correction", "priority": "High", "orderId": "SO-10010"}
    item, errs = k.intake(good)
    assert errs == [] and item["Title"] == "Fix" and item["DueDate"] == "2026-11-22"
    item, errs = k.intake({**good, "title": "", "orderId": "SO-99"})
    assert item is None and len(errs) == 2


def test_sample_data_end_to_end():
    orders = k.load_orders(k.ROOT / "data" / "raw" / "orders_sample.csv")
    r = k.compute(orders)
    assert r["kpis"]["orders"] == 240
    assert sum(x["orders"] for x in r["byRegion"]) == 240
    assert sum(x["exceptions"] for x in r["byRegion"]) == r["kpis"]["exceptions"]
