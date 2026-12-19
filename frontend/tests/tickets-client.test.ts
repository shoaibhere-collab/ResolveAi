import { describe, expect, it } from "vitest";

import {
  categoryLabel,
  classifyTicket,
  fetchTickets,
  patchTicket,
  ticketsErrorMessage,
  TicketsApiError,
} from "@/lib/tickets-client";

import { CLASSIFICATION, page, stubFetch, TICKET } from "./support";

describe("tickets client", () => {
  it("builds filters and pagination for the ticket list", async () => {
    const calls = stubFetch(() => ({ body: page([TICKET]) }));

    await fetchTickets({ status: "open", priority: "high", limit: 20, offset: 40 });

    expect(calls[0].url).toBe(
      "/api/tickets?status=open&priority=high&limit=20&offset=40",
    );
  });

  it("classifies with POST and sends no ticket data", async () => {
    const calls = stubFetch(() => ({ body: CLASSIFICATION }));

    const result = await classifyTicket(TICKET.id);

    expect(result.category).toBe("refund");
    expect(calls[0].url).toBe("/api/tickets/ticket-1/classify");
    expect(calls[0].init?.method).toBe("POST");
    expect(calls[0].init?.body).toBeUndefined();
  });

  it("patches a ticket only when explicitly called", async () => {
    const calls = stubFetch(() => ({
      body: { ...TICKET, priority: "high" as const },
    }));

    const updated = await patchTicket(TICKET.id, { priority: "high" });

    expect(updated.priority).toBe("high");
    expect(calls[0].init?.method).toBe("PATCH");
    expect(JSON.parse(String(calls[0].init?.body))).toEqual({ priority: "high" });
  });

  it("maps failures to short, role-aware messages", () => {
    expect(ticketsErrorMessage(new TicketsApiError("x", 401))).toContain(
      "session has expired",
    );
    expect(ticketsErrorMessage(new TicketsApiError("x", 403), "write")).toBe(
      "Your role cannot change tickets.",
    );
    expect(ticketsErrorMessage(new TicketsApiError("x", 404))).toContain(
      "no longer available",
    );
    expect(ticketsErrorMessage(new TicketsApiError("x", 0))).toContain(
      "Could not reach the server",
    );
    expect(ticketsErrorMessage(new TicketsApiError("x", 503))).toContain(
      "server is unavailable",
    );
    expect(ticketsErrorMessage("boom")).toBe(
      "Something went wrong. Please try again.",
    );
  });

  it("turns category values into readable labels", () => {
    expect(categoryLabel("account_access")).toBe("Account Access");
    expect(categoryLabel("refund")).toBe("Refund");
  });
});
