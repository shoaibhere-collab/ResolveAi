/** @vitest-environment node */
import { describe, expect, it, vi, beforeEach } from "vitest";

import { POST, MAX_UPLOAD_BODY_BYTES } from "@/app/api/knowledge/documents/route";

const uploadMock = vi.hoisted(() => vi.fn());

vi.mock("next/headers", () => ({
  cookies: async () => ({ get: () => ({ value: "session-token" }) }),
}));

vi.mock("@/lib/api-client", async (importOriginal) => {
  const actual = await importOriginal<typeof import("@/lib/api-client")>();
  return {
    ...actual,
    listKnowledgeDocuments: vi.fn(),
    uploadKnowledgeDocument: uploadMock,
  };
});

const URL = "http://localhost/api/knowledge/documents";

describe("knowledge upload route", () => {
  beforeEach(() => {
    uploadMock.mockReset();
    uploadMock.mockResolvedValue({ id: "doc-1" });
  });

  it("accepts a valid TXT upload", async () => {
    const body = [
      "--b",
      'Content-Disposition: form-data; name="file"; filename="notes.txt"',
      "Content-Type: text/plain",
      "",
      "Hello",
      "--b--",
    ].join("\r\n");
    const request = new Request(URL, {
      method: "POST",
      headers: { "content-type": "multipart/form-data; boundary=b" },
      body,
    });

    const response = await POST(request);

    expect(response.status).toBe(201);
    expect(uploadMock).toHaveBeenCalledOnce();
  });

  it("accepts a valid PDF upload", async () => {
    const body = [
      "--b",
      'Content-Disposition: form-data; name="file"; filename="shipping.pdf"',
      "Content-Type: application/pdf",
      "",
      "%PDF-1.4 test",
      "--b--",
    ].join("\r\n");
    const request = new Request(URL, {
      method: "POST",
      headers: { "content-type": "multipart/form-data; boundary=b" },
      body,
    });

    const response = await POST(request);

    expect(response.status).toBe(201);
    expect(uploadMock).toHaveBeenCalledOnce();
  });

  it("returns 413 when the declared body is too large", async () => {
    const request = new Request(URL, {
      method: "POST",
      headers: { "content-length": String(MAX_UPLOAD_BODY_BYTES + 1) },
    });

    const response = await POST(request);

    expect(response.status).toBe(413);
    expect(uploadMock).not.toHaveBeenCalled();
  });

  it("returns 413 when the streamed body is too large", async () => {
    const stream = new ReadableStream<Uint8Array>({
      start(controller) {
        controller.enqueue(new Uint8Array(MAX_UPLOAD_BODY_BYTES + 1));
        controller.close();
      },
    });
    const request = new Request(URL, {
      method: "POST",
      headers: { "content-type": "multipart/form-data; boundary=b" },
      body: stream,
      duplex: "half",
    } as RequestInit);

    const response = await POST(request);

    expect(response.status).toBe(413);
    expect(uploadMock).not.toHaveBeenCalled();
  });

  it("returns 400 for malformed multipart data", async () => {
    const request = new Request(URL, {
      method: "POST",
      headers: { "content-type": "multipart/form-data; boundary=b" },
      body: "--b\r\nbroken",
    });

    const response = await POST(request);

    expect(response.status).toBe(400);
    expect(uploadMock).not.toHaveBeenCalled();
  });
});