import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ConversationsView } from "@/components/inbox/conversations-view";

import { CONVERSATION, OWNER, page, stubFetch } from "./support";

function handler(url: string) {
  if (url.startsWith("/api/inbox/users")) {
    return { body: page([OWNER]) };
  }
  return { body: page([CONVERSATION]) };
}

describe("ConversationsView", () => {
  it("renders real conversations with the customer name", async () => {
    stubFetch(handler);

    render(<ConversationsView />);

    await screen.findAllByText("Login help");
    expect(screen.getAllByText("Acme Owner").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Open").length).toBeGreaterThan(0);
    expect(
      screen.getAllByRole("link", { name: "Login help" })[0],
    ).toHaveAttribute("href", "/dashboard/inbox?conversation=conv-1");
  });

  it("requests a status filter when a status is chosen", async () => {
    const calls = stubFetch(handler);

    render(<ConversationsView />);
    await screen.findAllByText("Login help");

    fireEvent.click(screen.getByRole("button", { name: "Closed" }));

    await waitFor(() => {
      expect(
        calls.some((call) => call.url.includes("status=closed")),
      ).toBe(true);
    });
  });

  it("searches by subject after the input settles", async () => {
    const calls = stubFetch(handler);

    render(<ConversationsView />);
    await screen.findAllByText("Login help");

    fireEvent.change(screen.getByLabelText("Search conversations by subject"), {
      target: { value: "billing" },
    });

    await waitFor(
      () => {
        expect(
          calls.some((call) => call.url.includes("search=billing")),
        ).toBe(true);
      },
      { timeout: 2000 },
    );
  });

  it("shows the empty state when there are no conversations", async () => {
    stubFetch((url) =>
      url.startsWith("/api/inbox/users")
        ? { body: page([OWNER]) }
        : { body: page([]) },
    );

    render(<ConversationsView />);

    await screen.findAllByText("No conversations yet");
  });

  it("shows an error with retry, then loads the list", async () => {
    let attempts = 0;
    const calls = stubFetch((url) => {
      if (url.startsWith("/api/inbox/users")) return { body: page([OWNER]) };
      attempts += 1;
      if (attempts === 1) {
        return { status: 503, body: { detail: "Database unavailable." } };
      }
      return { body: page([CONVERSATION]) };
    });

    render(<ConversationsView />);

    await screen.findAllByText("Could not load conversations");
    expect(
      screen.getAllByText("The server is unavailable. Try again shortly.")
        .length,
    ).toBeGreaterThan(0);

    fireEvent.click(screen.getAllByRole("button", { name: /try again/i })[0]);

    await screen.findAllByText("Login help");
    expect(calls.filter((call) => call.url.includes("/conversations"))).toHaveLength(2);
  });
});
