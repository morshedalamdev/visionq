import { useEffect, useState } from "react"
import { createRoot } from "react-dom/client"
import { Database, Layers, Monitor, RefreshCw, ScanLine } from "lucide-react"
import "@fontsource-variable/inter"
import { checkWorkspace, type WorkspaceState } from "./api/workspace"
import { Inspection } from "./Inspection"
import "./style.css"

function App() {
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
      <section className="inspection" aria-labelledby="inspection">
        <h2 id="inspection"><Layers />Inspection</h2>
        <Inspection />
        <footer>
          <Database size={16} />
          {state.status === "Ready"
            ? <>{state.fixture.label}<code>{state.fixture.id}</code></>
            : "Waiting for the development fixture"}
        </footer>
      </section>
    </main>
  </>
}

createRoot(document.getElementById("root")!).render(<App />)
