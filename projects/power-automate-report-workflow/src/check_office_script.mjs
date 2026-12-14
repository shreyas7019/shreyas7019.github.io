// Parity check: run ComputeKpis.ts in Node against a mock ExcelScript workbook built from the
// sample CSV, and compare its output with the Python simulator's data/processed/summary.json.
// Usage: node src/check_office_script.mjs   (Node >= 22.13 for stripTypeScriptTypes)
import { readFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import assert from "node:assert/strict";

const root = new URL("../", import.meta.url);
const lines = readFileSync(new URL("data/raw/orders_sample.csv", root), "utf8").trim().split(/\r?\n/);
const headers = lines[0].split(",");
const serial = (iso) => (Date.parse(iso + "T00:00:00Z") - Date.UTC(1899, 11, 30)) / 86400000;
const dateCols = new Set(["OrderDate", "PromisedDate", "ShippedDate"]);
// Excel returns dates as serial numbers, numbers as numbers, blanks as "".
const values = lines.slice(1).map((l) => l.split(",").map((v, i) =>
  v === "" ? "" : dateCols.has(headers[i]) ? serial(v) : ["Amount", "DiscountPct"].includes(headers[i]) ? Number(v) : v));
const workbook = { getTable: (n) => n === "Orders" && {
  getHeaderRowRange: () => ({ getValues: () => [headers] }),
  getRangeBetweenHeaderAndTotal: () => ({ getValues: () => values }),
} };

const js = stripTypeScriptTypes(readFileSync(new URL("src/office-scripts/ComputeKpis.ts", root), "utf8"));
const main = new Function(js + "\nreturn main;")();
const ts = main(workbook, "2026-11-30");
const py = JSON.parse(readFileSync(new URL("data/processed/summary.json", root), "utf8"));
assert.deepEqual(ts, py);
console.log(`Office Script output matches Python simulator: ${ts.kpis.orders} orders, ${ts.exceptions.length} exceptions`);
