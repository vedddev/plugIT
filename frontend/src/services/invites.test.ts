import { afterEach, describe, expect, it, vi } from "vitest";
import { auth } from "./auth";
import { inviteFromSearch, inviteLink } from "./invites";

afterEach(() => vi.unstubAllGlobals());

describe("invite links", () => {
  it("opens the sign-up page of this dashboard", () => {
    expect(inviteLink("abc", "https://rim.test/dashboard/#/invites")).toBe("https://rim.test/dashboard/#/register?invite=abc");
  });

  it("keeps the token after the #, so it is never sent in a page request", () => {
    const url = new URL(inviteLink("secret", "https://rim.test/dashboard/?x=1#/invites"));
    expect(url.pathname + url.search).toBe("/dashboard/");
  });

  it("is read back by the sign-up page", () => {
    const link = inviteLink("a-b_c", "https://rim.test/dashboard/");
    expect(inviteFromSearch(link.slice(link.lastIndexOf("?")))).toBe("a-b_c");
    expect(inviteFromSearch("")).toBeNull();
  });
});

it("sends the invite when creating an account", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response("{}", { status: 201 }));
  vi.stubGlobal("fetch", fetchMock);
  await auth.register("Sam", "sam@rim.test", "safe-pass-123", "abc");
  expect(JSON.parse(fetchMock.mock.calls[0][1].body).invite).toBe("abc");
});
