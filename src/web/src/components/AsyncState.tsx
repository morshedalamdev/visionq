export function LoadingState({ label = "Loading" }: { label?: string }) {
  return (
    <div className="state-card" role="status">
      <span className="spinner" aria-hidden="true" />
      {label}
    </div>
  );
}

export function ErrorState({
  error,
  retry,
}: {
  error: unknown;
  retry?: () => void;
}) {
  const status =
    error && typeof error === "object" && "status" in error
      ? error.status
      : null;
  const message =
    status === 401 || status === 403
      ? "Access was denied. Check your operator token."
      : status === 404
        ? "This item is unavailable."
        : "The request could not be completed. Please try again.";
  return (
    <div className="state-card state-error" role="alert">
      <strong>Unable to complete request</strong>
      <span>{message}</span>
      {retry ? <button onClick={retry}>Retry</button> : null}
    </div>
  );
}

export function EmptyState({ children }: { children: React.ReactNode }) {
  return <div className="state-card state-empty">{children}</div>;
}

export function Badge({ value }: { value: string }) {
  return (
    <span className={`badge badge-${value.toLowerCase().replaceAll("_", "-")}`}>
      {value.replaceAll("_", " ")}
    </span>
  );
}
