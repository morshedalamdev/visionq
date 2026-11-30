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
  const [questions, setQuestions] = useState<{ id: string; question: string }[]>([]);
  const [kind, setKind] = useState("");
  const [selected, setSelected] = useState("");
  const [history, setHistory] = useState<{ id: string; created_at: string }[]>([]);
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
    <p>Development questions only. {kind || "Model route not configured."}</p>
    <label>Development question<select value={selected} onChange={(event) => setSelected(event.target.value)}>
      <option value="">Select a question</option>
      {questions.map((q) => <option key={q.id} value={q.id}>{q.question}</option>)}
    </select></label>
    <button disabled={!selected || busy} onClick={submit}>{busy ? "Working…" : "Generate answer"}</button>
    {error ? <ErrorState error={error} /> : null}
    <h3>Answer history</h3>
    {history.map((item) => <button key={item.id} disabled={busy} onClick={() => reopen(item.id)}>Reopen {item.id}</button>)}
    {answer && <article>
      <h3>{answer.evidence.question}</h3>
      <p>{answer.evidence.bundle.evidence_kind}</p>
      <p>{answer.stages.final?.status ?? "Incomplete — no final answer persisted"}</p>
      <p>{answer.stages.final?.verification_status}</p>
      <h4>Final supported claims</h4>
      <pre>{JSON.stringify(answer.stages.final ?? {}, null, 2)}</pre>
      <details><summary>Original draft — unverified model output</summary><pre>{JSON.stringify(answer.stages.original ?? {}, null, 2)}</pre></details>
      <details><summary>Repair attempt — unverified model output</summary><pre>{JSON.stringify(answer.stages.repair ?? {}, null, 2)}</pre></details>
      <details><summary>Immutable evidence and tool trace</summary><p>SHA-256: {answer.evidence_sha256}</p><pre>{JSON.stringify(answer.evidence, null, 2)}</pre></details>
    </article>}
  </section>;
}
