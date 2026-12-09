import { useEffect, useRef, useState } from "react"
import { fileLimit, KeyConflict, submitBatch, timberDefects, type Defect } from "./api/batches"

import { Results } from "./Results"

const accept = "image/jpeg,image/png,.jpg,.jpeg,.png"
type Entry = { id: string; file: File; url: string; error: string }
async function inspect(file: File) {
  if (file.size > fileLimit) return "File exceeds 10 MiB. Resize or replace it."
  const bytes = new Uint8Array(await file.arrayBuffer())
  if (bytes[0] === 0x89 && bytes[1] === 0x50) {
    const view = new DataView(bytes.buffer)
    for (let pos = 8; pos + 12 <= bytes.length; pos += 12 + view.getUint32(pos)) {
      const tag = String.fromCharCode(...bytes.subarray(pos + 4, pos + 8))
      if (tag === "acTL") return "Replace the animation with a still PNG or JPEG."
      if (tag === "IDAT") break
    }
  } else if (!(bytes[0] === 255 && bytes[1] === 216)) return "Choose a still JPEG or PNG."
  const bitmap = await createImageBitmap(file)
  const { width, height } = bitmap
  bitmap.close()
  return width > 4096 || height > 4096 || width * height > 13_000_000
    ? "Resize to at most 4,096 pixels per axis and 13 million pixels total." : ""
}

export function Inspection({ choose }: { choose: boolean }) {
  const currentId = () => new URL(location.href).searchParams.get("batch") ?? ""
  const [batchId, setBatchId] = useState(currentId)
  const [enteredId, setEnteredId] = useState("")
  useEffect(() => {
    const restore = () => { setBatchId(currentId()); setMessage("") }
    window.addEventListener("popstate", restore)
    return () => window.removeEventListener("popstate", restore)
  }, [])
  function navigate(id: string) {
    const url = new URL(location.href)
    if (id) url.searchParams.set("batch", id)
    else url.searchParams.delete("batch")
    url.hash = ""
    history.pushState(null, "", url)
    setBatchId(id)
    setMessage("")
  }
  const [defect, setDefect] = useState<Defect | "">("")
  const [items, setItems] = useState<Entry[]>([])
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState("")
  const key = useRef("")
  const urls = useRef(new Set<string>())
  const picker = useRef<HTMLInputElement>(null)
  const replacement = useRef<HTMLInputElement>(null)
  const target = useRef("")
  useEffect(() => () => { for (const url of urls.current) URL.revokeObjectURL(url) }, [])
  function edited() { key.current = ""; setMessage("") }
  function release(item: Entry) {
    URL.revokeObjectURL(item.url)
    urls.current.delete(item.url)
  }
  async function add(files: File[], position?: string) {
    if (!files.length || busy) return
    setBusy(true)
    edited()
    const added: Entry[] = []
    for (const file of files) {
      const error = await inspect(file).catch(() => "Cannot read this image. Replace it with a still JPEG or PNG.")
      const url = error ? "" : URL.createObjectURL(file)
      if (url) urls.current.add(url)
      added.push({ id: crypto.randomUUID(), file, url, error })
    }
    if (position) {
      const old = items.find(item => item.id === position)!
      release(old)
      setItems(items.map(item => item === old ? added[0] : item))
    } else setItems([...items, ...added])
    setBusy(false)
  }
  const excess = Math.max(0, items.length - 25)
  const blocked = busy || !defect || !items.length || excess > 0 || items.some(i => i.error)
  async function submit() {
    if (blocked || !defect) return
    setBusy(true)
    key.current ||= crypto.randomUUID()
    try {
      const id = await submitBatch(defect, items.map(i => i.file), key.current)
      items.forEach(release)
      setItems([])
      key.current = ""
      navigate(id)
      setMessage(`Batch ${id} accepted.`)
    } catch (error) {
      if (error instanceof KeyConflict) key.current = ""
      setMessage(error instanceof Error ? error.message : "Submission failed. Try again.")
    } finally { setBusy(false) }
  }
  if (batchId) return <div className="batch-view">
    {message && <p role="status">{message}</p>}
    <Results key={batchId} id={batchId} />
    <button onClick={() => navigate("")}>New inspection</button>
  </div>
  return <fieldset className="review" disabled={busy}>
    <label>Defect type <select value={defect} onChange={e => { edited(); setDefect(e.target.value as Defect) }}>
      <option value="">Choose a defect</option><option value="live_knot">Live knot</option><option value="dead_knot">Dead knot</option>
    </select></label>
    <p>Sawn timber. {defect && timberDefects[defect]}</p>
    <div className="drop" onDragOver={e => e.preventDefault()} onDrop={e => { e.preventDefault(); void add(Array.from(e.dataTransfer.files)) }}>
      <button onClick={() => picker.current?.click()}>Choose images</button> or drop JPEG and PNG files here
      <p>1–25 still images · 10 MiB each · 128 MiB per submission</p>
    </div>
    <input hidden type="file" ref={picker} multiple accept={accept} onChange={e => { void add(Array.from(e.target.files ?? [])); e.target.value = "" }} />
    <input hidden type="file" ref={replacement} accept={accept} onChange={e => { void add(Array.from(e.target.files ?? []), target.current); e.target.value = "" }} />
    <strong aria-live="polite">{items.length} selected</strong>
    {excess > 0 && <p role="alert">Remove {excess} {excess === 1 ? "image" : "images"} to submit.</p>}
    <ol>{items.map(item => <li key={item.id}>
      {item.url && <img src={item.url} alt="" />} <span>{item.file.name}</span>
      <button aria-label={'Replace ' + item.file.name} onClick={() => { target.current = item.id; replacement.current?.click() }}>Replace</button>
      <button aria-label={'Remove ' + item.file.name} onClick={() => { edited(); release(item); setItems(items.filter(i => i !== item)) }}>Remove</button>
      {item.error && <p role="alert">{item.error}</p>}
    </li>)}</ol>
    <button className="submit" disabled={blocked} onClick={submit}>Submit</button>
    <p role="status">{busy ? "Working…" : message}</p>
    <form className="open-batch" onSubmit={e => { e.preventDefault(); if (enteredId.trim()) navigate(enteredId.trim()) }}>
      {choose && <p role="status">Choose a saved batch to view its results.</p>}
      <label>Saved batch ID <input value={enteredId} onChange={e => setEnteredId(e.target.value)} /></label>
      <button disabled={!enteredId.trim()}>Open batch</button>
    </form>
  </fieldset>
}
