// Streams a conversation from the backend. Calls onTurn for each message,
// onEvaluation when the judge grades a reply (switched_to is set if the
// debater changed model), onError for backend errors, and resolves when the
// stream ends. Pass an AbortSignal to stop the conversation early.

export async function fetchDefaults() {
  const res = await fetch("/api/config");
  if (!res.ok) throw new Error(`Could not load config (HTTP ${res.status})`);
  return res.json();
}

export async function streamConversation(params, { onTurn, onEvaluation, onError, signal }) {
  const res = await fetch("/api/conversation", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
    signal,
  });
  if (!res.ok || !res.body) {
    throw new Error(`Server error (HTTP ${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // SSE events are separated by a blank line.
    let boundary;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const raw = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      handleEvent(raw, { onTurn, onEvaluation, onError });
    }
  }
}

function handleEvent(raw, { onTurn, onEvaluation, onError }) {
  let event = "message";
  let data = "";
  for (const line of raw.split("\n")) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    else if (line.startsWith("data:")) data += line.slice(5).trim();
  }
  if (!data) return;
  const payload = JSON.parse(data);
  if (event === "turn") onTurn(payload);
  else if (event === "evaluation") onEvaluation?.(payload);
  else if (event === "error") onError(payload.message);
}
