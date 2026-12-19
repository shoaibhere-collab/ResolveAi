import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { TicketsView } from "@/components/tickets/tickets-view";

import {
  CLASSIFICATION,
  LOW_REVIEW_CLASSIFICATION,
  LOW_REVIEW_TICKET,
  page,
  stubFetch,
  TICKET,
} from "./support";

function makeHandler() {
  return (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";

    if (url.endsWith("/classify") && method === "POST") {
      return url.includes(LOW_REVIEW_TICKET.id)
        ? { body: LOW_REVIEW_CLASSIFICATION }
        : { body: CLASSIFICATION };
    }

    if (method === "PATCH" && url.includes("/api/tickets/")) {
      return { body: { ...TICKET, priority: "high" as const } };
    }

    return { body: page([TICKET, LOW_REVIEW_TICKET]) };
  };
}

describe("TicketsView", () => {
  it("renders tickets with status and priority", async () => {
    stubFetch(makeHandler());

    render(<TicketsView role="owner" />);

    expect(screen.getAllByLabelText("Loading tickets").length).toBeGreaterThan(0);
    await screen.findAllByText("Refund for duplicate charge");
    expect(screen.getAllByText("Open").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Normal").length).toBeGreaterThan(0);
    expect(
      screen.getAllByRole("button", { name: /Classify .* with AI/ }),
    ).toHaveLength(2);
  });

  it("shows classification results and review status without changing the ticket", async () => {
    const calls = stubFetch(makeHandler());

    render(<TicketsView role="owner" />);
    await screen.findAllByText("Refund for duplicate charge");

    fireEvent.click(
      screen.getByRole("button", {
        name: "Classify Refund for duplicate charge with AI",
      }),
    );

    await screen.findByText("AI classification suggestion");
    expect(screen.getByText("Refund")).toBeInTheDocument();
    expect(screen.getByText("90%")).toBeInTheDocument();
    expect(screen.getByText("refund")).toBeInTheDocument();
    expect(screen.getByText("en (english)")).toBeInTheDocument();
    expect(screen.getByText("Not required")).toBeInTheDocument();
    expect(screen.getByText("No changes saved yet")).toBeInTheDocument();
    expect(
      screen.getByText(/Matched refund signals under refund/),
    ).toBeInTheDocument();
    expect(calls.some((call) => call.init?.method === "PATCH")).toBe(false);
  });

  it("flags low-confidence tickets for human review", async () => {
    stubFetch(makeHandler());

    render(<TicketsView role="owner" />);
    await screen.findAllByText("Maybe something");

    fireEvent.click(
      screen.getByRole("button", { name: "Classify Maybe something with AI" }),
    );

    await screen.findByText("Needs human review");
    expect(screen.getByText("Required")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Approve changes" })).not.toBeInTheDocument();
  });

  it("patches the ticket only after the user approves changes", async () => {
    const calls = stubFetch(makeHandler());

    render(<TicketsView role="owner" />);
    await screen.findAllByText("Refund for duplicate charge");

    fireEvent.click(
      screen.getByRole("button", {
        name: "Classify Refund for duplicate charge with AI",
      }),
    );
    await screen.findByText("AI classification suggestion");
    expect(calls.some((call) => call.init?.method === "PATCH")).toBe(false);

    fireEvent.click(screen.getByRole("button", { name: "Approve changes" }));

    await screen.findByText(/Approved changes for "Refund for duplicate charge"/);
    const patch = calls.find((call) => call.init?.method === "PATCH");
    expect(patch?.url).toBe("/api/tickets/ticket-1");
    expect(JSON.parse(String(patch?.init?.body))).toEqual({
      priority: "high",
      expected_priority: "normal",
      base_priority: "normal",
      current_priority: "normal",
      ticket_priority: "normal",
      classified_priority: "normal",
    });
  });

  it("does not offer approval to viewers", async () => {
    stubFetch(makeHandler());

    render(<TicketsView role="viewer" />);
    await screen.findAllByText("Refund for duplicate charge");

    fireEvent.click(
      screen.getByRole("button", {
        name: "Classify Refund for duplicate charge with AI",
      }),
    );
    await screen.findByText("AI classification suggestion");

    expect(
      screen.queryByRole("button", { name: "Approve changes" }),
    ).not.toBeInTheDocument();
    expect(screen.getAllByText("Read only").length).toBeGreaterThan(0);
  });

  it("shows a classification error with retry", async () => {
    let attempts = 0;
    const base = makeHandler();
    stubFetch((url, init) => {
      if (url.endsWith("/classify")) {
        attempts += 1;
        if (attempts === 1) {
          return { status: 503, body: { detail: "Database unavailable." } };
        }
      }
      return base(url, init);
    });

    render(<TicketsView role="owner" />);
    await screen.findAllByText("Refund for duplicate charge");

    fireEvent.click(
      screen.getByRole("button", {
        name: "Classify Refund for duplicate charge with AI",
      }),
    );
    await screen.findByText("Could not classify this ticket");
    expect(
      screen.getByText("The server is unavailable. Try again shortly."),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    await screen.findByText("AI classification suggestion");
  });

  it("shows the empty state when there are no tickets", async () => {
    stubFetch(() => ({ body: page([]) }));

    render(<TicketsView role="owner" />);

    await screen.findByText("No tickets yet");
  });

  it("shows a list error with retry, then loads tickets", async () => {
    let attempts = 0;
    const base = makeHandler();
    stubFetch((url, init) => {
      attempts += 1;
      if (attempts === 1) {
        return { status: 503, body: { detail: "Database unavailable." } };
      }
      return base(url, init);
    });

    render(<TicketsView role="owner" />);

    await screen.findByText("Could not load tickets");
    fireEvent.click(screen.getByRole("button", { name: "Try again" }));

    await screen.findAllByText("Refund for duplicate charge");
  });
});
