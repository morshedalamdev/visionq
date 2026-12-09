// Run from the repository root after building src/web. Supply Playwright via NODE_PATH.
const assert = require('node:assert/strict')
const http = require('node:http')
const fs = require('node:fs/promises')
const { chromium } = require('playwright')

async function run() {
  const calls = []
  const replies = [[422, { remove_count: 1 }], [413, {}], [409, {}], [202, { batch_id: 'fixture-batch-25' }]]
  const server = http.createServer(async (req, res) => {
    function json(status, data) {
      res.writeHead(status, { 'content-type': 'application/json' }).end(JSON.stringify(data))
    }
    if (req.url === '/api/v1/batches' && req.method === 'POST') {
      const chunks = []
      for await (const chunk of req) chunks.push(chunk)
      const form = await new Response(Buffer.concat(chunks), { headers: req.headers }).formData()
      calls.push({ defect: form.get('defect_type'), names: form.getAll('files').map(f => f.name), key: req.headers['idempotency-key'] })
      return json(...replies[calls.length - 1])
    }
    if (req.url === '/health/ready') return json(200, { status: 'ready' })
    if (req.url === '/api/v1/dev/fixture') return json(200, { id: 'timber-001', label: 'Synthetic timber' })
    const path = req.url === '/' ? '/index.html' : req.url
    if (path !== '/index.html' && !/^\/assets\/[\w.-]+$/.test(path)) return json(404, {})
    const body = await fs.readFile('src/web/dist' + path)
    res.writeHead(200, { 'content-type': ({ js: 'text/javascript', css: 'text/css', html: 'text/html', woff2: 'font/woff2' })[path.split('.').pop()] }).end(body)
  })
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve))
  let browser
  try {
    browser = await chromium.launch({ channel: 'chrome' })
    const page = await browser.newPage()
    await page.goto('http://127.0.0.1:' + server.address().port)
    await page.getByLabel('Defect type').selectOption('dead_knot')
    const png = Buffer.from(await page.evaluate(() => document.createElement('canvas').toDataURL().split(',')[1]), 'base64')
    const file = name => ({ name, mimeType: 'image/png', buffer: png })
    const files = Array.from({ length: 26 }, (_, i) => file('board-' + i + '.png'))
    const chooser = page.waitForEvent('filechooser')
    await page.getByText('Choose images', { exact: true }).press('Enter')
    await (await chooser).setFiles(files)
    await page.getByText('Remove 1 image to submit.').waitFor()
    assert.equal(await page.locator('.review li img').count(), 26)
    assert.equal(await page.getByRole('button', { name: /^Replace / }).count(), 26)
    assert.equal(await page.getByRole('button', { name: /^Remove / }).count(), 26)
    const submit = page.getByRole('button', { name: 'Submit', exact: true })
    assert.equal(await submit.isDisabled(), true)
    await submit.evaluate(el => el.click())
    assert.equal(calls.length, 0)
    await page.getByLabel('Remove board-3.png', { exact: true }).click()
    const replace = page.waitForEvent('filechooser')
    await page.getByLabel('Replace board-10.png', { exact: true }).click()
    await (await replace).setFiles(file('replacement.png'))
    const names = files.map(f => f.name).filter(n => n !== 'board-3.png').map(n => n === 'board-10.png' ? 'replacement.png' : n)
    await page.getByLabel('Remove replacement.png').waitFor()
    assert.deepEqual(await page.locator('.review li span').allTextContents(), names)
    for (const message of ['Remove 1 more image(s)', 'Upload too large', 'Submission key conflict', 'Batch fixture-batch-25 accepted.']) {
      await submit.click()
      await page.getByRole('status').filter({ hasText: message }).waitFor()
    }
    assert.equal(calls.length, 4)
    for (const call of calls) {
      assert.equal(call.defect, 'dead_knot')
      assert.deepEqual(call.names, names)
      assert.match(call.key, /^[0-9a-f-]{36}$/)
    }
    assert.equal(calls[0].key, calls[1].key)
    assert.equal(calls[1].key, calls[2].key)
    assert.notEqual(calls[2].key, calls[3].key)
    console.log(JSON.stringify({ overCountPosts: 0, statuses: replies.map(r => r[0]), accepted: calls[3] }))
  } finally {
    await browser?.close()
    server.close()
  }
}
run().catch(error => { console.error(error); process.exitCode = 1 })
