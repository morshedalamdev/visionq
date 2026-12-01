import { useEffect, useState } from "react";
import { api } from "../api/client";
import { Icon } from "../components/Brand";
import { ErrorState } from "../components/AsyncState";

export interface SavedAnswer {
  id: string;
  evidence: {
    question: string;
    bundle: { evidence_kind: string };
    [key: string]: unknown;
  };
  evidence_sha256: string;
  stages: Record<
    string,
    { status?: string; verification_status?: string; [key: string]: unknown }
  >;
}

export function AgentAnswers({
  historyOnly = false,
}: {
  historyOnly?: boolean;
}) {
  const [questions, setQuestions] = useState<
    { id: string; question: string; evidence_kind?: string }[]
  >([]);
  const [kind, setKind] = useState("");
  const [selected, setSelected] = useState("");
  const [history, setHistory] = useState<
    { id: string; created_at: string; question?: string; status?: string }[]
  >([]);
  const [answer, setAnswer] = useState<SavedAnswer | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [oldestFirst, setOldestFirst] = useState(false);
  const [query, setQuery] = useState("");
  const [revision, setRevision] = useState(0);
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    setError(null);
    setLoading(true);
    let active = true;
    const questionsReady = historyOnly
      ? Promise.resolve()
      : api.agentQuestions().then((value) => {
          if (!active) return;
          setQuestions(value.questions);
          setKind(value.evidence_kind);
        });
    const historyReady = api.agentHistory().then((value) => {
      if (active) setHistory(value.items);
    });
    Promise.all([questionsReady, historyReady])
      .catch((reason) => {
        if (active) setError(reason);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [revision, historyOnly]);
  const [failedAction, setFailedAction] = useState("load");
  async function submit() {
    setBusy(true);
    setError(null);
    setAnswer(null);
    setFailedAction("generate");
    try {
      setAnswer(await api.agentAnswer(selected));
      setFailedAction("load");
      setHistory((await api.agentHistory()).items);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }
  async function reopen(id: string) {
    setFailedAction(id);
    setBusy(true);
    setError(null);
    setAnswer(null);
    try {
      setAnswer(await api.savedAnswer(id));
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }
  const visible = history
    .filter((item) =>
      (item.question ?? item.id)
        .toLowerCase()
        .includes(query.trim().toLowerCase()),
    )
    .sort((a, b) =>
      oldestFirst
        ? a.created_at.localeCompare(b.created_at)
        : b.created_at.localeCompare(a.created_at),
    );
  return (
    <section className="panel conversation">
      {loading && <p role="status">Loading workspace…</p>}
      {!historyOnly && !answer && !busy && (
        <div className="chat-welcome">
          <Icon name="MessagesSquare" />
          <h2>What would you like to explore?</h2>
          <p>Choose a question about the available evidence.</p>
        </div>
      )}
      {busy && (
        <p className="state-card" role="status">
          <span className="spinner" />
          Retrieving the answer and its evidence…
        </p>
      )}
      {error ? (
        <ErrorState
          error={error}
          retry={() => {
            if (failedAction === "load") setRevision((value) => value + 1);
            else if (failedAction === "generate") void submit();
            else void reopen(failedAction);
          }}
        />
      ) : null}
      {answer && (
        <article
          className="answer-thread"
          tabIndex={0}
          aria-label="Saved answer and supporting evidence"
        >
          <h3 className="user-message">{answer.evidence.question}</h3>
          <p>{answer.evidence.bundle.evidence_kind}</p>

          <p className="answer-status">
            {answer.stages.final?.status ??
              "Incomplete — no final answer persisted"}
          </p>
          {answer.stages.final?.status === "abstained" && (
            <p>The available evidence did not support an answer.</p>
          )}
          {answer.stages.final?.status === "partial" && (
            <p>Only the supported findings are shown below.</p>
          )}
          <p>{answer.stages.final?.verification_status}</p>
          <h4>Final supported claims</h4>
          <ClaimList stage={answer.stages.final} />
          <h4>Tools used</h4>
          <ol>
            {records(
              (answer.evidence.bundle as Record<string, unknown>).trace,
            ).map((t, i) => (
              <li key={i}>{String(t.tool).replaceAll("_", " ")}</li>
            ))}
          </ol>
          <details>
            <summary>Verification details</summary>
            <p>
              Saved answer <code>{answer.id}</code>
            </p>
            <pre>{JSON.stringify(answer.stages.final ?? {}, null, 2)}</pre>
          </details>
          <details>
            <summary>Original draft — unverified model output</summary>
            <ClaimList
              stage={answer.stages.original?.draft as Record<string, unknown>}
            />
            <pre>{JSON.stringify(answer.stages.original ?? {}, null, 2)}</pre>
          </details>
          {answer.stages.repair && (
            <details>
              <summary>Repair attempt — unverified model output</summary>
              <pre>{JSON.stringify(answer.stages.repair, null, 2)}</pre>
            </details>
          )}
          <details>
            <summary>Immutable evidence and tool trace</summary>
            <p>SHA-256: {answer.evidence_sha256}</p>
            <pre>{JSON.stringify(answer.evidence, null, 2)}</pre>
          </details>
        </article>
      )}
      {!historyOnly && (
        <div className="composer">
          <label>
            Suggested question
            <select
              value={selected}
              disabled={busy}
              onChange={(event) => setSelected(event.target.value)}
            >
              <option value="">Choose a supported question</option>
              {questions.map((q) => (
                <option key={q.id} value={q.id}>
                  {q.question}
                </option>
              ))}
            </select>
          </label>
          <div>
            <small>
              {questions.find((q) => q.id === selected)?.evidence_kind || kind}
            </small>
            <button
              className="action"
              disabled={!selected || busy}
              onClick={submit}
            >
              Generate answer ↑
            </button>
          </div>
        </div>
      )}
      <details open={historyOnly || undefined}>
        <summary>Answer history ({history.length})</summary>
        <label>
          Search saved answers
          <input
            type="search"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        </label>
        <label>
          Answer order
          <select
            value={oldestFirst ? "oldest" : "newest"}
            onChange={(e) => setOldestFirst(e.target.value === "oldest")}
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
          </select>
        </label>
        {visible.length ? (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Question</th>
                  <th>Status</th>
                  <th>Saved</th>
                </tr>
              </thead>
              <tbody>
                {visible.map((item) => (
                  <tr
                    key={item.id}
                    className={answer?.id === item.id ? "selected-row" : ""}
                  >
                    <td>
                      <button disabled={busy} onClick={() => reopen(item.id)}>
                        {item.question || "Reopen " + item.id}
                      </button>
                    </td>
                    <td>{item.status || "Incomplete"}</td>
                    <td>{new Date(item.created_at).toLocaleDateString()}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : (
          <p>{query ? "No matching answers." : "No saved answers yet."}</p>
        )}
      </details>
    </section>
  );
}

function records(value: unknown): Record<string, unknown>[] {
  return Array.isArray(value)
    ? value.filter((x) => x && typeof x === "object")
    : [];
}
function ClaimList({ stage }: { stage?: Record<string, unknown> }) {
  const numeric = records(stage?.numeric_claims),
    docs = records(stage?.document_claims);
  return (
    <div>
      {numeric.map((n, i) => (
        <p key={i}>
          {String(n.metric_name).replaceAll("_", " ")}:{" "}
          <strong>
            {String(n.value)} {String(n.unit)}
          </strong>
        </p>
      ))}
      {docs.map((d, i) => {
        const c = d.citation as Record<string, unknown> | undefined;
        return (
          <blockquote key={i}>
            {String(d.excerpt)}
            <footer>
              Source: {String(c?.title || d.reference)}
              {c?.section_title ? " · " + String(c.section_title) : ""}
            </footer>
          </blockquote>
        );
      })}
      {!numeric.length && !docs.length && <p>No supported claims recorded.</p>}
    </div>
  );
}
