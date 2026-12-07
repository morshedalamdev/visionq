import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import { ArrowUp, Database, Layers, MessageSquare, MessagesSquare, Monitor, RefreshCw, ScanLine } from "lucide-react"
import "@fontsource-variable/inter"
import { checkWorkspace, type WorkspaceState } from "./api/workspace"
import { Timber } from "./Timber"
import "./style.css"

function App() {
  const [view, setView] = useState("inspection")
  const [state, setState] = useState<WorkspaceState>({ status: "Checking" })
  async function refresh() {
    setState({ status: "Checking" })
    try {
      setState(await checkWorkspace())
    } catch {
      setState({ status: "Unavailable" })
    }
  }
  useEffect(() => { void refresh() }, [])

  return <>
    <header>
      <div className="brand"><ScanLine size={30} strokeWidth={2.5} />VisionQ</div>
      <span className="environment"><Monitor size={16} />Local development</span>
    </header>
    <main>
      <div className="title">
        <h1>Workspace</h1>
        <div className="status" role="status">
          <i className={state.status === "Ready" ? "ready" : ""} />
          {state.status}
          <button onClick={refresh} disabled={state.status === "Checking"} aria-label="Refresh workspace status">
            <RefreshCw size={15} />
          </button>
        </div>
      </div>
      <nav aria-label="Workspace view">
        {["inspection", "chat"].map(name =>
          <button key={name} aria-pressed={view === name} onClick={() => setView(name)}>{name}</button>
        )}
      </nav>
      <div className="panels" data-view={view}>
        <section className="inspection" aria-labelledby="inspection">
          <h2 id="inspection"><Layers />Inspection<span className="badge">Preview</span></h2>
          <div className="center">
            <Timber />
            <h3>Timber inspection</h3>
            <p>This area will show your photos and knot detections. Uploads are disabled in this preview.</p>
          </div>
          <footer>
            <Database size={16} />
            {state.status === "Ready"
              ? <>{state.fixture.label}<code>{state.fixture.id}</code></>
              : "Waiting for the development fixture"}
          </footer>
        </section>
        <section className="chat" aria-labelledby="chat">
          <h2 id="chat"><MessageSquare />Chat</h2>
          <div className="center">
            <div className="bubble"><MessagesSquare size={32} strokeWidth={1.6} /></div>
            <h3>Ask about VisionQ</h3>
            <p>Chat will answer questions about inspection and results using VisionQ help.</p>
          </div>
          <div className="composer">
            <input disabled aria-label="Chat unavailable" placeholder="Chat is disabled in preview" />
            <button disabled aria-label="Send message"><ArrowUp size={19} /></button>
          </div>
        </section>
      </div>
    </main>
  </>
}

createRoot(document.getElementById("root")!).render(<App />)
