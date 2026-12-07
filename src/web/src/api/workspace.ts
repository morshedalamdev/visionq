export type WorkspaceState =
  | { status: "Checking" | "Unavailable" | "Database not ready" | "Fixture missing" }
  | { status: "Ready"; fixture: { id: string; label: string } }

export async function checkWorkspace(): Promise<WorkspaceState> {
  const signal = AbortSignal.timeout(8000)
  const ready = await fetch("/health/ready", { signal, cache: "no-store" })
  if (ready.status === 503) return { status: "Database not ready" }
  if (!ready.ok) throw new Error("Readiness check failed")
  const response = await fetch("/api/v1/dev/fixture", { signal, cache: "no-store" })
  if (response.status === 404) return { status: "Fixture missing" }
  if (!response.ok) throw new Error("Fixture check failed")
  const fixture = await response.json()
  if (typeof fixture?.id !== "string" || typeof fixture?.label !== "string") {
    throw new Error("Invalid fixture")
  }
  return { status: "Ready", fixture }
}
