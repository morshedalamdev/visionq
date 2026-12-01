// The browser's history entry keeps the selected group on reload and back navigation.
export function openInspectionGroup(runId: string) {
  history.pushState({ inspectionGroup: runId }, "", "#app/inspection/run");
  window.dispatchEvent(new HashChangeEvent("hashchange"));
}
