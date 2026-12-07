import { chromium } from "playwright";

const baseUrl = process.env.BASE_URL ?? "https://care-audit-nine.vercel.app";
const browser = await chromium.launch({ headless: true });
const results = [];
try {
  for (const viewport of [{ name: "desktop", width: 1280, height: 800 }, { name: "mobile", width: 375, height: 812 }]) {
    const page = await browser.newPage({ viewport: { width: viewport.width, height: viewport.height } });
    for (const route of ["/", "/audit", "/prices", "/how-it-works", "/about", "/appeal"]) {
      const response = await page.goto(`${baseUrl}${route}`, { waitUntil: "networkidle" });
      if (!response || response.status() !== 200) throw new Error(`${viewport.name} ${route} returned ${response?.status()}`);
      results.push({ viewport: viewport.name, route, status: response.status() });
    }
    await page.goto(`${baseUrl}/audit`, { waitUntil: "networkidle" });
    const pdfResponses = [];
    page.on("response", (response) => { if (response.url().includes("extract-pdf")) pdfResponses.push({ url: response.url(), status: response.status() }); });
    await page.getByRole("button", { name: "Load sample PDF" }).click();
    await page.getByText("CONFIRMED ITEMIZED LINES").waitFor({ timeout: 15000 });
    const confirmed = await page.locator("text=CONFIRMED ITEMIZED LINES").count() > 0;
    let auditTelemetry = false;
    let appealTelemetry = false;
    if (confirmed) {
      await page.getByRole("button", { name: "Confirm lines and run audit" }).click();
      await page.getByText("Audit complete").waitFor({ timeout: 15000 });
      auditTelemetry = await page.getByText("Run Telemetry").count() > 0;
      await page.getByRole("button", { name: "Create a question letter" }).click();
      await page.waitForURL("**/appeal", { timeout: 15000 });
      appealTelemetry = await page.getByText("Run Telemetry").count() > 0;
    }
    results.push({ viewport: viewport.name, samplePdf: confirmed, auditTelemetry, appealTelemetry, error: confirmed ? null : await page.locator("[role=alert]").allTextContents(), pdfResponses });
    await page.goto(`${baseUrl}/audit`, { waitUntil: "networkidle" });
    const uploadResponses = [];
    page.on("response", (response) => { if (response.url().includes("extract-pdf")) uploadResponses.push({ url: response.url(), status: response.status() }); });
    await page.locator('input[type="file"]').setInputFiles(process.env.SAMPLE_PDF ?? "/work/apps/web/public/samples/sample-er-bill.pdf");
    await page.getByText("CONFIRMED ITEMIZED LINES").waitFor({ timeout: 15000 });
    const uploaded = await page.locator("text=CONFIRMED ITEMIZED LINES").count() > 0;
    results.push({ viewport: viewport.name, directPdfUpload: uploaded, error: uploaded ? null : await page.locator("[role=alert]").allTextContents(), pdfResponses: uploadResponses });
    await page.close();
  }
  const failures = results.filter((result) => result.samplePdf === false || result.directPdfUpload === false || result.auditTelemetry === false || result.appealTelemetry === false);
  console.log(JSON.stringify({ status: failures.length ? "failed" : "passed", checks: results }, null, 2));
  if (failures.length) process.exitCode = 1;
} finally {
  await browser.close();
}
