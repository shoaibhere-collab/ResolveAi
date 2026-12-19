import { describe, expect, it } from "vitest";

import {
  canBeAssigned,
  fetchConversations,
  inboxErrorMessage,
  InboxApiError,
} from "@/lib/inbox-client";

import {
  AGENT,
  CONVERSATION,
  page,
  stubFetch,
  VIEWER,
} from "./support";

describe("inbox client", () => {
  it("builds filters and pagination for the conversation list", async () => {
    const calls = stubFetch(() => ({ body: page([CONVERSATION]) }));

    await fetchConversations({
      status: "open",
      search: "  billing  ",
      limit: 20,
      offset: 40,
    });

    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe(
      "/api/inbox/conversations?status=open&search=billing&limit=20&offset=40",
    );
  });

  it("omits empty filters", async () => {
    const calls = stubFetch(() => ({ body: page([]) }));

    await fetchConversations({ search: "   " });

    expect(calls[0].url).toBe("/api/inbox/conversations");
  });

  it("surfaces the backend detail on a failed request", async () => {
    stubFetch(() => ({ status: 422, body: { detail: "Invalid filter." } }));

    await expect(fetchConversations()).rejects.toMatchObject({
      name: "InboxApiError",
      status: 422,
      message: "Invalid filter.",
    });
  });

  it("maps failures to short, role-aware messages", () => {
    expect(inboxErrorMessage(new InboxApiError("x", 401))).toContain(
      "session has expired",
    );
    expect(inboxErrorMessage(new InboxApiError("x", 403), "write")).toBe(
      "Your role cannot change this conversation.",
    );
    expect(inboxErrorMessage(new InboxApiError("x", 403), "read")).toBe(
      "Your role cannot view this conversation.",
    );
    expect(inboxErrorMessage(new InboxApiError("x", 404))).toContain(
      "no longer available",
    );
    expect(inboxErrorMessage(new InboxApiError("x", 0))).toContain(
      "Could not reach the server",
    );
    expect(inboxErrorMessage(new InboxApiError("x", 503))).toContain(
      "server is unavailable",
    );
    expect(inboxErrorMessage("boom")).toBe(
      "Something went wrong. Please try again.",
    );
  });

  it("only offers active owners, admins and agents as assignees", () => {
    expect(canBeAssigned(AGENT)).toBe(true);
    expect(canBeAssigned(VIEWER)).toBe(false);
    expect(canBeAssigned({ ...AGENT, is_active: false })).toBe(false);
    expect(canBeAssigned({ ...VIEWER, role: "owner" })).toBe(true);
  });
});
