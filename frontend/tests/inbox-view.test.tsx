import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { InboxView } from "@/components/inbox/inbox-view";

import {
  AGENT,
  CONVERSATION,
  MESSAGE,
  NEW_MESSAGE,
  OWNER,
  page,
  requestBody,
  stubFetch,
  VIEWER,
} from "./support";

type PatchResult = { body?: unknown; status?: number };

function makeHandler(options: {
  list?: { body?: unknown; status?: number };
  send?: { body?: unknown; status?: number };
  patch?: (body: unknown) => PatchResult;
} = {}) {
  return (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";

    if (url.startsWith("/api/inbox/users")) {
      return { body: page([OWNER, AGENT, VIEWER]) };
    }

    if (url.includes("/messages")) {
      if (method === "POST") {
        return options.send ?? { status: 201, body: NEW_MESSAGE };
      }
      return {
        body: { items: [MESSAGE], total: 1, limit: 100, offset: 0 },
      };
    }

    if (/\/api\/inbox\/conversations\/conv-1$/.test(url)) {
      if (method === "PATCH") {
        const body = requestBody({ url, init });
        return options.patch
          ? options.patch(body)
          : { body: { ...CONVERSATION, ...(body as object) } };
      }
      return { body: CONVERSATION };
    }

    return options.list ?? { body: page([CONVERSATION]) };
  };
}

async function openConversation(role: "owner" | "viewer" | "agent" = "owner") {
  render(<InboxView role={role} />);

  await screen.findAllByText("Login help");
  fireEvent.click(screen.getAllByText("Login help")[0]);

  await screen.findByRole("heading", { name: "Login help" });
  await screen.findByText("I need help with billing");
}

describe("InboxView", () => {
  it("loads the conversation list and the selected thread", async () => {
    stubFetch(makeHandler());

    render(<InboxView role="owner" />);

    expect(screen.getByLabelText("Loading conversations")).toBeInTheDocument();
    await screen.findAllByText("Login help");

    fireEvent.click(screen.getAllByText("Login help")[0]);

    await screen.findByRole("heading", { name: "Login help" });
    expect(await screen.findByText("I need help with billing")).toBeInTheDocument();
    expect(screen.getByLabelText("Reply to the customer")).toBeInTheDocument();
    expect(screen.getByLabelText("Conversation status")).not.toBeDisabled();
    expect(screen.getByLabelText("Assigned agent")).toBeInTheDocument();
  });

  it("gives viewers a read-only thread", async () => {
    stubFetch(makeHandler());

    await openConversation("viewer");

    expect(screen.queryByLabelText("Reply to the customer")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Assigned agent")).not.toBeInTheDocument();
    expect(screen.getByLabelText("Conversation status")).toBeDisabled();
    expect(
      screen.getByText(/cannot send replies or change this conversation/),
    ).toBeInTheDocument();
  });

  it("sends a reply and shows the new message", async () => {
    const calls = stubFetch(makeHandler());

    await openConversation("agent");

    fireEvent.change(screen.getByLabelText("Reply to the customer"), {
      target: { value: "We are on it." },
    });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    await screen.findByText("We are on it.");

    const post = calls.find(
      (call) =>
        call.init?.method === "POST" && call.url.includes("/messages"),
    );
    expect(requestBody(post)).toEqual({ content: "We are on it." });
  });

  it("updates the conversation status", async () => {
    const calls = stubFetch(makeHandler());

    await openConversation("owner");

    fireEvent.change(screen.getByLabelText("Conversation status"), {
      target: { value: "closed" },
    });

    await waitFor(() => {
      const patch = calls.find((call) => call.init?.method === "PATCH");
      expect(requestBody(patch)).toEqual({ status: "closed" });
    });

    await waitFor(() => {
      expect(screen.getByLabelText("Conversation status")).toHaveValue("closed");
    });
  });

  it("assigns an eligible agent", async () => {
    const calls = stubFetch(makeHandler());

    await openConversation("owner");

    const assignee = screen.getByLabelText("Assigned agent");
    expect(
      screen.getByRole("option", { name: "Ada Agent" }),
    ).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Vic Viewer" })).not.toBeInTheDocument();

    fireEvent.change(assignee, { target: { value: AGENT.id } });

    await waitFor(() => {
      const patch = calls.find((call) => call.init?.method === "PATCH");
      expect(requestBody(patch)).toEqual({ assigned_to_user_id: AGENT.id });
    });
  });

  it("shows a list error and retries", async () => {
    let listAttempts = 0;
    const base = makeHandler();
    const calls = stubFetch((url, init) => {
      if (url.startsWith("/api/inbox/conversations") && !url.includes("/conv-1")) {
        listAttempts += 1;
        if (listAttempts === 1) {
          return { status: 503, body: { detail: "Database unavailable." } };
        }
      }
      return base(url, init);
    });

    render(<InboxView role="owner" />);

    await screen.findByText("Could not load conversations");
    expect(
      screen.getByText("The server is unavailable. Try again shortly."),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /try again/i }));

    await screen.findAllByText("Login help");
    expect(
      calls.filter((call) => call.url.includes("/api/inbox/conversations?")).length,
    ).toBe(2);
  });

  it("shows the empty inbox state", async () => {
    stubFetch(makeHandler({ list: { body: page([]) } }));

    render(<InboxView role="owner" />);

    await screen.findByText("No new messages");
  });

  it("reports a permission failure when a reply is rejected", async () => {
    stubFetch(
      makeHandler({
        send: {
          status: 403,
          body: { detail: "Only owners, admins and agents can reply." },
        },
      }),
    );

    await openConversation("agent");

    fireEvent.change(screen.getByLabelText("Reply to the customer"), {
      target: { value: "Hello?" },
    });
    fireEvent.click(screen.getByRole("button", { name: /send/i }));

    expect(
      await screen.findByText("Your role cannot change this conversation."),
    ).toBeInTheDocument();
  });
});
