const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function ingest(file, documentType) {
  const form = new FormData();
  form.append("document_type", documentType);
  form.append("file", file);
  const res = await fetch(`${API_URL}/ingest`, { method: "POST", body: form });
  if (!res.ok) throw new Error(`Ingest failed (${res.status}): ${await res.text()}`);
  return res.json();
}

async function review(submittalId, specDocumentId) {
  const res = await fetch(`${API_URL}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ submittal_id: submittalId, spec_document_id: specDocumentId }),
  });
  if (!res.ok) throw new Error(`Review failed (${res.status}): ${await res.text()}`);
  return res.json();
}

export const api = { ingest, review, API_URL };
