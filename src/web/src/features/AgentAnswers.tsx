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
        });
    const historyReady = !historyOnly
      ? Promise.resolve()
      : api.agentHistory().then((value) => {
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
      setSelected("");
      setFailedAction("load");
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
      {answer && (
        <button
          disabled={busy}
          onClick={() => {
            setAnswer(null);
            setSelected("");
            setError(null);
          }}
        >
          {historyOnly ? "Back to saved answers" : "New conversation"}
        </button>
      )}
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

          <p className="answer-status">
            {statusLabel(answer.stages.final?.status)}
          </p>
          {answer.stages.final?.status === "abstained" && (
            <p>The available evidence did not support an answer.</p>
          )}
          {answer.stages.final?.status === "partial" && (
            <p>
              The evidence supports the findings below. Other parts of the
              answer could not be confirmed.
            </p>
          )}
          <ClaimList stage={answer.stages.final} />
          {records(answer.stages.final?.unresolved).map((item, i) => (
            <p key={i}>
              Could not confirm:{" "}
              {String(
                item.reason || "the source did not support this claim",
              ).replaceAll("_", " ")}
              .
            </p>
          ))}
          <details>
            <summary>Advanced technical details</summary>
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
          </details>
        </article>
      )}
      {!historyOnly && (
        <div className="composer">
          <div className="suggestions" aria-label="Suggested questions">
            {questions.map((q) => (
              <button
                disabled={busy}
                key={q.id}
                aria-pressed={selected === q.id}
                onClick={() => setSelected(q.id)}
              >
                {q.question}
              </button>
            ))}
          </div>
          {!loading && !questions.length && (
            <p>No questions are available right now.</p>
          )}
          <div className="message-input">
            <span>
              {questions.find((q) => q.id === selected)?.question ||
                "Choose a suggested question"}
            </span>
            <button
              className="action"
              disabled={!selected || busy}
              onClick={submit}
            >
              Send question
            </button>
          </div>
        </div>
      )}
      {historyOnly && !answer && (
        <section>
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
                    <tr key={item.id}>
                      <td>
                        <button disabled={busy} onClick={() => reopen(item.id)}>
                          {item.question || "Open saved answer"}
                        </button>
                      </td>
                      <td>{statusLabel(item.status)}</td>
                      <td>{new Date(item.created_at).toLocaleDateString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p>{query ? "No matching answers." : "No saved answers yet."}</p>
          )}
        </section>
      )}
    </section>
  );
}

function statusLabel(status?: string) {
  return (
    (
      {
        answered: "Verified answer",
        partial: "Partially supported answer",
        abstained: "Insufficient evidence",
        clarification: "Clarification needed",
      } as Record<string, string>
    )[status ?? ""] ?? "Unable to complete the request"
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
          {n.metric_name === "predicted_box_count"
            ? "The inspection recorded "
            : String(n.metric_name).replaceAll("_", " ") + " · "}
          <strong>
            {String(n.value)}{" "}
            {n.metric_name === "predicted_box_count"
              ? "potential defect regions."
              : String(n.unit)}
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
