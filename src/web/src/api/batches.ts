export const timberDefects = {
  live_knot: "A knot joined to the surrounding grain.",
  dead_knot: "A knot separated from the surrounding grain, often by a dark ring.",
} as const

export type Defect = keyof typeof timberDefects
export const fileLimit = 10 * 1024 ** 2
const bodyLimit = 128 * 1024 ** 2

export async function submitBatch(defect: Defect, files: File[], key: string): Promise<string> {
  if (files.reduce((sum, file) => sum + file.size, 0) > bodyLimit)
    throw new Error("Remove or resize images to fit the 128 MiB request limit.")
  const form = new FormData()
  form.append("defect_type", defect)
  for (const file of files) form.append("files", file)
  // Blob.type may lowercase the case-sensitive multipart boundary.
  const encoded = new Response(form)
  const contentType = encoded.headers.get("Content-Type")!
  const body = await encoded.blob()
  if (body.size > bodyLimit)
    throw new Error("The complete upload exceeds 128 MiB including framing. Remove or resize an image.")
  const res = await fetch("/api/v1/batches", {
    method: "POST", headers: { "Idempotency-Key": key, "Content-Type": contentType }, body, signal: AbortSignal.timeout(120000),
  })
  const data = await res.json().catch(() => null)
  if (res.status === 202 && typeof data?.batch_id === "string" && data.batch_id) return data.batch_id
  if (res.status === 409) throw new KeyConflict("Submission key conflict. Review the selection and submit again.")
  if (res.status === 413) throw new Error("Upload too large. Remove or resize images before submitting again.")
  if (res.status === 422) {
    const count = data?.remove_count ?? data?.detail?.remove_count
    if (Number.isInteger(count) && count > 0) throw new Error(`Remove ${count} more image(s) and submit again.`)
    throw new Error(typeof data?.detail === "string" ? data.detail : "Check the defect and image selection, then submit again.")
  }
  throw new Error("Acceptance could not be confirmed. Retry the same selection.")
}

export class KeyConflict extends Error {}
