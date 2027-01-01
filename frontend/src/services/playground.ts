import { api } from "./api";

export interface PlaygroundModel { id: string; owned_by: string; }

export interface ChatTurn { role: "user" | "assistant"; content: string; }

/** The conversation to send. Blank replies (failed or stopped early) are left out: the gateway rejects them. */
export function buildRequestMessages(history: ChatTurn[], content: string): ChatTurn[] {
  return [...history.filter((turn) => turn.content.trim()).map(({ role, content: text }) => ({ role, content: text })), { role: "user", content }];
}

/** Remove a reply's placeholder if no text ever arrived for it. */
export function dropEmptyReply<T extends ChatTurn & { id: string }>(history: T[], replyId: string): T[] {
  return history.filter((turn) => turn.id !== replyId || turn.content.trim());
}

/** Lets the gateway pick a model for each message. */
export const AUTO_MODEL: PlaygroundModel = { id: "auto", owned_by: "gateway" };

/** Auto, then every model that can be used now. Empty if no provider is set up. */
export async function listPlaygroundModels(): Promise<PlaygroundModel[]> {
  const { data } = await api.models("all");
  const available = data.filter((item) => item.in_catalog).map((item) => ({ id: item.model, owned_by: item.provider ?? "" }));
  return available.length ? [AUTO_MODEL, ...available] : [];
}

export interface PlaygroundOptions { temperature?: number; maxTokens?: number; }

/** Stream a reply using the signed-in session. `onText` also gets the model that is answering. */
export async function streamCompletion(messages: ChatTurn[], model: string, options: PlaygroundOptions, signal: AbortSignal, onText: (text: string, model: string) => void): Promise<void> {
  const response = await fetch("/dashboard/playground/chat", { method: "POST", signal, credentials: "include", headers: { "Content-Type": "application/json" }, body: JSON.stringify({
    model, messages, stream: true,
    ...(options.temperature !== undefined ? { temperature: options.temperature } : {}),
    ...(options.maxTokens !== undefined ? { max_tokens: options.maxTokens } : {}),
  }) });
  if (!response.ok) {
    if (response.status === 401) window.dispatchEvent(new Event("rim:unauthorized"));
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail || body?.error?.message || "The gateway could not complete the request.");
  }
  if (!response.body) throw new Error("Streaming is not supported by this browser.");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let pending = "";
  while (true) {
    const { value, done } = await reader.read();
    pending += decoder.decode(value || new Uint8Array(), { stream: !done });
    const events = pending.split("\n\n");
    pending = events.pop() ?? "";
    for (const event of events) {
      const data = event.split("\n").find((line) => line.startsWith("data: "))?.slice(6);
      if (!data || data === "[DONE]") continue;
      const payload = JSON.parse(data);
      if (payload.error) throw new Error(payload.error.message || "The provider stopped streaming.");
      const content = payload.choices?.[0]?.delta?.content;
      if (content) onText(content, payload.model);
    }
    if (done) break;
  }
}
