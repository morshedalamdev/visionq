import { StrictMode, useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { api } from "./api/client";
import { Brand } from "./components/Brand";
import { ErrorState } from "./components/AsyncState";
import { Landing } from "./features/Landing";
import "./styles.css";

const tokenKey = "visionq-operator-token";
const devAccess =
  import.meta.env.DEV && Boolean(import.meta.env.VITE_API_TOKEN);

function Site() {
  const [hash, setHash] = useState(location.hash);
  const [ready, setReady] = useState(
    devAccess || Boolean(sessionStorage.getItem(tokenKey)),
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  useEffect(() => {
    const navigate = () => setHash(location.hash);
    window.addEventListener("hashchange", navigate);
    return () => window.removeEventListener("hashchange", navigate);
  }, []);
  useEffect(() => {
    if (!hash.startsWith("#app/"))
      document.title = "VisionQ · Surface inspection";
    else if (!ready) document.title = "Operator access · VisionQ";
  }, [hash, ready]);
  async function enter(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const token = String(
      new FormData(event.currentTarget).get("credential") ?? "",
    ).trim();
    if (!token || busy) return;
    sessionStorage.setItem(tokenKey, token);
    setBusy(true);
    setError(null);
    try {
      await api.datasets();
      setReady(true);
    } catch (failure) {
      sessionStorage.removeItem(tokenKey);
      setError(failure);
    } finally {
      setBusy(false);
    }
  }
  if (!hash.startsWith("#app/")) return <Landing />;
  if (ready)
    return (
      <App
        route={hash.slice(5)}
        onSignOut={
          devAccess
            ? undefined
            : () => {
                sessionStorage.removeItem(tokenKey);
                setReady(false);
                setError(null);
                location.hash = "";
              }
        }
      />
    );
  return (
    <div className="access">
      <header className="mast">
        <Brand />
      </header>
      <main className="panel access-card">
        <p className="kicker">Private workspace</p>
        <h1>Open dashboard</h1>
        <p>Enter your operator token to access inspection records and tools.</p>
        <form onSubmit={enter}>
          <label>
            Operator token
            <input
              autoFocus
              type="password"
              name="credential"
              required
              autoComplete="off"
            />
          </label>
          <button className="action" disabled={busy}>
            {busy ? "Checking access…" : "Continue to dashboard"}
          </button>
        </form>
        {error ? <ErrorState error={error} /> : null}
        <a href="#">Return to home</a>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Site />
  </StrictMode>,
);
