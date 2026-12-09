import { useEffect, useState } from "react"

type Item = {
  id: string; filename: string; state: string; original: string; overlay: string | null
  attempt_id: string; retrying: boolean; can_retry: boolean; error: string | null
  detections: { label: string; score: number; xyxy: number[] }[]
}
type Batch = {
  defect_type: string; submitted: number; finished: number; processed: number; failed: number
  images_with_detections: number; total_detections: number; completion: string; items: Item[]
}
const reasons: Record<string, string> = {
  fixture_failure: "The fixture detector failed during processing.",
  lease_exhausted: "Processing stopped before the worker could save a result.",
  unsupported_dimensions_or_animation: "The image exceeds the dimension limits or contains animation.",
  unreadable_image: "The image could not be decoded.",
}

export function Results({ id }: { id: string }) {
  const [selected, setSelected] = useState(location.hash.slice(1))
  useEffect(() => {
    const restore = () => setSelected(location.hash.slice(1))
    window.addEventListener("hashchange", restore)
    return () => window.removeEventListener("hashchange", restore)
  }, [])
  const [batch, setBatch] = useState<Batch>()
  const [error, setError] = useState("")
  const [pending, setPending] = useState("")
  const [revision, refresh] = useState(0)
  const url = "/api/v1/batches/" + encodeURIComponent(id)
  useEffect(() => {
    const controller = new AbortController()
    let timer: ReturnType<typeof setTimeout>
    async function load() {
      try {
        const response = await fetch(url, { cache: "no-store", signal: controller.signal })
        if (!response.ok) throw new Error(response.status === 404 ? "Batch not found." : "Could not load saved results.")
        const saved: Batch = await response.json()
        if (controller.signal.aborted) return
        setBatch(saved)
        setError("")
        if (saved.finished < saved.submitted) timer = setTimeout(load, 750)
      } catch (e) {
        if (!controller.signal.aborted) setError(e instanceof Error ? e.message : "Could not load saved results.")
      }
    }
    void load()
    return () => { controller.abort(); clearTimeout(timer) }
  }, [url, revision])
  async function retry(item: Item) {
    setPending(item.id)
    try {
      const response = await fetch(url + "/items/" + item.id + "/retry", {
        method: "POST", headers: { "Idempotency-Key": item.attempt_id },
      })
      if (!response.ok) throw new Error("Retry unavailable. Refresh to check the saved item.")
      refresh(n => n + 1)
    } catch (e) {
      setError(e instanceof Error ? e.message : "Retry could not be confirmed.")
    } finally { setPending("") }
  }
  return <div className="results">
    <h3 tabIndex={-1}>Inspection results</h3><p>Batch {id}</p>
    {error && <p role="alert">{error} <button onClick={() => refresh(n => n + 1)}>Refresh results</button></p>}
    {!batch && !error && <p role="status">Loading batch…</p>}
    {batch && <>
      <h4>{batch.defect_type === "live_knot" ? "Live knot" : "Dead knot"}</h4>
      <strong role="status">{batch.finished} of {batch.submitted} finished · {batch.completion.replaceAll("_", " ")}</strong>
      <progress value={batch.finished} max={batch.submitted} aria-label="Inspection progress" />
      <dl>{Object.entries({Submitted: batch.submitted, Processed: batch.processed, Failed: batch.failed,
        "Images with detections": batch.images_with_detections, "Total detections": batch.total_detections}).map(([k,v]) =>
          <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <ol>{batch.items.map(item => <li key={item.id} tabIndex={-1} id={"image-" + item.id} aria-current={selected === "image-" + item.id || undefined}><h4><a href={"#image-" + item.id}>{item.filename}</a></h4>
        <p>{item.retrying ? "Retrying" : item.state}</p>
        <div className="views">{[[item.original, "Original"], [item.overlay, "Overlay"]].map(([src, label]) =>
          src && <figure key={label}><a href={src} target="_blank" rel="noreferrer">
            <img src={src} alt={label + " of " + item.filename} /></a><figcaption>{label}</figcaption></figure>)}</div>
        {item.state === "processed" && (item.detections.length ? <ul>{item.detections.map((d,i) =>
          <li key={i}>{d.label.replace("_", " ")} · score {d.score.toFixed(2)}</li>)}</ul> : <p>No detections found</p>)}
        {item.state === "failed" && <p>{reasons[item.error ?? ""] ?? "Processing failed."} {item.can_retry
          ? "Retry this image using its saved original." : "Replace the file and submit a new batch."}</p>}
        {item.can_retry && <button disabled={!!pending} onClick={() => retry(item)}>Retry {item.filename}</button>}
      </li>)}</ol>
    </>}
  </div>
}
