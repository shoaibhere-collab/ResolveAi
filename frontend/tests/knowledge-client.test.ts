import { describe, expect, it } from "vitest";

import {
  deleteDocument,
  documentType,
  fetchDocument,
  fetchDocuments,
  formatFileSize,
  KnowledgeApiError,
  knowledgeErrorMessage,
  uploadDocument,
} from "@/lib/knowledge-client";

import {
  FAILED_DOCUMENT,
  KNOWLEDGE_DOCUMENT,
  page,
  stubFetch,
} from "./support";

describe("knowledge client", () => {
  it("builds filters and pagination for the document list", async () => {
    const calls = stubFetch(() => ({ body: page([KNOWLEDGE_DOCUMENT]) }));

    await fetchDocuments({
      status: "indexed",
      search: "  refund  ",
      limit: 20,
      offset: 40,
    });

    expect(calls).toHaveLength(1);
    expect(calls[0].url).toBe(
      "/api/knowledge/documents?status=indexed&search=refund&limit=20&offset=40",
    );
  });

  it("omits empty filters", async () => {
    const calls = stubFetch(() => ({ body: page([]) }));

    await fetchDocuments({ search: "   " });

    expect(calls[0].url).toBe("/api/knowledge/documents");
  });

  it("loads one document by encoded id", async () => {
    const calls = stubFetch(() => ({ body: KNOWLEDGE_DOCUMENT }));

    await fetchDocument("doc/1");

    expect(calls[0].url).toBe("/api/knowledge/documents/doc%2F1");
  });

  it("uploads a file and optional title as multipart data", async () => {
    const calls = stubFetch(() => ({ body: KNOWLEDGE_DOCUMENT }));
    const file = new File(["Refund policy text"], "policy.txt", {
      type: "text/plain",
    });

    await uploadDocument(file, "  Refund policy  ");

    expect(calls).toHaveLength(1);
    expect(calls[0].init?.method).toBe("POST");
    const form = calls[0].init?.body as FormData;
    expect(form).toBeInstanceOf(FormData);
    expect((form.get("file") as File).name).toBe("policy.txt");
    expect(form.get("title")).toBe("Refund policy");
  });

  it("sends a delete request", async () => {
    const calls = stubFetch(() => ({ status: 204 }));

    await expect(deleteDocument("doc-1")).resolves.toBeUndefined();

    expect(calls[0].url).toBe("/api/knowledge/documents/doc-1");
    expect(calls[0].init?.method).toBe("DELETE");
  });

  it("surfaces the backend detail on a failed request", async () => {
    stubFetch(() => ({
      status: 422,
      body: { detail: "The file is not a valid PDF." },
    }));

    await expect(fetchDocuments()).rejects.toMatchObject({
      name: "KnowledgeApiError",
      status: 422,
      message: "The file is not a valid PDF.",
    });
  });

  it("maps failures to short, role-aware messages", () => {
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 401))).toContain(
      "session has expired",
    );
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 403), "write")).toBe(
      "Your role cannot change the knowledge base.",
    );
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 403), "read")).toBe(
      "Your role cannot view these documents.",
    );
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 404))).toContain(
      "no longer available",
    );
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 409))).toContain(
      "already exists",
    );
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 413))).toContain(
      "too large",
    );
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 0))).toContain(
      "Could not reach the server",
    );
    expect(knowledgeErrorMessage(new KnowledgeApiError("x", 503))).toContain(
      "server is unavailable",
    );
    expect(knowledgeErrorMessage("boom")).toBe(
      "Something went wrong. Please try again.",
    );
  });

  it("formats byte counts with short units", () => {
    expect(formatFileSize(null)).toBe("—");
    expect(formatFileSize(0)).toBe("0 B");
    expect(formatFileSize(512)).toBe("512 B");
    expect(formatFileSize(1024)).toBe("1 KB");
    expect(formatFileSize(1536)).toBe("1.5 KB");
    expect(formatFileSize(1024 * 1024)).toBe("1 MB");
  });

  it("labels the document type from its name or content type", () => {
    expect(documentType(KNOWLEDGE_DOCUMENT)).toBe("TXT");
    expect(documentType(FAILED_DOCUMENT)).toBe("PDF");
    expect(
      documentType({ ...KNOWLEDGE_DOCUMENT, original_filename: null }),
    ).toBe("TXT");
  });
});
