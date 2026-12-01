// Run against a local production build. All HTTP(S) traffic is intercepted.
const { chromium } = require(process.env.PLAYWRIGHT_MODULE || "playwright");
const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const { fixture } = require("./fixture.cjs");
const dist = path.resolve(process.env.UI_DIST || "dist");
const output = path.resolve(process.env.UI_SCREENSHOTS || "review/screenshots");
const origin = "http://127.0.0.1:43721";
async function main() {
  await fs.mkdir(output, { recursive: true });
  const browser = await chromium.launch({
    executablePath: process.env.CHROME_PATH,
    headless: true,
    args: ["--disable-background-networking"],
  });
  try {
    for (const [name, width, height] of [
      ["desktop", 1440, 960],
      ["tablet", 820, 1180],
      ["mobile", 375, 812],
    ]) {
      const context = await browser.newContext({
        viewport: { width, height },
        serviceWorkers: "block",
      });
      const page = await context.newPage();
      page.setDefaultTimeout(4500);
      const errors = [],
        badNetwork = [],
        httpErrors = [];
      page.on("pageerror", (e) => errors.push(e.message));
      page.on("console", (msg) => {
        if (msg.type() === "error") errors.push(msg.text());
      });
      page.on("response", (r) => {
        if (r.status() >= 400) httpErrors.push(r.status());
      });
      const { state, respond, question } = fixture(dist, {
        exerciseFailures: true,
      });
      let assetDir = dist;
      await context.route("**/*", async (route) => {
        const u = new URL(route.request().url());
        if (u.origin !== origin) {
          badNetwork.push(u.origin);
          return route.abort();
        }
        if (u.pathname.startsWith("/api/")) return respond(route);
        const file = path.resolve(
          assetDir,
          "." + (u.pathname === "/" ? "/index.html" : u.pathname),
        );
        if (!file.startsWith(assetDir + path.sep)) return route.abort();
        try {
          return await route.fulfill({ path: file });
        } catch (err) {
          errors.push("Missing asset " + u.pathname);
          return route.abort();
        }
      });
      const see = async (locator) =>
        locator.first().waitFor({ state: "visible" });
      const button = (n) => page.getByRole("button", { name: n, exact: true });
      const link = (n) =>
        page.getByRole("link", { name: n, exact: true }).first();
      async function shot(label) {
        await page.evaluate(async () => {
          await document.fonts.ready;
        });
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - innerWidth,
        );
        assert(overflow <= 1, `${name} ${label} overflow ${overflow}`);
        assert.equal(
          await page
            .locator("img")
            .evaluateAll(
              (imgs) =>
                imgs.filter((i) => i.complete && !i.naturalWidth).length,
            ),
          0,
        );
        if (process.env.AXE_SCRIPT && !label.startsWith("before-")) {
          if (!(await page.evaluate(() => Boolean(window.axe))))
            await page.addScriptTag({ path: process.env.AXE_SCRIPT });
          const violations = await page.evaluate(async () => {
            const result = await window.axe.run(document, {
              runOnly: {
                type: "tag",
                values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
              },
            });
            return result.violations.map((v) => [
              v.id,
              v.nodes.map((n) => [n.target, n.failureSummary]),
            ]);
          });
          assert.deepEqual(
            violations,
            [],
            name + " " + label + " " + JSON.stringify(violations),
          );
        }
        await page.screenshot({
          path: path.join(output, name + "-" + label + ".png"),
          fullPage: true,
          animations: "disabled",
        });
      }
      if (process.env.UI_BEFORE_DIST && name === "desktop") {
        assetDir = path.resolve(process.env.UI_BEFORE_DIST);
        await page.goto(origin);
        await see(page.getByText("VisionQ operator access"));
        await shot("before-entry");
        await page.getByLabel("Operator token").fill("visitor-fixture");
        await button("Open dashboard").click();
        await see(page.getByText("Image groups"));
        await shot("before-dashboard");
        await page.evaluate(() => sessionStorage.clear());
        assetDir = dist;
        state.calls = 0;
      }
      await page.goto(origin);
      await see(page.getByRole("heading", { level: 1 }));
      assert.equal(state.calls, 0);
      await page.keyboard.press("Tab");
      assert.equal(
        await page.locator(":focus").textContent(),
        "Skip to content",
      );
      assert.equal(
        await page
          .locator(":focus")
          .evaluate((e) => getComputedStyle(e).outlineWidth),
        "2px",
      );
      await page.keyboard.press("Tab");
      await page.locator("h1").click();
      await shot("landing");
      await page.locator(".hero a[href='#features']").click();
      await see(page.locator("#features"));
      await link("Open dashboard").click();
      await see(page.getByLabel("Operator token"));
      await page.getByLabel("Operator token").fill("invalid-fixture");
      await button("Continue to dashboard").click();
      await see(page.getByText("Invalid operator token"));
      await shot("access");
      await page.getByLabel("Operator token").fill("visitor-fixture");
      await button("Continue to dashboard").click();
      await see(page.getByText("scratches", { exact: true }));
      await shot("overview");
      assert.equal(
        await page.locator("nav [aria-current=page]").textContent(),
        "Overview",
      );
      await link("Upload image").click();
      await see(page.getByLabel("Select PNG or JPEG"));
      await shot("inspection");
      const input = page.getByLabel("Select PNG or JPEG");
      await input.setInputFiles({
        name: "wrong.txt",
        mimeType: "text/plain",
        buffer: Buffer.from("fixture"),
      });
      await see(page.getByText("Only PNG and JPEG images are accepted."));
      await shot("invalid-upload");
      // Use a real decodable image for drop, file preview and authenticated media.
      const png = await page.evaluate(async () => {
        const img = new Image();
        img.src = "/surface-study.webp";
        await img.decode();
        const c = document.createElement("canvas");
        c.width = img.width;
        c.height = img.height;
        c.getContext("2d").drawImage(img, 0, 0);
        return c.toDataURL("image/png").split(",")[1];
      });
      const transfer = await page.evaluateHandle((b64) => {
        const t = new DataTransfer();
        t.items.add(
          new File(
            [Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))],
            "surface-sample.png",
            { type: "image/png" },
          ),
        );
        return t;
      }, png);
      await page
        .locator(".file-drop")
        .dispatchEvent("drop", { dataTransfer: transfer });
      await see(page.getByAltText("Selected upload preview"));

      await button("Inspect image").click();
      await see(page.getByText("Inspection could not finish. Try again."));
      await shot("failed-inspection");
      await button("Inspect image").click();
      await see(
        page.getByLabel("Detection boxes in original image coordinates"),
      );
      await button("Hide detection boxes").click();
      assert.equal(
        await page
          .getByLabel("Detection boxes in original image coordinates")
          .count(),
        0,
      );
      await button("Show detection boxes").click();
      await shot("result");
      await button("Inspect another image").click();
      await page
        .locator(".file-drop")
        .dispatchEvent("drop", { dataTransfer: transfer });
      await button("Inspect image").click();
      await see(page.getByText(/No defects detected in this image/));
      await shot("zero-detections");
      await link("AI Assistant").click();
      await see(page.getByText("What would you like to explore?"));
      await shot("assistant");
      await button(question).click();
      await button("Send question").click();
      await see(page.getByText("Retrieving the answer and its evidence…"));
      await see(page.getByText(/Source: Fixture inspection guide/));
      assert.equal(await page.locator("pre:visible").count(), 0);
      await shot("verified-partial");
      await link("History").click();
      await link("Inspection groups").click();
      await see(button("Reopen inspection"));
      await shot("history");
      await page.getByLabel("Search this page").fill("unmatched");
      await see(page.getByText("No records match this search."));
      await page.getByLabel("Search this page").fill("");
      await page.getByText("Filter inspection groups", { exact: true }).click();
      await page
        .getByRole("combobox", { name: /^Status/ })
        .selectOption("failed");
      await see(page.getByText("No runs match these filters."));
      await page.getByRole("combobox", { name: /^Status/ }).selectOption("");
      await button("Reopen inspection").click();
      await see(page.getByLabel("Image with 3 persisted detections"));
      await shot("stored-run");
      await link("History").click();
      await see(page.getByText("0 potential defects"));
      await shot("image-library");
      await button("surface-sample.png").click();
      await see(page.getByText(/No defects detected in this image/));
      await shot("uploaded-history");
      await link("Saved answers").click();
      await shot("answer-library");
      await button(question).click();
      await see(page.getByText(/Source: Fixture inspection guide/));
      await shot("saved-answer");
      await link("Analytics").click();
      await see(button("View analytics"));
      await button("View analytics").click();
      await see(page.getByText("Fixture snapshot unavailable"));
      await button("View analytics").click();
      await see(page.getByText("Processing coverage"));
      await shot("analytics");
      await link("Dataset quality").click();
      await see(page.getByText("Image groups"));
      await shot("quality");
      await button("Sign out").click();
      await see(link("Open dashboard"));
      await page.goto(origin + "/#app/history");
      await see(page.getByLabel("Operator token"));
      assert.equal(await page.locator("nav [aria-current]").count(), 0);
      assert.deepEqual(state.unexpected, []);
      assert.deepEqual(badNetwork, []);
      assert.deepEqual(httpErrors, [401, 503, 503]);
      const unexpected = errors.filter(
        (s) =>
          !/^Failed to load resource: the server responded with a status of (401|503)\b/.test(
            s,
          ),
      );
      assert.deepEqual(unexpected, []);
      console.log(
        name,
        width + "×" + height,
        "passed; expected sign-in and snapshot rejections exercised",
      );
      await context.close();
    }
  } finally {
    await browser.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
