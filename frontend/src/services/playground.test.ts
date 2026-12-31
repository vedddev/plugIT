import { describe, expect, it } from "vitest";
import { buildRequestMessages, dropEmptyReply } from "./playground";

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
