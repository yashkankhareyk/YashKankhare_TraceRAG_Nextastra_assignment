export const API_BASE = import.meta.env.VITE_API_BASE || "http://127.0.0.1:8000/api/v1";

async function request(path, options = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: options.body instanceof FormData
      ? options.headers
      : { "Content-Type": "application/json", ...(options.headers || {}) },
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      message = payload.error?.message || payload.detail || message;
    } catch {
      // Use the status message.
    }
    throw new Error(message);
  }
  if (response.status === 204) return null;
  return response.json();
}

export const api = {
  collections: () => request("/collections"),
  createCollection: (body) => request("/collections", {
    method: "POST",
    body: JSON.stringify(body),
  }),
  documents: (collectionId) => request(`/collections/${collectionId}/documents`),
  upload: (collectionId, files) => {
    const body = new FormData();
    files.forEach((file) => body.append("files", file));
    return request(`/collections/${collectionId}/documents`, { method: "POST", body });
  },
  job: (jobId) => request(`/jobs/${jobId}`),
  deleteDocument: (id) => request(`/documents/${id}`, { method: "DELETE" }),
  createConversation: (body) => request("/conversations", {
    method: "POST",
    body: JSON.stringify(body),
  }),
  messages: (conversationId) => request(`/conversations/${conversationId}/messages`),
  ask: (conversationId, body) => request(`/conversations/${conversationId}/messages`, {
    method: "POST",
    body: JSON.stringify(body),
  }),
  artifacts: (conversationId) => request(`/artifacts?conversation_id=${conversationId}`),
  createArtifact: (body) => request("/artifacts", {
    method: "POST",
    body: JSON.stringify(body),
  }),
  refineArtifact: (artifactId, prompt) => request(`/artifacts/${artifactId}/versions`, {
    method: "POST",
    body: JSON.stringify({ prompt }),
  }),
  eventUrl: (runId) => `${API_BASE}/requests/${runId}/events`,
  downloadUrl: (artifactId, version) =>
    `${API_BASE}/artifacts/${artifactId}/versions/${version}/download`,
};
