// Playwright happy path on the demo DuckDB source: connect, choose tables, confirm the model,
// create a dashboard, click a chart point, read the Explain dialog. Needs frontend (3000) and
// backend (8000). Run against a scratch database: DATABASE_URL=sqlite:///<file> for the backend.
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

const shotDir = path.resolve(process.env.E2E_SHOT_DIR || "../docs/screenshots");
fs.mkdirSync(shotDir, { recursive: true });
const base = "http://localhost:3000";

const browser = await chromium.launch({ headless: true });
const page = await (await browser.newContext({ viewport: { width: 1440, height: 960 } })).newPage();
const step = (m) => console.log(`STEP ${m}`);
let failed = null;

try {
  step("1 connect: demo DuckDB");
  await page.goto(`${base}/data`, { waitUntil: "networkidle" });
  await page.getByRole("button", { name: /Use demo data \(DuckDB\)/i }).click();
  await page.getByRole("button", { name: /Proceed to test & save/i }).click();
  await page.waitForTimeout(2000);

  step("2 choose tables / 3 confirm the model");
  await page.locator("[data-testid='tab-semantic']").click();
  await page.locator("[data-testid='seed-ecommerce-button']").click();
  const create = page.locator("[data-testid='btn-create-dashboard-from-model']");
  await page.waitForFunction(() => !document.querySelector("[data-testid='btn-create-dashboard-from-model']")?.disabled, null, { timeout: 30000 });
  await create.waitFor({ state: "visible", timeout: 15000 });

  step("4 create a dashboard");
  await create.click();
  await page.locator("[data-testid='create-dashboard-dialog']").waitFor({ timeout: 10000 });
  await page.locator("[data-testid='input-dashboard-name']").fill("E2E happy path");
  await page.locator("[data-testid='btn-submit-create-dashboard']").click();
  await page.waitForURL(/\/dashboards\/[^/]+$/, { timeout: 30000 });
  await page.locator("canvas").first().waitFor({ state: "visible", timeout: 30000 });
  console.log("  dashboard url:", page.url().replace(/[0-9a-f-]{36}/, "<id>"));

  step("5 click a chart point");
  const canvas = page.locator("canvas").first();
  const box = await canvas.boundingBox();
  await page.mouse.click(box.x + box.width * 0.85, box.y + box.height * 0.5);
  const opened = await page.locator("[role='dialog']").first().waitFor({ timeout: 8000 }).then(() => true).catch(() => false);
  if (!opened) {
    console.log("  point click did not open the dialog; using the Explain button instead");
    await page.locator("button[data-testid^='btn-explain-']").first().click();
  }
  await page.waitForSelector("[role='dialog']", { timeout: 15000 });

  step("6 read the Explain dialog");
  await page.getByText(/Confidence|confidence/).first().waitFor({ timeout: 60000 });
  await page.waitForTimeout(3000);
  const text = await page.locator("[role='dialog']").first().innerText();
  console.log("  dialog text (first 300 chars):", text.replace(/\s+/g, " ").slice(0, 300));
  await page.screenshot({ path: path.join(shotDir, "e2e_happy_path_explain.png") });
  if (!/(High|Medium|Low)/.test(text)) throw new Error("no confidence level in the Explain dialog");
  console.log("HAPPY PATH PASSED");
} catch (err) {
  failed = err;
  console.error("HAPPY PATH FAILED:", err.message);
  await page.screenshot({ path: path.join(shotDir, "e2e_happy_path_failure.png") }).catch(() => {});
} finally {
  await browser.close();
  process.exit(failed ? 1 : 0);
}
