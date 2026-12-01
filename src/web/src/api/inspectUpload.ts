import { api, type InspectionRecord } from "./client";

// A fresh execution returns a history list. A completed inspection returns its stored row.
export async function inspectUpload(
  id: string,
  model: string,
): Promise<InspectionRecord> {
  const body = await (await api.inspect(id, model)).json();
  const row: InspectionRecord | undefined = Array.isArray(body.items)
    ? body.items.find((r: { model_id: string }) => r.model_id === model)
    : body;
  if (
    row?.upload_id !== id ||
    row.model_id !== model ||
    row.status !== "succeeded" ||
    !row.result
  )
    throw new Error("Inspection could not finish. Try again.");
  return row;
}
