import { chromium } from "playwright-core";
import assert from "node:assert/strict";

const browser = await chromium.launch({ channel: "chrome" });
try {
  const page = await browser.newPage();
  await page.goto(process.env.FRONTEND_URL || "http://127.0.0.1:5180/settings");
  await page.waitForURL("**/login");
  const result = await page.evaluate(async () => {
    const api = await import("/src/services/validationService.ts");
    const modules = await api.capabilities();
    const text = await api.validateText("Test 🌍");
    const blob = await (await fetch("/src/assets/scan.png")).blob();
    const image = await api.validateFile(
      "image",
      new File([blob], "sample.png", { type: "image/png" }),
    );
    let failure;
    try {
      await api.validateText("   ");
    } catch (e) {
      failure = e.problem.error_code;
    }
    return [
      modules.data.length,
      text.data.character_count,
      image.data.identified_format,
      failure,
    ];
  });
  assert.deepEqual(result, [6, 6, "png", "EMPTY_TEXT"]);
  console.log(
    "Protected settings, capabilities, Unicode, multipart and API errors passed",
  );
  await page.goto("http://localhost:8000/docs");
  await page
    .locator(".swagger-ui .opblock")
    .first()
    .waitFor({ timeout: 15000 });
  console.log(
    "Swagger operations",
    await page.locator(".swagger-ui .opblock").count(),
  );
} finally {
  await browser.close();
}
