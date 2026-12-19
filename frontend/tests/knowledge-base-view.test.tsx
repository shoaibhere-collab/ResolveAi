import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { KnowledgeBaseView } from "@/components/knowledge/knowledge-base-view";

import {
  FAILED_DOCUMENT,
  KNOWLEDGE_DOCUMENT,
  page,
  stubFetch,
} from "./support";

type HandlerOptions = {
  list?: { body?: unknown; status?: number };
};

function makeHandler(options: HandlerOptions = {}) {
  const created = {
    ...KNOWLEDGE_DOCUMENT,
    id: "doc-new",
    title: "New policy",
    original_filename: "new-policy.txt",
  };

  return (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";

    if (url === "/api/knowledge/documents" && method === "POST") {
      return { status: 201, body: created };
    }

    const match = url.match(/\/api\/knowledge\/documents\/([^?]+)$/);
    if (match) {
      if (method === "DELETE") return { status: 204 };
      const id = decodeURIComponent(match[1]);
      if (id === "doc-2") return { body: FAILED_DOCUMENT };
      if (id === "doc-new") return { body: created };
      return { body: KNOWLEDGE_DOCUMENT };
    }

    return (
      options.list ?? {
        body: page([KNOWLEDGE_DOCUMENT, FAILED_DOCUMENT]),
      }
    );
  };
}

async function openDocument(
  role: "owner" | "admin" | "agent" | "viewer" = "owner",
) {
  render(<KnowledgeBaseView role={role} />);

  await screen.findAllByText("Refund policy");
  fireEvent.click(screen.getAllByRole("button", { name: "Refund policy" })[0]);

  await screen.findByRole("heading", { name: "Refund policy" });
}

describe("KnowledgeBaseView", () => {
  it("renders real documents with type, size and status", async () => {
    stubFetch(makeHandler());

    render(<KnowledgeBaseView role="owner" />);

    expect(screen.getAllByLabelText("Loading documents").length).toBeGreaterThan(
      0,
    );
    await screen.findAllByText("Refund policy");
    expect(screen.getAllByText("refund-policy.txt").length).toBeGreaterThan(0);
    expect(screen.getAllByText("TXT").length).toBeGreaterThan(0);
    expect(screen.getAllByText("PDF").length).toBeGreaterThan(0);
    expect(screen.getAllByText("2 KB").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Indexed").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Failed").length).toBeGreaterThan(0);
  });

  it("requests a status filter when a status is chosen", async () => {
    const calls = stubFetch(makeHandler());

    render(<KnowledgeBaseView role="owner" />);
    await screen.findAllByText("Refund policy");

    fireEvent.click(screen.getByRole("button", { name: "Failed" }));

    await waitFor(() => {
      expect(calls.some((call) => call.url.includes("status=failed"))).toBe(
        true,
      );
    });
  });

  it("searches by title after the input settles", async () => {
    const calls = stubFetch(makeHandler());

    render(<KnowledgeBaseView role="owner" />);
    await screen.findAllByText("Refund policy");

    fireEvent.change(screen.getByLabelText("Search documents by title"), {
      target: { value: "refund" },
    });

    await waitFor(
      () => {
        expect(
          calls.some((call) => call.url.includes("search=refund")),
        ).toBe(true);
      },
      { timeout: 2000 },
    );
  });

  it("pages through documents", async () => {
    const items = Array.from({ length: 20 }, (_, index) => ({
      ...KNOWLEDGE_DOCUMENT,
      id: `doc-${index}`,
      title: `Document ${index}`,
    }));
    const calls = stubFetch(makeHandler({ list: { body: page(items, 25) } }));

    render(<KnowledgeBaseView role="owner" />);
    await screen.findAllByText("Document 0");

    fireEvent.click(screen.getByRole("button", { name: "Next" }));

    await waitFor(() => {
      expect(calls.some((call) => call.url.includes("offset=20"))).toBe(true);
    });
  });

  it("opens details and deletes after confirmation", async () => {
    const calls = stubFetch(makeHandler());

    await openDocument("owner");

    expect(screen.getByText("3 chunks")).toBeInTheDocument();
    expect(screen.getByText("Added")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(
      screen.getByText(/Delete .*Refund policy.*\?/),
    ).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(
      screen.queryByText(/Delete .*Refund policy.*\?/),
    ).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete document" }));

    await screen.findByText("Document deleted.");
    const deletion = calls.find((call) => call.init?.method === "DELETE");
    expect(deletion?.url).toBe("/api/knowledge/documents/doc-1");
  });

  it("shows extraction errors in the details panel", async () => {
    stubFetch(makeHandler());

    render(<KnowledgeBaseView role="owner" />);
    await screen.findAllByText("Broken scan");
    fireEvent.click(screen.getAllByRole("button", { name: "Broken scan" })[0]);

    await screen.findByRole("heading", { name: "Broken scan" });
    expect(screen.getByText("Extraction failed")).toBeInTheDocument();
    expect(screen.getByText("The PDF could not be read.")).toBeInTheDocument();
  });

  it("gives viewers a read-only knowledge base", async () => {
    stubFetch(makeHandler());

    await openDocument("viewer");

    expect(
      screen.queryByRole("button", { name: "Upload document" }),
    ).not.toBeInTheDocument();
    expect(
      screen.queryByRole("button", { name: "Delete" }),
    ).not.toBeInTheDocument();
    expect(screen.getByText("Read only")).toBeInTheDocument();
  });

  it("uploads a PDF or TXT file with an optional title", async () => {
    const calls = stubFetch(makeHandler());

    render(<KnowledgeBaseView role="owner" />);
    await screen.findAllByText("Refund policy");

    fireEvent.click(screen.getByRole("button", { name: "Upload document" }));

    const file = new File(["New policy text"], "new-policy.txt", {
      type: "text/plain",
    });
    fireEvent.change(screen.getByLabelText("PDF or TXT file"), {
      target: { files: [file] },
    });
    fireEvent.change(screen.getByLabelText("Title (optional)"), {
      target: { value: "New policy" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Upload" }));

    await screen.findByText(/Uploaded "New policy"/);

    const post = calls.find((call) => call.init?.method === "POST");
    const form = post?.init?.body as FormData;
    expect(form).toBeInstanceOf(FormData);
    expect((form.get("file") as File).name).toBe("new-policy.txt");
    expect(form.get("title")).toBe("New policy");
  });

  it("shows the empty state with an upload action", async () => {
    stubFetch(makeHandler({ list: { body: page([]) } }));

    render(<KnowledgeBaseView role="owner" />);

    await screen.findAllByText("No documents yet");
    expect(
      screen.getAllByRole("button", { name: "Upload document" }).length,
    ).toBeGreaterThan(0);
  });

  it("shows a list error with retry, then loads the documents", async () => {
    let attempts = 0;
    const base = makeHandler();
    const calls = stubFetch((url, init) => {
      if (url.startsWith("/api/knowledge/documents?") && !url.includes("doc-")) {
        attempts += 1;
        if (attempts === 1) {
          return { status: 503, body: { detail: "Database unavailable." } };
        }
      }
      return base(url, init);
    });

    render(<KnowledgeBaseView role="owner" />);

    await screen.findAllByText("Could not load documents");
    expect(
      screen.getAllByText("The server is unavailable. Try again shortly.")
        .length,
    ).toBeGreaterThan(0);

    fireEvent.click(screen.getAllByRole("button", { name: /try again/i })[0]);

    await screen.findAllByText("Refund policy");
    expect(
      calls.filter((call) => call.url.startsWith("/api/knowledge/documents?"))
        .length,
    ).toBe(2);
  });
});
