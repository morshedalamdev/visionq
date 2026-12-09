// Requires a disposable migrated Compose project with the worker initially stopped.
const assert = require('node:assert/strict')
const { execFileSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const { readFileSync } = require('node:fs')
const path = require('node:path')
const { chromium } = require('playwright')

async function run() {
  const [origin, dir] = process.argv.slice(2)
  const names = ['oriented.png', 'empty.jpg', 'failure.png']
  const fixture = name => path.join(dir, name)
  const compose = (...args) => execFileSync('docker', ['compose', ...args], {stdio:'inherit'})
  const browser = await chromium.launch({ channel:'chrome' })
  try {
    const page = await browser.newPage()
    let posts = 0, reads = 0
    page.on('request', r => {
      if (r.method() === 'POST' && r.url().endsWith('/batches')) posts++
      if (r.method() === 'GET' && /\/batches\/[\w-]+$/.test(r.url())) reads++
    })
    await page.goto(origin)
    await page.getByLabel('Defect type').selectOption('dead_knot')
    await page.locator('input[multiple]').setInputFiles(names.map(fixture))
    await page.getByRole('button', {name:'Submit', exact:true}).click()
    await page.getByText('0 of 3 finished · in progress').waitFor()
    const id = new URL(page.url()).searchParams.get('batch')
    assert.match(id, /^[0-9a-f-]{36}$/)
    const url = origin+'/api/v1/batches/'+id
    const get = async address => {
      const res = await fetch(address)
      assert.equal(res.status,200)
      return res.json()
    }
    compose('up','-d','worker')
    const terminal = page.getByText('3 of 3 finished · partial failure')
    await terminal.waitFor()
    const before = await get(url)
    function counts(b) {
      return [b.submitted,b.finished,b.processed,b.failed,b.images_with_detections,b.total_detections]
    }
    assert.deepEqual(counts(before),[3,3,2,1,1,1])
    assert.deepEqual(before.items.map(i=>i.filename),names)
    assert.deepEqual(await get(url+'/items'),before.items)
    await page.reload()
    await terminal.waitFor()
    assert.deepEqual(await get(url),before)
    assert.deepEqual(await page.locator('.results dd').allTextContents(),['3','2','1','1','1'])
    assert.deepEqual(await page.locator('.results ol h4').allTextContents(),names)
    await page.getByText('No detections found').waitFor()
    await page.getByText('dead knot · score 1.00').waitFor()
    assert.deepEqual(before.items[0].detections,[{label:'dead_knot',score:1,xyxy:[4,8,12,24]}])
    const pixels = await page.locator('.views').first().locator('img').evaluateAll(async imgs => {
      const data = []
      for (const image of imgs) {
        await image.decode()
        const c = document.createElement('canvas')
        c.width=image.naturalWidth; c.height=image.naturalHeight
        const ctx=c.getContext('2d')
        ctx.drawImage(image,0,0)
        data.push({width:c.width,height:c.height,rgba:[...ctx.getImageData(0,0,c.width,c.height).data]})
      }
      return data
    })
    assert.deepEqual(pixels.map(p=>[p.width,p.height]),[[16,32],[16,32]])
    assert.deepEqual(pixels[0].rgba.slice(0,3),[255,0,0])
    for (let y=0;y<32;y++) for(let x=0;x<16;x++) {
      const idx=(16*y+x)*4
      const box=(x>=4 && x<12 && (y===8||y===23)) || (y>=8 && y<24 && (x===4||x===11))
      assert.deepEqual(pixels[1].rgba.slice(idx,idx+3),box?[255,255,0]:pixels[0].rgba.slice(idx,idx+3))
    }
    const settled=reads
    await page.waitForTimeout(1600)
    assert.equal(reads,settled)
    const digest = buf => createHash('sha256').update(buf).digest('hex')
    async function hashes(items) {
      const sums=[]
      for(const item of items) for(const ref of [item.original,item.overlay].filter(Boolean)){
        const res=await fetch(origin+ref)
        assert.equal(res.status,200)
        const hash=digest(Buffer.from(await res.arrayBuffer()))
        if(ref===item.original) assert.equal(hash,digest(readFileSync(fixture(item.filename))))
        sums.push(hash)
      }
      return sums
    }
    const sums=await hashes(before.items)
    compose('stop','worker')
    const retryResponse=page.waitForResponse(r=>r.url().endsWith('/retry'))
    await page.getByRole('button',{name:'Retry failure.png'}).click()
    const accepted=await retryResponse
    assert.equal(accepted.status(),202)
    const receipt=await accepted.json()
    await page.getByText('2 of 3 finished · in progress').waitFor()
    await page.getByText('Retrying',{exact:true}).waitFor()
    assert.deepEqual(counts(await get(url)),[3,2,2,0,1,1])
    const replay=async()=>{
      const res=await fetch(accepted.url(),{method:'POST',headers:{'Idempotency-Key':before.items[2].attempt_id}})
      assert.equal(res.status,202)
      assert.deepEqual(await res.json(),receipt)
    }
    await Promise.all([replay(),replay()])
    compose('up','-d','worker')
    await terminal.waitFor()
    await replay()
    const after=await get(url)
    assert.deepEqual(counts(after),counts(before))
    assert.deepEqual(after.items.slice(0,2),before.items.slice(0,2))
    assert.equal(after.items[2].attempts,before.items[2].attempts+1)
    assert.equal(after.items[2].attempt_id,receipt.attempt_id)
    assert.equal(after.items[2].error,'fixture_failure')
    assert.deepEqual(await hashes(after.items),sums)
    assert.equal(posts,1)
    console.log(JSON.stringify({batch_id:id,counts:counts(after),attempts:after.items.map(i=>i.attempts),
      retry_attempt:receipt.attempt_id, sibling_artifacts:sums.slice(0,4), outcome:after.items[2].error,
      alignment:'all 512 pixels checked',submissions:posts}))
  } finally { await browser.close() }
}
run().catch(err=>{console.error(err);process.exitCode=1})
