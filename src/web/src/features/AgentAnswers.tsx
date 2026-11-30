import { useEffect, useState } from "react";
import { api } from "../api/client";
import { ErrorState } from "../components/AsyncState";

export interface SavedAnswer {
  id: string;
  evidence: { question: string; bundle: { evidence_kind: string }; [key: string]: unknown };
  evidence_sha256: string;
  stages: Record<string, { status?: string; verification_status?: string; [key: string]: unknown }>;
}

export function AgentAnswers() {
  const [questions, setQuestions] = useState<{ id: string; question: string; evidence_kind?: string }[]>([]);
  const [kind, setKind] = useState("");
  const [selected, setSelected] = useState("");
  const [history, setHistory] = useState<{ id: string; created_at: string; question?: string; status?: string }[]>([]);
  const [answer, setAnswer] = useState<SavedAnswer | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    api.agentQuestions().then((value) => {
      setQuestions(value.questions); setKind(value.evidence_kind);
    }).catch(setError);
    api.agentHistory().then((value) => setHistory(value.items)).catch(setError);
  }, []);
  async function submit() {
    setBusy(true); setError(null); setAnswer(null);
    try {
      setAnswer(await api.agentAnswer(selected));
      setHistory((await api.agentHistory()).items);
    } catch (err) { setError(err); }
    finally { setBusy(false); }
  }
  async function reopen(id: string) {
    setBusy(true); setError(null); setAnswer(null);
    try { setAnswer(await api.savedAnswer(id)); }
    catch (err) { setError(err); }
    finally { setBusy(false); }
  }
  return <section className="panel">
    <h2>Saved agent answers</h2>
    <p>Question scope · {questions.find(q => q.id === selected)?.evidence_kind || kind || "Model route not configured."}</p>
    <label>Development question<select value={selected} onChange={(event) => setSelected(event.target.value)}>
      <option value="">Select a question</option>
      {questions.map((q) => <option key={q.id} value={q.id}>{q.question}</option>)}
    </select></label>
    <button disabled={!selected || busy} onClick={submit}>{busy ? "Working…" : "Generate answer"}</button>
    {error ? <ErrorState error={error} /> : null}
    <h3>Answer history</h3>
    {history.map((item) => <button key={item.id} disabled={busy} onClick={() => reopen(item.id)}>{item.question ? item.question + " · " + (item.status || "Incomplete") + " · " + new Date(item.created_at).toLocaleString() : "Reopen " + item.id}</button>)}
    {answer && <article>
      <h3>{answer.evidence.question}</h3>
      <p>{answer.evidence.bundle.evidence_kind}</p>
      <p>Saved answer ID <code>{answer.id}</code></p>
      <p>{answer.stages.final?.status ?? "Incomplete — no final answer persisted"}</p>
      <p>{answer.stages.final?.verification_status}</p>
      <h4>Final supported claims</h4>
      <ClaimList stage={answer.stages.final} />
      <h4>Tools used</h4>
      <ol>{records((answer.evidence.bundle as Record<string, unknown>).trace).map((t,i)=><li key={i}>{String(t.tool).replaceAll("_"," ")}</li>)}</ol>
      <details><summary>Verification details</summary><pre>{JSON.stringify(answer.stages.final ?? {}, null, 2)}</pre></details>
      <details><summary>Original draft — unverified model output</summary><ClaimList stage={answer.stages.original?.draft as Record<string, unknown>} /><pre>{JSON.stringify(answer.stages.original ?? {}, null, 2)}</pre></details>
      {answer.stages.repair && <details><summary>Repair attempt — unverified model output</summary><pre>{JSON.stringify(answer.stages.repair, null, 2)}</pre></details>}
      <details><summary>Immutable evidence and tool trace</summary><p>SHA-256: {answer.evidence_sha256}</p><pre>{JSON.stringify(answer.evidence, null, 2)}</pre></details>
    </article>}
  </section>;
}

function records(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value) ? value.filter(x => x && typeof x === "object") : [];
}
function ClaimList({stage}: {stage?: Record<string, unknown>}) {
  const numeric = records(stage?.numeric_claims), docs = records(stage?.document_claims);
  return <div>{numeric.map((n,i)=><p key={i}>{String(n.metric_name).replaceAll("_"," ")}: <strong>{String(n.value)} {String(n.unit)}</strong></p>)}
    {docs.map((d,i)=>{const c=d.citation as Record<string,unknown> | undefined;return <blockquote key={i}>{String(d.excerpt)}<footer>Source: {String(c?.title || d.reference)}{c?.section_title ? " · "+String(c.section_title) : ""}</footer></blockquote>;})}
    {!numeric.length && !docs.length && <p>No supported claims recorded.</p>}</div>;
}
