import { AgentAnswers } from "./AgentAnswers";
export function Evidence() {
  return (
    <section className="assistant-work">
      <header className="page-header panel-heading">
        <div>
          <h1>AI Assistant</h1>
          <p>Explore inspection results and the sources behind them.</p>
        </div>
        <a href="#app/history/answers">Saved answers →</a>
      </header>
      <AgentAnswers />
    </section>
  );
}
