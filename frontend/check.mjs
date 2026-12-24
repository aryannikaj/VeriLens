import { chromium } from "playwright-core";
import { execFileSync } from "node:child_process";

import { randomUUID } from "node:crypto";
import assert from "node:assert/strict";
import { createServer } from "vite";
const run = process.env.TEST_RUN;
if (!run) throw Error("Use backend/browser_test.py with an isolated database");
process.env.VITE_API_BASE_URL = "http://127.0.0.1:8001/api/v1";
const vite = await createServer({
  server: { host: "127.0.0.1", port: 5181, strictPort: true },
  cacheDir: "node_modules/.vite-test",
});
await vite.listen();
const browser = await chromium.launch({ channel: "chrome", headless: true });
try {
  const p = await browser.newPage({ deviceScaleFactor: 0.65 });
  p.setDefaultTimeout(6000);
  p.on("pageerror", console.error);
  const home = "http://127.0.0.1:5181/";
  p.setDefaultTimeout(12000);
  const go = async (path) => {
    if (["", "register", "login"].includes(path)) {
      await p.goto(home + path);
      return;
    }
    if (!(await p.locator("aside").isVisible()))
      await p.getByLabel("Toggle sidebar").click();
    await p.locator('aside a[href="/' + path + '"]').click();
    await p.waitForURL(home + path);
    await p.locator(".workspace").waitFor();
  };
  const click = (t) => p.getByText(t, { exact: true }).first().click();
  const see = (t) => p.getByText(t).first().waitFor();
  const login = async (i, password, register = false, count = 0) => {
    if (register) {
      await go("");
      await click("Get Started");
      await p.locator("#Full-name").fill("Student " + i);
      await p.locator("#Email").fill(run + i + "@example.com");
      await p.locator("#Password").fill(password);
      await p.locator("#Confirm-password").fill(password);
      await p.locator("form button.primary").click();
      await see("Account created.");
    }
    await p.locator("#Email").fill(run + i + "@example.com");
    await p.locator("#Password").fill(password);
    await p.locator("form button.primary").click();
    await see("Total scans");
    if (!count) await see("No analyses yet");
    await see(run + i + "@example.com");
    assert.equal(
      await p.locator(".workspace h2").first().innerText(),
      String(count),
    );
  };
  await go("login");
  await p.locator("form button.primary").click();
  await see("Enter a valid email");
  await go("register");
  await p.locator("form button.primary").click();
  await see("Enter a name");
  await go("login");
  const pass = randomUUID(),
    newPass = randomUUID();
  await login(0, pass, true);
  await go("settings");
  await see("Validation API connected");
  await p.locator("input[name=name]").fill("Updated Student");
  await click("Save name");
  await see("Name updated");
  await p.locator("select").selectOption("light");
  await see("Theme saved");
  await p.locator("input[name=current]").fill(pass);
  await p.locator("input[name=new]").fill(newPass);
  await click("Update password");
  await see("Password updated");
  await click("Log out");
  await p.waitForURL(home + "login");
  await p.goto(home + "dashboard");
  await p.waitForURL(home + "login");
  const secondPassword = randomUUID();
  await login(1, secondPassword, true);
  await go("settings");
  await p.waitForFunction(() => !document.querySelector("select").disabled);
  assert.equal(await p.locator("select").inputValue(), "system");
  assert.equal(await p.getByText("Updated Student").count(), 0);
  await click("Log out");
  await p.waitForURL(home + "login");
  await login(0, newPass);
  await see("Updated Student");
  await go("settings");
  await p.locator(".light").waitFor();
  console.log(
    "Two-user auth, profile, password, persistence, isolation, logout passed",
  );
  for (const width of [1440, 768, 375]) {
    await p.setViewportSize({ width, height: 960 });
    for (const path of [
      "dashboard",
      "history",
      "analytics",
      "settings",
      ...["image", "video", "audio", "text", "document", "screenshot"].map(
        (t) => "detect/" + t,
      ),
    ]) {
      await go(path);
      if (path === "dashboard") await see("No analyses yet");
      if (path === "analytics") await p.locator("select").selectOption("30");
      if (path === "history") {
        await p.getByLabel("Search history").fill("absent");
        await see("No matching analyses");
      }
      if (
        await p.evaluate(
          () => document.documentElement.scrollWidth > innerWidth,
        )
      )
        throw Error("overflow " + width + path);
    }
    console.log(width, "routes OK");
  }
  await go("detect/text");
  await click("Analyze");
  await see("Enter some text");
  await p.locator("textarea").fill("word ".repeat(5001));
  await see("Reduce your text");
  await click("Clear text");
  const endpoint = "**/api/v1/detect/text";
  const draft = "Keep this input for retry.";
  await p.locator("textarea").fill(draft);
  let release;
  const pending = new Promise(resolve => { release = resolve; });
  let attempts = 0;
  // Isolated client error-state tests with a transport double. No model assertions here.
  await p.route(endpoint, async route => {
    const req = route.request();
    assert.equal(req.method(), "POST");
    assert.ok(req.headers().authorization?.startsWith("Bearer "));
    assert.deepEqual(req.postDataJSON(), { text: draft });
    attempts++;
    if (attempts === 1) await pending;
    if (attempts <= 2) return route.abort();
    const status = attempts === 3 ? 422 : 503;
    return route.fulfill({ status, json: {
      request_id: "test", success: false,
      message: status === 422 ? "Please revise input" : "Text model unavailable",
    }});
  });
  const sent = p.waitForRequest(endpoint);
  await click("Analyze");
  await sent;
  assert.ok(await p.getByText("Analyzing locally…").isDisabled());
  await click("Stop waiting");
  release();
  await see("Stopped waiting");
  for (const message of ["Cannot reach VeriLens", "Please revise input", "Text model unavailable"]) {
    await click("Analyze");
    await see(message);
    assert.equal(await p.locator("textarea").inputValue(), draft);
  }
  await p.unroute(endpoint);
  console.log("JWT, JSON, loading, cancellation, network, validation and unavailable model retries passed");
  const upload = (f) => p.locator("input[type=file]").setInputFiles(f);
  await go("detect/image");
  await upload("package.json");
  await see("Unsupported file");
  await upload("src/assets/scan.png");
  await see("Remove");
  await click("Analyze");
  await p.getByText("Synthetic-class model score").waitFor({ timeout: 120000 });
  await p.getByRole("heading", {name: /^(Low|Intermediate|High) AI-generation signal$/i}).waitFor();
  await click("Facial Deepfake Detection");
  await upload("../ml/datasets/image/NHQ202604090002.jpg");
  await see("Remove");
  await click("Analyze");
  await p.getByLabel("Image analysis report").waitFor({ timeout: 120000 });
  await p.getByLabel("Analyzed face crop").waitFor();
  for (const width of [375,1440,768]) {
    await p.setViewportSize({width,height:960})
    const bounds = await p.getByLabel("Analyzed face crop").boundingBox()
    const image = await p.getByAltText("Local preview").boundingBox()
    for(const k of ["x","y","width","height"]) assert.ok(Math.abs(image[k]-bounds[k])<1)
  }
  await p.locator(".image-preview").screenshot({path:"../.local/crop.png"})
  assert.equal(
    await p.evaluate(() => document.documentElement.scrollWidth > innerWidth),
    false,
  );
  await click("Remove");
  await go("settings");
  await click("Log out");
  await p.waitForURL(home + "login");
  await login(0, newPass, false, 2);
  await go("history");
  await click("Details");
  await see("Uploaded media and face crops are not retained.");
  const saved = p.getByRole("article", {name:"Saved report"});
  const savedText = await saved.innerText();
  assert.match(savedText, /UTC/);
  assert.match(savedText, /Score type · uncalibrated synthetic class score/);
  assert.match(savedText, /Analyzed crop/);
  assert.doesNotMatch(savedText, /OCR|Sampled frames/);
  await p.emulateMedia({media:"print"});
  await p.evaluate(() => window.dispatchEvent(new Event("beforeprint")));
  assert.equal(await p.locator("body > .report-print").isVisible(), true);
  assert.equal(await p.locator("aside").isVisible(), false);
  await p.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  const pdf = await p.pdf({format:"A4"});
  assert.equal(pdf.subarray(0,4).toString(), "%PDF");
  const printed = execFileSync("../backend/venv/Scripts/python.exe", ["-c",
    "import sys,pymupdf; doc=pymupdf.open(stream=sys.stdin.buffer.read(),filetype='pdf'); sys.stdout.buffer.write(' '.join(page.get_text() for page in doc).encode())"
  ], { input: pdf, encoding: "utf8" });
  assert.match(printed, /Analyzed crop/);
  assert.match(printed, /Uploaded media and face crops/);
  assert.doesNotMatch(printed, /Search history|Analysis History|Log out|Print \/ Save PDF/);
  await p.emulateMedia({media:"screen"});
  assert.equal(await p.locator(".report-print").count(), 0);
  assert.equal(await p.locator("dialog img").count(), 0);
  await click("Close");
  console.log(
    "Local SigLIP and facial ViT, face overlay, saved report and scan count passed",
  );
  await go("detect/audio");
  for (const duration of [31, 1]) {
    const b = Buffer.alloc(44 + duration * 16000);
    b.write("RIFF");
    b.writeUInt32LE(b.length - 8, 4);
    b.write("WAVEfmt ", 8);
    b.writeUInt32LE(16, 16);
    b.writeUInt16LE(1, 20);
    b.writeUInt16LE(1, 22);
    b.writeUInt32LE(8000, 24);
    b.writeUInt32LE(16000, 28);
    b.writeUInt16LE(2, 32);
    b.writeUInt16LE(16, 34);
    b.write("data", 36);
    b.writeUInt32LE(b.length - 44, 40);
    await upload({ name: "silence.wav", mimeType: "audio/wav", buffer: b });
    await see(duration === 31 ? "Maximum duration" : "Choose at least 2.5 seconds");
  }
  if (process.env.AUDIO_SMOKE) {
    await upload(process.env.AUDIO_SMOKE);
    await see("Remove");
    await click("Analyze");
    const result = p.getByLabel("Speech analysis report");
    await result.waitFor({ timeout: 120000 });
    const report = await result.innerText();
    assert.match(report, /Synthetic speech score/);
    await go("dashboard");
    await see("Total scans");
    assert.equal(await p.locator(".workspace h2").first().innerText(), "3");
    await go("history");
    await click("Details");
    await result.waitFor();
    assert.equal(await result.innerText(), report);
    assert.equal(await p.locator("dialog audio").count(), 0);
    await click("Close");
    console.log("Speech inference, dashboard and historical report passed");
  }
  await go("detect/screenshot");
  await upload("src/assets/scan.png");
  await see("Remove");
  await go("detect/document");
  await upload({
    name: "example.pdf",
    mimeType: "application/pdf",
    buffer: await p.pdf(),
  });
  await see("Remove");
  await go("detect/video");
  if (process.env.VIDEO_SMOKE) {
    await upload(process.env.VIDEO_SMOKE);
    await see("Remove");
    await click("Analyze");
    const result = p.getByLabel("Video analysis report");
    await result.waitFor({timeout:120000});
    const report = await result.innerText();
    assert.match(report, /Mean facial score/);
    assert.match(report, /Experimental face-swap score · 0?\d\.\d{4}/);
    await go("dashboard");
    await see("Total scans");
    assert.equal(await p.locator(".workspace h2").first().innerText(), process.env.AUDIO_SMOKE ? "4" : "3");
    await go("history");
    await click("Details");
    await result.waitFor();
    assert.equal(await result.innerText(), report);
    assert.equal(await p.locator("dialog video, dialog img").count(), 0);
    await click("Close");
    console.log("Video inference, dashboard and historical report passed");
    await go("detect/video");
  }
  for (const frames of [12, 215]) {
    const video = await p.evaluate(async (frames) => {
      const c = document.createElement("canvas");
      const ctx = c.getContext("2d");
      const recorder = new MediaRecorder(c.captureStream(10), {
        mimeType: "video/webm",
      });
      const chunks = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      const done = new Promise((resolve) => (recorder.onstop = resolve));
      recorder.start();
      for (let i = 0; i < frames; i++) {
        ctx.fillRect(i, 0, 5, 5);
        await new Promise((r) => setTimeout(r, 100));
      }
      recorder.stop();
      await done;
      return Array.from(new Uint8Array(await new Blob(chunks).arrayBuffer()));
    }, frames);
    await upload({
      name: "long.webm",
      mimeType: "video/webm",
      buffer: Buffer.from(video),
    });
    await see(frames === 12 ? "Remove" : "Maximum duration");
  }
  if (process.env.TEXT_SMOKE) {
    await go("detect/text");
    const passage = "The library opens early on weekdays so that students can read before their first class. On Friday, volunteers at the front desk sort new books and help visitors find the shelves they need. ";
    await p.locator("textarea").fill(passage.repeat(16));
    await click("Analyze");
    const result = p.getByLabel("Text analysis report");
    await result.waitFor({ timeout: 120000 });
    const report = await result.innerText();
    assert.match(report, /AI text score/);
    assert.ok(await result.locator("tbody tr").count() > 1);
    await click("Clear text");
    assert.equal(await result.count(), 0);
    await go("dashboard");
    await see("Total scans");
    const count = 3 + Number(Boolean(process.env.AUDIO_SMOKE)) + Number(Boolean(process.env.VIDEO_SMOKE));
    assert.equal(await p.locator(".workspace h2").first().innerText(), String(count));
    await go("history");
    await click("Details");
    await result.waitFor();
    assert.equal(await result.innerText(), report);
    await click("Close");
    console.log("Text inference, dashboard and historical report passed");
  }
  if (process.env.DOCUMENT_SMOKE) {
    await go("detect/document");
    await upload(process.env.DOCUMENT_SMOKE);
    await see("Remove");
    await click("Analyze");
    const report = p.getByLabel("Document analysis report");
    await report.waitFor({ timeout: 120000 });
    const result = await report.innerText();
    assert.match(result, /Token-weighted score/);
    assert.match(result, /Synthetic image score/);
    await go("dashboard");
    await see("Total scans");
    const count = 3 + ["AUDIO_SMOKE","VIDEO_SMOKE","TEXT_SMOKE"].filter(k => process.env[k]).length;
    assert.equal(await p.locator(".workspace h2").first().innerText(), String(count));
    await go("history");
    await click("Details");
    await report.waitFor();
    assert.equal(await report.innerText(), result);
    await click("Close");
    console.log("Document inference, dashboard and historical report passed");
  }
  if (process.env.SCREENSHOT_SMOKE) {
    await go("detect/screenshot");
    await upload(process.env.SCREENSHOT_SMOKE);
    await see("Remove");
    await click("Analyze");
    const report = p.getByLabel("Screenshot analysis report");
    await report.waitFor({ timeout: 120000 });
    const result = await report.innerText();
    assert.equal(result.match(/Model score/g)?.length, 2);
    assert.doesNotMatch(result, /gardener|Partial analysis/);
    await go("dashboard");
    await see("Total scans");
    const count = 3 + ["AUDIO_SMOKE","VIDEO_SMOKE","TEXT_SMOKE","DOCUMENT_SMOKE"].filter(k => process.env[k]).length;
    assert.equal(await p.locator(".workspace h2").first().innerText(), String(count));
    await go("history");
    await click("Details");
    await report.waitFor();
    assert.equal(await report.innerText(), result);
    assert.equal(await p.locator("dialog img").count(), 0);
    await click("Close");
    console.log("Screenshot analysis, dashboard and history passed");
  }
  await go("detect/screenshot");
  await upload("src/assets/scan.png");
  await see("Remove");
  await click("Analyze");
  await p.getByText("Partial analysis", {exact:true}).waitFor({timeout:120000});
  await click("Remove");
  assert.equal(await p.getByLabel("Screenshot analysis report").count(), 0);
  await go("analytics");
  await see("completed ·");
  await go("history");
  await click("Details");
  await see("Partial coverage");
  await click("Close");
  await go("settings");
  await click("Log out");
  await p.waitForURL(home + "login");
  await login(1, secondPassword);
  await go("history");
  await see("No analyses yet");
  assert.equal(await p.getByText("Details", {exact:true}).count(), 0);
  await go("analytics");
  await see("0 completed · 0 classified · 0 inconclusive · 0 failed");
  console.log("Saved partial coverage and post-scan account isolation passed");
  await go("detect/text");
  await p.locator("textarea").fill(draft);
  // Isolated client session-expiry test with a transport double.
  await p.route(endpoint, route => route.fulfill({ status: 401, json: {
    success:false, message:"Expired", request_id:"test",
  }}));
  await click("Analyze");
  await p.waitForURL(home + "login");
  await see("Your session expired");
  console.log("Partial analysis, stale report removal, analytics and auth expiry passed");
  console.log("interactions OK");
} finally {
  await browser.close();
  await vite.close();
}
