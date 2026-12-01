import { AgentAnswers } from "./AgentAnswers";
import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { AgentFixture } from "../api/types";
import { Badge, ErrorState, LoadingState } from "../components/AsyncState";

export function Evidence() {
  const [fixture, setFixture] = useState<AgentFixture | null>(null);
  const [error, setError] = useState<unknown>(null);

  useEffect(() => {
    api.agentFixture().then(setFixture).catch(setError);
  }, []);

  return (
    <section>
      <header className="page-header">
        <div>
          <span className="eyebrow">Evidence workspace</span>
          <h1>AI Assistant</h1>
          <p>
            Ask a supported question and review the sources behind the answer.
          </p>
        </div>
      </header>
      <AgentAnswers />
      {error ? <ErrorState error={error} /> : null}
      {!fixture && !error ? <LoadingState /> : null}
      {fixture ? (
        <details className="panel">
          <summary>
            Example evidence and tool trace · presentation fixture
          </summary>
          <div className="evidence-layout">
            <article className="panel answer-panel">
              <div className="panel-heading">
                <div>
                  <Badge value={fixture.evidence_kind} />
                  <h2>{fixture.question}</h2>
                </div>
                <Badge value={fixture.status} />
              </div>
              <p>{fixture.answer}</p>
              <small>{fixture.verification_status}</small>
              <h3>Numeric claims</h3>
              {fixture.numeric_claims.map((claim, index) => (
                <pre key={index}>{JSON.stringify(claim, null, 2)}</pre>
              ))}
              <h3>Document citations</h3>
              {fixture.citations.map((citation, index) => (
                <pre key={index}>{JSON.stringify(citation, null, 2)}</pre>
              ))}
            </article>
            <aside className="panel trace-panel">
              <h2>Tool trace</h2>
              {fixture.tool_trace.map((trace, index) => (
                <pre key={index}>{JSON.stringify(trace, null, 2)}</pre>
              ))}
              <h2>Answer history</h2>
              <p>
                This M4 fixture is not stored as a live answer. Saved agent
                history appears above.
              </p>
            </aside>
          </div>
        </details>
      ) : null}
    </section>
  );
}
