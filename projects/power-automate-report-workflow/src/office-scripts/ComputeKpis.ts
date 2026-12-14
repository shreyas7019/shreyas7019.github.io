// Office Script: ComputeKpis
// Called by flow 1 ("Run script" action, Excel Online (Business)).
// Reads the "Orders" table, returns KPIs, per-region KPIs and flagged exceptions as JSON.
// Rules must match src/kpi_sim.py (tested there). Dates in the table are Excel serial numbers.

const LATE_GRACE_DAYS = 2;
const DISCOUNT_LIMIT = 0.2;
const HIGH_AMOUNT = 10000;
const HIGH_LATE_DAYS = 7;

interface Order { id: string; region: string; customer: string; ordered: number; promised: number; shipped: number | null; amount: number; discount: number; }
interface Kpis { orders: number; revenue: number; shipped: number; on_time_pct: number | null; avg_lead_days: number | null; open_backlog: number; open_overdue: number; exceptions: number; }
interface ExceptionRow { OrderID: string; Region: string; Amount: number; DaysLate: number; Reasons: string; Severity: string; }
interface Result { reportDate: string; kpis: Kpis & { high_severity: number }; byRegion: (Kpis & { region: string })[]; exceptions: ExceptionRow[]; }

function main(workbook: ExcelScript.Workbook, reportDate: string): Result {
  const table = workbook.getTable("Orders");
  if (!table) throw new Error("Table 'Orders' not found");
  const headers = table.getHeaderRowRange().getValues()[0] as string[];
  const col = (name: string) => {
    const i = headers.indexOf(name);
    if (i < 0) throw new Error(`Column '${name}' missing`);
    return i;
  };
  const c = { id: col("OrderID"), region: col("Region"), customer: col("Customer"), ordered: col("OrderDate"),
    promised: col("PromisedDate"), shipped: col("ShippedDate"), amount: col("Amount"), discount: col("DiscountPct") };

  const orders: Order[] = table.getRangeBetweenHeaderAndTotal().getValues().map((r) => ({
    id: String(r[c.id]), region: String(r[c.region]), customer: String(r[c.customer]),
    ordered: Number(r[c.ordered]), promised: Number(r[c.promised]),
    shipped: r[c.shipped] === "" ? null : Number(r[c.shipped]),
    amount: Number(r[c.amount]), discount: Number(r[c.discount]),
  }));

  const [y, m, d] = reportDate.split("-").map(Number);
  const today = (Date.UTC(y, m - 1, d) - Date.UTC(1899, 11, 30)) / 86400000; // ISO date -> Excel serial

  const daysLate = (o: Order) => Math.max(0, (o.shipped ?? today) - o.promised);
  const exceptions: ExceptionRow[] = [];
  for (const o of orders) {
    const late = daysLate(o);
    const reasons: string[] = [];
    if (late > LATE_GRACE_DAYS) reasons.push("LATE");
    if (o.discount > DISCOUNT_LIMIT) reasons.push("HIGH_DISCOUNT");
    if (!o.customer || !o.region || o.amount <= 0) reasons.push("MISSING_DATA");
    if (reasons.length) {
      const high = o.amount >= HIGH_AMOUNT || late > HIGH_LATE_DAYS;
      exceptions.push({ OrderID: o.id, Region: o.region, Amount: o.amount, DaysLate: late,
        Reasons: reasons.join("|"), Severity: high ? "High" : "Medium" });
    }
  }

  const round = (x: number, p: number) => Math.round(x * 10 ** p) / 10 ** p;
  const kpis = (rows: Order[]): Kpis => {
    const shipped = rows.filter((o) => o.shipped !== null);
    const onTime = shipped.filter((o) => (o.shipped as number) <= o.promised).length;
    const lead = shipped.map((o) => (o.shipped as number) - o.ordered);
    return {
      orders: rows.length,
      revenue: round(rows.reduce((s, o) => s + o.amount, 0), 2),
      shipped: shipped.length,
      on_time_pct: shipped.length ? round((100 * onTime) / shipped.length, 1) : null,
      avg_lead_days: lead.length ? round(lead.reduce((s, x) => s + x, 0) / lead.length, 2) : null,
      open_backlog: rows.length - shipped.length,
      open_overdue: rows.filter((o) => o.shipped === null && o.promised < today).length,
      exceptions: 0,
    };
  };

  const regions = Array.from(new Set(orders.map((o) => o.region))).sort();
  const byRegion = regions.map((r) => ({
    region: r,
    ...kpis(orders.filter((o) => o.region === r)),
    exceptions: exceptions.filter((e) => e.Region === r).length,
  }));
  const total = kpis(orders);
  total.exceptions = exceptions.length;
  return { reportDate, kpis: { ...total, high_severity: exceptions.filter((e) => e.Severity === "High").length }, byRegion, exceptions };
}
