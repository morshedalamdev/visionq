// Requires a migrated, seeded, disposable Compose project with its worker stopped.
const assert = require("node:assert/strict")
const { chromium } = require("playwright")

async function run() {
  const browser = await chromium.launch({ channel: "chrome" })
  try {
    const page = await browser.newPage()
    await page.goto(process.argv[2])
    await page.getByText("Ready", { exact: true }).waitFor()
    await page.getByLabel("Defect type").selectOption("live_knot")
    const samples = await page.evaluate(() => ["red", "magenta", "white"].map(color => {
      const canvas = document.createElement("canvas")
      canvas.width = 16
      canvas.height = 12
      const ctx = canvas.getContext("2d")
      ctx.fillStyle = color
      ctx.fillRect(0, 0, 16, 12)
      return canvas.toDataURL(color === "white" ? "image/jpeg" : "image/png").split(",")[1]
    }))
    const files = samples.map((bytes, i) => ({
      name: ["positive.png", "failure.png", "empty.jpg"][i], mimeType: i === 2 ? "image/jpeg" : "image/png",
      buffer: Buffer.from(bytes, "base64"),
    }))
    await page.locator("input[multiple]").setInputFiles(files)
    const incoming = page.waitForRequest("**/api/v1/batches")
    await page.getByRole("button", { name: "Submit", exact: true }).click()
    const request = await incoming
    const res = await request.response()
    assert.equal(res.status(), 202, await res.text())
    const { batch_id } = await res.json()
    await page.getByText("Batch " + batch_id + " accepted.").waitFor()
    const key = request.headers()["idempotency-key"]
    const send = async (key, defect, inputs) => {
      const form = new FormData()
      form.append("defect_type", defect)
      inputs.forEach(f => form.append("files", new Blob([f.buffer], { type: f.mimeType }), f.name))
      return fetch(request.url(), { method: "POST", headers: { "Idempotency-Key": key }, body: form })
    }
    const replay = await send(key, "live_knot", files)
    assert.equal(replay.status, 202)
    assert.deepEqual(await replay.json(), { batch_id })
    // Race a fresh key so the DB uniqueness guarantee is exercised on first use.
    const raceKey = crypto.randomUUID()
    const race = await Promise.all([1,2].map(() => send(raceKey, "dead_knot", files.slice(2))))
    assert.deepEqual(race.map(r => r.status), [202,202])
    const [left,right] = await Promise.all(race.map(r => r.json()))
    assert.deepEqual(left,right)
    assert.notEqual(left.batch_id,batch_id)
    assert.equal((await send(key,"dead_knot",files)).status,409)
    const changed = files.map((f,i) => i === 0 ? {...f, buffer:files[2].buffer} : f)
    assert.equal((await send(key,"live_knot",changed)).status,409)
    console.log(JSON.stringify({ batch_id, race_batch_id:left.batch_id }))
  } finally {
    await browser.close()
  }
}
run().catch(error => { console.error(error); process.exitCode = 1 })
