import { metricLabel, metricValue } from "../components/metricLabels";
import { defectCategories } from "../api/defectCategories";

// Show complete passages or withhold them. Removing fragments could change a quotation's meaning.
// The service must separately authorize which sources an operator can retrieve.
export function operatorText(value: unknown): string | undefined {
  if (typeof value !== "string" || !value.trim()) return;
  const internal =
    /[{}`]|\[\s*(?:["{\d-])|\b[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}\b|\b[\da-f]{32,}\b|\b(?:ssh|scp|sudo|kubectl|docker|curl|localhost|checkpoint|sha[- ]?256|uuid|json|mcp|payload|api token|api key|connection string|connection info|azure|virtual machine|backend configuration|hostname|postgres(?:ql)?|kubernetes|infrastructure|gateway|credentials|server|tool trace)\b|(?:https?|ssh):\/\/|[\w.-]+@[\w.-]+|\b(?:\d{1,3}\.){3}\d{1,3}\b|\b[A-Z][A-Z0-9]+_[A-Z0-9_]+\b|(?:^|\s)\/(?:home|users|etc|var|mnt|opt|root)\//i;
  return internal.test(value) ? undefined : value.trim();
}

function obj(value: unknown) {
  return value && typeof value === "object"
    ? (value as Record<string, unknown>)
    : {};
}
export function claimText(claim: Record<string, unknown>): string | undefined {
  if (
    typeof claim.metric_name !== "string" ||
    typeof claim.value !== "number" ||
    !Number.isFinite(claim.value)
  )
    return;
  const [name, change] = claim.metric_name.split(".");
  const label = metricLabel(name);
  if (!label || typeof claim.unit !== "string") return;
  const basis = obj(claim.basis);
  const filter =
    obj(basis.filters).class_id ??
    obj(obj(basis.left).scope).class_id ??
    obj(basis.scope).class_id;
  const category =
    typeof filter === "number" ? defectCategories[filter] : undefined;
  if (filter != null && !category) return;
  const scope = category ? " (" + category + ")" : "";
  const amount =
    change === "absolute_delta" && claim.unit === "fraction"
      ? metricValue(claim.value * 100, "percentage_points")
      : metricValue(claim.value, claim.unit);
  if (change) {
    const changes: Record<string, string> = {
      absolute_delta: "Difference",
      relative_delta: "Relative change",
      percentage_point_delta: "Percentage-point change",
    };
    if (!Object.hasOwn(changes, change)) return;
    return (
      changes[change] +
      " from the first group to the second for " +
      label.toLowerCase() +
      scope +
      ": " +
      amount +
      "."
    );
  }
  const denominator =
    typeof basis.denominator_name === "string"
      ? metricLabel(basis.denominator_name)
      : undefined;
  const context =
    denominator && typeof basis.denominator_value === "number"
      ? " " + denominator + ": " + basis.denominator_value + "."
      : "";
  if (name === "predicted_box_count")
    return (
      "The inspection recorded " +
      amount +
      " potential defect " +
      (claim.value === 1 ? "region" : "regions") +
      scope +
      "." +
      context
    );
  return label + scope + ": " + amount + "." + context;
}
