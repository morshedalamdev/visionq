import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import "./styles.css";

function OperatorDashboard() {
  const [ready, setReady] = useState(Boolean((import.meta.env.DEV && import.meta.env.VITE_API_TOKEN) || sessionStorage.getItem("visionq-operator-token")));
  if (ready) return <App onSignOut={import.meta.env.DEV && import.meta.env.VITE_API_TOKEN ? undefined : () => {
    sessionStorage.removeItem("visionq-operator-token");
    setReady(false);
  }} />;
  return <main><h1>VisionQ operator access</h1><form onSubmit={event => {
    event.preventDefault();
    const value = new FormData(event.currentTarget).get("credential");
    if (typeof value === "string" && value.trim()) {
      sessionStorage.setItem("visionq-operator-token", value.trim());
      setReady(true);
    }
  }}><label>Operator token <input type="password" name="credential" required /></label><button>Open dashboard</button></form></main>;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <OperatorDashboard />
  </StrictMode>,
);
