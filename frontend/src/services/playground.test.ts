import { afterEach, describe, expect, it, vi } from "vitest";
import { AUTO_MODEL, buildRequestMessages, dropEmptyReply, listPlaygroundModels, streamCompletion } from "./playground";

const message = (id: string, role: "user" | "assistant", content: string) => ({ id, role, content });

describe("buildRequestMessages", () => {
  it("sends the earlier conversation followed by the new message", () => {
    const history = [message("1", "user", "I am Sam"), message("2", "assistant", "Hi Sam")];
    expect(buildRequestMessages(history, "Who am I?")).toEqual([
      { role: "user", content: "I am Sam" },
      { role: "assistant", content: "Hi Sam" },
      { role: "user", content: "Who am I?" },
    ]);
  });

  it("leaves out blank replies, which the gateway rejects", () => {
    const history = [message("1", "user", "Hello"), message("2", "assistant", ""), message("3", "assistant", " \n")];
    expect(buildRequestMessages(history, "Still there?")).toEqual([
      { role: "user", content: "Hello" },
      { role: "user", content: "Still there?" },
    ]);
  });
});

describe("dropEmptyReply", () => {
  it("removes the placeholder of a reply that never arrived", () => {
    const history = [message("1", "user", "Hello"), message("2", "assistant", "")];
    expect(dropEmptyReply(history, "2")).toEqual([history[0]]);
  });

  it("keeps a reply that was stopped partway", () => {
    const history = [message("1", "user", "Hello"), message("2", "assistant", "Hi th")];
    expect(dropEmptyReply(history, "2")).toEqual(history);
  });
});

function stubFetch(response: Response) {
  const fetchMock = vi.fn(async (_path: string, _init?: RequestInit) => response);
  const dispatchEvent = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("window", { dispatchEvent });
  return { fetchMock, dispatchEvent };
}

afterEach(() => vi.unstubAllGlobals());

describe("listPlaygroundModels", () => {
  const model = (name: string, in_catalog: boolean) => ({ model: name, provider: "groq", in_catalog });

  it("offers auto first, then the models that can be used now", async () => {
    stubFetch(Response.json({ data: [model("llama", true), model("retired", false)] }));
    expect(await listPlaygroundModels()).toEqual([AUTO_MODEL, { id: "llama", owned_by: "groq" }]);
    expect(AUTO_MODEL.id).toBe("auto");
  });

  it("offers nothing when no provider is set up", async () => {
    stubFetch(Response.json({ data: [model("retired", false)] }));
    expect(await listPlaygroundModels()).toEqual([]);
  });
});

describe("streamCompletion", () => {
  const turns = [{ role: "user" as const, content: "Hi" }];
  const event = (content: string) => `data: ${JSON.stringify({ model: "llama", choices: [{ delta: { content } }] })}\n\n`;

  it("uses the session instead of an API key, and reports the model that answered", async () => {
    const { fetchMock } = stubFetch(new Response(event("") + event("Hel") + event("lo") + "data: [DONE]\n\n"));
    let text = "";
    const answeredBy = new Set<string>();
    await streamCompletion(turns, "auto", {}, new AbortController().signal, (part, model) => { text += part; answeredBy.add(model); });
    expect([text, [...answeredBy]]).toEqual(["Hello", ["llama"]]);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [path, init] = fetchMock.mock.calls[0];
    expect(path).toBe("/dashboard/playground/chat");
    expect(init?.credentials).toBe("include");
    expect(new Headers(init?.headers).has("Authorization")).toBe(false);
    expect(JSON.parse(String(init?.body))).toEqual({ model: "auto", messages: turns, stream: true });
  });

  it("returns to the login page when the session has ended", async () => {
    const { dispatchEvent } = stubFetch(Response.json({ detail: "Authentication required." }, { status: 401 }));
    await expect(streamCompletion(turns, "auto", {}, new AbortController().signal, () => {})).rejects.toThrow("Authentication required.");
    expect(dispatchEvent.mock.calls[0][0].type).toBe("rim:unauthorized");
  });
});
