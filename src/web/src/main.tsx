import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import { Database, Layers, MessageSquare, Monitor, RefreshCw, ScanLine } from "lucide-react"
import "@fontsource-variable/inter"
import { checkWorkspace, type WorkspaceState } from "./api/workspace"
import { Inspection } from "./Inspection"
import { Chat } from "./Chat"
import "./style.css"

function App() {
  const [view, setView] = useState(sessionStorage.getItem("visionq.view") || "inspection")
  function switchView(name: string) {
    sessionStorage.setItem("visionq.view", name)
    setView(name)
  }
  const [choose, setChoose] = useState(false)
  function results() {
    const batch = new URL(location.href).searchParams.get("batch")
    setChoose(!batch)
    switchView("inspection")
    requestAnimationFrame(() => {
      const target = document.getElementById(location.hash.slice(1)) ?? document.querySelector<HTMLElement>(batch ? ".results h3" : ".open-batch input")
      target?.focus()
      target?.scrollIntoView({block: "center"})
    })
  }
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
          <button key={name} aria-pressed={view === name} onClick={() => switchView(name)}>{name}</button>
        )}
      </nav>
      <div className="panels" data-view={view}>
        <section className="inspection" aria-labelledby="inspection">
          <h2 id="inspection"><Layers />Inspection</h2>
          <button className="chat-action" onClick={() => { switchView("chat"); requestAnimationFrame(() => document.getElementById("question")?.focus()) }}>Ask for help</button>
          <Inspection choose={choose} />
          <footer>
            <Database size={16} />
            {state.status === "Ready"
              ? <>{state.fixture.label}<code>{state.fixture.id}</code></>
              : "Waiting for the development fixture"}
          </footer>
        </section>
        <section className="chat" aria-labelledby="chat">
          <h2 id="chat"><MessageSquare />Chat</h2>
          <Chat results={results} />
        </section>
      </div>
    </main>
  </>
}

createRoot(document.getElementById("root")!).render(<App />)
