// Fixture-driven screenshots of the Explain dialog feedback control (light and dark).
// Needs the frontend (3000) and backend (8000) running. Warehouse-bound calls are mocked.
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

const fixtures = JSON.parse(fs.readFileSync(path.resolve("scripts/fixtures/explain_evidence.json"), "utf8"));
const outDir = path.resolve("../docs/screenshots");
fs.mkdirSync(outDir, { recursive: true });
const sse = (evidence) =>
  [
    { event: "step_start", step: 1 },
    { event: "step_complete", step: 1, detail: "ok" },
    { event: "completed", evidence, narrative: { headline: "Fixture explanation", supporting_sentences: ["Fixture-driven."], caveats: [] } },
  ].map((e) => `data: ${JSON.stringify(e)}\n\n`).join("");

const browser = await chromium.launch({ headless: true });
const base = "http://localhost:3000";
const list = await (await fetch("http://localhost:8000/api/v1/dashboards")).json();
const dash = list[0];
const chart = dash.charts[0];
let posted = null;

for (const theme of ["light", "dark"]) {
  for (const level of ["high", "low"]) {
    const ctx = await browser.newContext({ viewport: { width: 1440, height: 960 }, deviceScaleFactor: 2 });
    const page = await ctx.newPage();
    await page.route("**/charts/*/run", (r) =>
      r.fulfill({ json: { chart_id: chart.id, title: chart.title, metric: chart.chart_spec.metric, chart_type: "line", columns: ["period", "value"], rows: [{ period: "2026-11-01", value: 100 }, { period: "2026-11-08", value: 90 }], row_count: 2, compiled_sql: "", param_values: {}, execution_time_ms: 1, bytes_scanned: 0 } }));
    await page.route("**/charts/*/explain", (r) => r.fulfill({ status: 200, contentType: "text/event-stream", body: sse(fixtures[level]) }));
    await page.route("**/explain-feedback", async (r) => { posted = JSON.parse(r.request().postData()); await r.fulfill({ status: 201, json: { id: "fixture" } }); });
    await page.addInitScript((t) => localStorage.setItem("theme", t), theme);
    await page.goto(`${base}/dashboards/${dash.id}`, { waitUntil: "networkidle" });
    await page.evaluate((t) => {
      document.documentElement.classList.toggle("dark", t === "dark");
      document.documentElement.setAttribute("data-theme", t);
    }, theme);
    await page.locator("button[data-testid^='btn-explain-']").first().click();
    await page.getByTestId("explain-feedback").waitFor();
    await page.getByTestId("explain-feedback").scrollIntoViewIfNeeded();
    await page.getByTestId("feedback-down").click();
    await page.getByTestId("feedback-note").fill("Expected a different driver");
    await page.getByTestId("feedback-submit").scrollIntoViewIfNeeded();
    await page.screenshot({ path: path.join(outDir, `explain_feedback_${level}_${theme}.png`) });
    await page.getByTestId("feedback-submit").click();
    await page.getByTestId("feedback-saved").waitFor();
    console.log(`${theme}/${level}: saved, posted verdict=${posted.verdict} engine_version=${posted.evidence.engine_version}`);
    await ctx.close();
  }
}
await browser.close();
