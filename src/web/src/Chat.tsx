import { useEffect, useRef, useState } from "react"

type Turn = { id: string; question: string; answer: string; outcome: string }
type Pending = { text: string; key: string }
const api = "/api/v1/conversations"
const conversation = "visionq.conversation"
const delivery = "visionq.delivery"

async function request(url: string, options?: RequestInit) {
  const response = await fetch(url, options)
  if (!response.ok) throw new Error("Chat request failed")
  return response.json()
}

// A bookmarked workspace opens the same saved conversation in a fresh tab.
const bookmarked = new URL(location.href).searchParams.get("conversation")
if (bookmarked && bookmarked !== sessionStorage.getItem(conversation)) {
  sessionStorage.setItem(conversation, bookmarked)
  sessionStorage.removeItem(delivery)
}

export function Chat({ results }: { results: () => void }) {
  const [turns, setTurns] = useState<Turn[]>([])
  const [text, setText] = useState("")
  const [pending, setPending] = useState<Pending | null>(() => JSON.parse(sessionStorage.getItem(delivery) || "null"))
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState(false)
  const [sending, setSending] = useState(false)
  const lock = useRef(false)
  async function load() {
    setLoading(true)
    try {
      const id = sessionStorage.getItem(conversation)
      if (id) setTurns((await request(api + "/" + id)).turns)
      setLoadError(false)
    } catch { setLoadError(true) }
    finally { setLoading(false) }
  }
  useEffect(() => { void load() }, [])
  async function send(question: string) {
    if (lock.current || !question.trim() || loadError || loading) return
    lock.current = true
    setSending(true)
    const attempt = pending ?? { text: question.trim(), key: crypto.randomUUID() }
    setPending(attempt)
    sessionStorage.setItem(delivery, JSON.stringify(attempt))
    try {
      let id = sessionStorage.getItem(conversation)
      if (!id) {
        id = String((await request(api, { method: "POST" })).id)
        sessionStorage.setItem(conversation, id)
        const url = new URL(location.href)
        url.searchParams.set("conversation", id)
        history.replaceState(null, "", url)
      }
      const turn: Turn = await request(api + "/" + id + "/messages", {
        method: "POST", headers: { "Content-Type": "application/json", "Idempotency-Key": attempt.key },
        body: JSON.stringify({ text: attempt.text }),
      })
      setTurns(old => old.some(t => t.id === turn.id) ? old : [...old, turn])
      setPending(null)
      sessionStorage.removeItem(delivery)
      setText("")
    } catch { /* Keep the original text and key until delivery is confirmed. */ }
    finally { lock.current = false; setSending(false) }
  }
  return <>
    <button className="chat-action" onClick={results}>View inspection results</button>
    <ol className="turns" aria-label="Conversation">{turns.map(turn =>
      <li key={turn.id}><strong>{turn.question}</strong><p>{turn.answer}</p>
        {["invalid_response", "unavailable"].includes(turn.outcome) &&
          <button disabled={!!pending || sending || loading || loadError} onClick={() => void send(turn.question)}>Try as a new message</button>}
      </li>)}</ol>
    {loadError && <p role="alert">Could not reopen Chat. <button onClick={load}>Reload conversation</button></p>}
    {pending && !sending && <p role="alert">Delivery unconfirmed. Retry to check the saved outcome.</p>}
    <form className="composer" onSubmit={e => { e.preventDefault(); void send(pending?.text ?? text) }}>
      <textarea id="question" aria-label="Chat question" maxLength={2048} placeholder="Ask about VisionQ"
        disabled={!!pending} value={pending?.text ?? text} onChange={e => setText(e.target.value)} />
      <button disabled={loading || loadError || sending || !(pending || text.trim())}>
        {sending ? "Sending…" : pending ? "Retry delivery" : "Send"}
      </button>
    </form>
  </>
}
