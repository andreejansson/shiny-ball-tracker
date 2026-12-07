export async function loadData() {
  const response = await fetch("/api/data");
  if (!response.ok) throw new Error(`Server error ${response.status}`);
  return response.json();
}

async function send(method, url, body) {
  const response = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const answer = await response.json().catch(() => ({}));
    throw new Error(answer.error ?? `Server error ${response.status}`);
  }
}

export const saveSuggestions = (key, variant, balls) =>
  send("PUT", `/api/suggestions/${encodeURIComponent(key)}`, { variant, balls });

export const startFetch = (first, last, refresh) =>
  send("POST", "/api/sync", { first, last, refresh });

export const startCheck = (first, last) =>
  send("POST", "/api/sync", { first, last, kind: "check" });
export const applyUpdates = (numbers) => send("POST", "/api/sync", { update: numbers });

export async function loadDetails(key) {
  const response = await fetch(`/api/details/${encodeURIComponent(key)}`);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error ?? `Server error ${response.status}`);
  return data;
}

export async function loadMoves(key) {
  const response = await fetch(`/api/moves/${encodeURIComponent(key)}`);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error ?? `Server error ${response.status}`);
  return data;
}

export async function importBackup(text) {
  const response = await fetch("/api/import", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: text,
  });
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error ?? "That file could not be read");
  return data;
}

export async function fetchStatus() {
  const response = await fetch("/api/sync");
  if (!response.ok) throw new Error(`Server error ${response.status}`);
  return response.json();
}

export async function saveProgress(key, complete, ballId, inProgress, placeholder) {
  const response = await fetch(`/api/progress/${encodeURIComponent(key)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ complete, ball_id: ballId, in_progress: inProgress, placeholder }),
  });
  if (!response.ok) throw new Error(`Server error ${response.status}`);
}
