"use client";

import {
  AlertTriangle,
  BookOpen,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  X,
} from "lucide-react";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";

import { DetailRow } from "@/components/dashboard/detail-row";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import {
  deleteDocument,
  DOCUMENT_STATUS_LABELS,
  documentType,
  fetchDocument,
  fetchDocuments,
  formatFileSize,
  knowledgeErrorMessage,
  uploadDocument,
} from "@/lib/knowledge-client";
import { canManageKnowledgeBase } from "@/lib/permissions";
import { cn, formatDateTime } from "@/lib/utils";
import type {
  KnowledgeDocumentRead,
  KnowledgeDocumentStatus,
  Page,
  UserRole,
} from "@/types/api";

const PAGE_SIZE = 20;

const COLUMNS = ["Document", "Type", "Size", "Status", "Updated"];

const STATUS_FILTERS: Array<{
  value: KnowledgeDocumentStatus | "all";
  label: string;
}> = [
  { value: "all", label: "All" },
  { value: "indexed", label: "Indexed" },
  { value: "pending", label: "Pending" },
  { value: "failed", label: "Failed" },
];

const STATUS_TONE: Record<
  KnowledgeDocumentStatus,
  "success" | "warning" | "danger"
> = {
  indexed: "success",
  pending: "warning",
  failed: "danger",
};

export function KnowledgeBaseView({ role }: { role: UserRole }) {
  const writer = canManageKnowledgeBase(role);

  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<
    KnowledgeDocumentStatus | "all"
  >("all");
  const [offset, setOffset] = useState(0);

  const [list, setList] = useState<Page<KnowledgeDocumentRead> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [showUpload, setShowUpload] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadTitle, setUploadTitle] = useState("");
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [notice, setNotice] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [detail, setDetail] = useState<KnowledgeDocumentRead | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailReloadKey, setDetailReloadKey] = useState(0);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const appliedSearch = useRef("");
  const detailSectionRef = useRef<HTMLElement>(null);

  // Debounce typing so each keystroke does not call the API.
  useEffect(() => {
    const timer = setTimeout(() => {
      const next = searchInput.trim();
      if (next === appliedSearch.current) return;
      appliedSearch.current = next;
      setLoading(true);
      setError(null);
      setSearch(next);
      setOffset(0);
    }, 350);
    return () => clearTimeout(timer);
  }, [searchInput]);

  useEffect(() => {
    const controller = new AbortController();

    fetchDocuments(
      {
        status: statusFilter === "all" ? undefined : statusFilter,
        search: search || undefined,
        limit: PAGE_SIZE,
        offset,
      },
      controller.signal,
    )
      .then((page) => {
        setList(page);
        setLoading(false);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setError(knowledgeErrorMessage(cause));
        setLoading(false);
      });

    return () => controller.abort();
  }, [search, statusFilter, offset, reloadKey]);

  useEffect(() => {
    if (!selectedId) return;

    const controller = new AbortController();

    fetchDocument(selectedId, controller.signal)
      .then((document) => {
        setDetail(document);
        setDetailLoading(false);
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setDetailError(knowledgeErrorMessage(cause));
        setDetail(null);
        setDetailLoading(false);
      });

    return () => controller.abort();
  }, [selectedId, detailReloadKey]);

  // On small screens the detail sits above the list. Bring it into view so a
  // tap on a document visibly opens it.
  useEffect(() => {
    if (!selectedId || detailLoading) return;
    if (typeof window.matchMedia !== "function") return;
    if (!window.matchMedia("(max-width: 639px)").matches) return;
    detailSectionRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "start",
    });
  }, [selectedId, detailLoading]);

  function beginRequest() {
    setLoading(true);
    setError(null);
  }

  function selectDocument(documentId: string) {
    if (documentId === selectedId) return;
    setSelectedId(documentId);
    setDetail(null);
    setDetailError(null);
    setDetailLoading(true);
    setConfirmDelete(false);
    setActionError(null);
  }

  function closeDetail() {
    setSelectedId(null);
    setDetail(null);
    setDetailError(null);
    setConfirmDelete(false);
  }

  function resetUpload() {
    setShowUpload(false);
    setUploadFile(null);
    setUploadTitle("");
    if (fileInputRef.current) fileInputRef.current.value = "";
  }

  async function handleUpload(event: FormEvent) {
    event.preventDefault();
    if (!writer || !uploadFile || uploading) return;

    const name = uploadFile.name.toLowerCase();
    if (!name.endsWith(".pdf") && !name.endsWith(".txt")) {
      setActionError("Choose a PDF or TXT file.");
      return;
    }
    if (uploadFile.size === 0) {
      setActionError("The file is empty. Choose a file with content.");
      return;
    }

    setUploading(true);
    setActionError(null);
    setNotice(null);

    try {
      const created = await uploadDocument(
        uploadFile,
        uploadTitle.trim() || undefined,
      );
      resetUpload();
      setSearchInput("");
      setSearch("");
      setStatusFilter("all");
      setOffset(0);
      setReloadKey((key) => key + 1);
      setSelectedId(created.id);
      setDetail(created);
      setDetailLoading(false);
      setDetailError(null);
      if (created.status === "failed") {
        setNotice(
          `Uploaded "${created.title}". Text extraction failed. Open the document to read the error.`,
        );
      } else if (created.status === "pending") {
        setNotice(`Uploaded "${created.title}". The text is being processed.`);
      } else {
        setNotice(
          `Uploaded "${created.title}". ${created.chunk_count} text ${
            created.chunk_count === 1 ? "chunk" : "chunks"
          } prepared for search.`,
        );
      }
    } catch (cause) {
      setActionError(knowledgeErrorMessage(cause, "write"));
    } finally {
      setUploading(false);
    }
  }

  async function handleDelete() {
    if (!writer || !selectedId || deleting) return;

    setDeleting(true);
    setActionError(null);

    try {
      await deleteDocument(selectedId);
      setNotice("Document deleted.");
      closeDetail();
      if (list && list.items.length === 1 && offset > 0) {
        setOffset((current) => Math.max(0, current - PAGE_SIZE));
      } else {
        setReloadKey((key) => key + 1);
      }
    } catch (cause) {
      setActionError(knowledgeErrorMessage(cause, "write"));
    } finally {
      setDeleting(false);
    }
  }

  const total = list?.total ?? 0;
  const pageStart = total === 0 ? 0 : offset + 1;
  const pageEnd = offset + (list?.items.length ?? 0);
  const hasPrevious = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;
  const filtered = search !== "" || statusFilter !== "all";

  const emptyTitle = filtered ? "No matching documents" : "No documents yet";
  const emptyDescription = filtered
    ? "Try another search or status filter."
    : "Upload a PDF or TXT file to build the approved answers for your team.";

  return (
    <>
      <section
        aria-labelledby="documents-heading"
        className="overflow-hidden rounded-2xl border border-border bg-card shadow-[0_1px_2px_rgba(16,16,20,0.03)]"
      >
        <header className="flex min-h-14 flex-wrap items-center justify-between gap-3 px-5 py-3">
          <div className="flex items-center gap-2.5">
            <h2
              id="documents-heading"
              className="text-[13px] font-semibold tracking-[-0.01em]"
            >
              All documents
            </h2>
            <span className="rounded-full bg-muted px-2 py-0.5 text-[11px] tabular-nums text-muted-foreground">
              {total} total
            </span>
          </div>
          {writer && (
            <Button
              size="sm"
              variant={showUpload ? "outline" : "default"}
              onClick={() => {
                if (showUpload) {
                  resetUpload();
                } else {
                  setActionError(null);
                  setNotice(null);
                  setShowUpload(true);
                }
              }}
            >
              {showUpload ? (
                <X className="size-3.5" aria-hidden="true" />
              ) : (
                <Plus className="size-3.5" aria-hidden="true" />
              )}
              {showUpload ? "Close" : "Upload document"}
            </Button>
          )}
        </header>

        {showUpload && writer && (
          <form
            onSubmit={handleUpload}
            className="border-t border-border bg-muted/20 px-5 py-4"
          >
            <div className="grid gap-3 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto] sm:items-end">
              <div className="space-y-1.5">
                <label
                  htmlFor="knowledge-file"
                  className="text-[11px] font-medium text-muted-foreground"
                >
                  PDF or TXT file
                </label>
                <input
                  ref={fileInputRef}
                  id="knowledge-file"
                  type="file"
                  accept=".pdf,.txt,application/pdf,text/plain"
                  onChange={(event) => {
                    setUploadFile(event.target.files?.[0] ?? null);
                    setActionError(null);
                  }}
                  className="block h-9 w-full cursor-pointer rounded-lg border border-input bg-card px-2 text-[12px] text-muted-foreground outline-none file:mr-3 file:rounded-md file:border-0 file:bg-muted file:px-2 file:py-1 file:text-[11px] file:font-medium file:text-foreground focus-visible:border-foreground/40 focus-visible:ring-2 focus-visible:ring-ring/15"
                />
              </div>
              <div className="space-y-1.5">
                <label
                  htmlFor="knowledge-title"
                  className="text-[11px] font-medium text-muted-foreground"
                >
                  Title (optional)
                </label>
                <Input
                  id="knowledge-title"
                  value={uploadTitle}
                  maxLength={255}
                  onChange={(event) => setUploadTitle(event.target.value)}
                  placeholder="Defaults to the file name"
                  className="h-9 rounded-lg"
                />
              </div>
              <div className="flex gap-2">
                <Button type="submit" disabled={!uploadFile || uploading}>
                  {uploading ? (
                    <Loader2
                      className="size-3.5 animate-spin"
                      aria-hidden="true"
                    />
                  ) : (
                    <Upload className="size-3.5" aria-hidden="true" />
                  )}
                  Upload
                </Button>
                <Button variant="outline" onClick={resetUpload}>
                  Cancel
                </Button>
              </div>
            </div>
            <p className="mt-2 text-[11px] text-muted-foreground">
              PDF and TXT files only. Scanned PDFs without a text layer cannot
              be indexed.
            </p>
          </form>
        )}

        {notice && (
          <div
            role="status"
            className="border-t border-border bg-success/5 px-5 py-2 text-xs text-success"
          >
            {notice}
          </div>
        )}
        {actionError && (
          <div
            role="alert"
            className="border-t border-border bg-destructive/5 px-5 py-2 text-xs text-destructive"
          >
            {actionError}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-2 border-t border-border px-5 py-3">
          <Input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search by title"
            aria-label="Search documents by title"
            className="h-9 max-w-64 rounded-lg"
          />
          <div
            role="group"
            aria-label="Filter documents by status"
            className="flex flex-wrap gap-1"
          >
            {STATUS_FILTERS.map((filter) => (
              <button
                key={filter.value}
                type="button"
                onClick={() => {
                  if (filter.value === statusFilter) return;
                  beginRequest();
                  setStatusFilter(filter.value);
                  setOffset(0);
                }}
                aria-pressed={statusFilter === filter.value}
                className={cn(
                  "rounded-md px-2 py-1.5 text-[11px] font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring/30",
                  statusFilter === filter.value
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground",
                )}
              >
                {filter.label}
              </button>
            ))}
          </div>
        </div>

        {selectedId && (
          <section
            ref={detailSectionRef}
            aria-labelledby="document-detail-heading"
            className="scroll-mt-16 border-t border-border bg-muted/10"
          >
            {detailLoading ? (
              <div
                className="flex items-center gap-2 px-5 py-6 text-[13px] text-muted-foreground"
                aria-busy="true"
              >
                <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                Loading document…
              </div>
            ) : detailError ? (
              <div role="alert" className="px-5 py-6 text-center">
                <p className="text-sm font-medium">Could not load this document</p>
                <p className="mt-1.5 text-[13px] text-muted-foreground">
                  {detailError}
                </p>
                <Button
                  variant="outline"
                  size="sm"
                  className="mt-3"
                  onClick={() => {
                    setDetailLoading(true);
                    setDetailError(null);
                    setDetailReloadKey((key) => key + 1);
                  }}
                >
                  <RefreshCw className="size-3.5" aria-hidden="true" />
                  Try again
                </Button>
              </div>
            ) : detail ? (
              <div className="px-5 py-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3
                        id="document-detail-heading"
                        className="truncate text-[15px] font-semibold tracking-[-0.01em]"
                      >
                        {detail.title}
                      </h3>
                      <StatusBadge tone={STATUS_TONE[detail.status]}>
                        {DOCUMENT_STATUS_LABELS[detail.status]}
                      </StatusBadge>
                    </div>
                    <p className="mt-1 text-[11px] text-muted-foreground">
                      {documentType(detail)}
                      {detail.original_filename
                        ? ` · ${detail.original_filename}`
                        : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {writer ? (
                      <Button
                        variant="destructive"
                        size="sm"
                        onClick={() => setConfirmDelete(true)}
                        disabled={deleting}
                      >
                        <Trash2 className="size-3.5" aria-hidden="true" />
                        Delete
                      </Button>
                    ) : (
                      <Badge variant="muted">Read only</Badge>
                    )}
                    <Button variant="ghost" size="sm" onClick={closeDetail}>
                      Close
                    </Button>
                  </div>
                </div>

                {confirmDelete && writer && (
                  <div
                    role="alertdialog"
                    aria-labelledby="delete-document-heading"
                    className="mt-3 rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3"
                  >
                    <p
                      id="delete-document-heading"
                      className="text-[13px] font-medium text-destructive"
                    >
                      Delete “{detail.title}”?
                    </p>
                    <p className="mt-1 text-xs text-muted-foreground">
                      This removes the file and its indexed text. This cannot be
                      undone.
                    </p>
                    <div className="mt-3 flex gap-2">
                      <Button
                        variant="destructive"
                        size="sm"
                        onClick={() => void handleDelete()}
                        disabled={deleting}
                      >
                        {deleting ? (
                          <Loader2
                            className="size-3.5 animate-spin"
                            aria-hidden="true"
                          />
                        ) : (
                          <Trash2 className="size-3.5" aria-hidden="true" />
                        )}
                        Delete document
                      </Button>
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setConfirmDelete(false)}
                        disabled={deleting}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                )}

                <dl className="mt-3 divide-y divide-border">
                  <DetailRow label="File type">
                    {documentType(detail)}
                  </DetailRow>
                  <DetailRow label="File size">
                    {formatFileSize(detail.file_size)}
                  </DetailRow>
                  <DetailRow label="Indexed text">
                    {detail.chunk_count} {detail.chunk_count === 1 ? "chunk" : "chunks"}
                  </DetailRow>
                  <DetailRow label="Added">
                    {formatDateTime(detail.created_at)}
                  </DetailRow>
                  <DetailRow label="Updated">
                    {formatDateTime(detail.updated_at)}
                  </DetailRow>
                  {detail.source_url && (
                    <DetailRow label="Source">
                      <a
                        href={detail.source_url}
                        target="_blank"
                        rel="noreferrer"
                        className="truncate text-brand underline-offset-4 hover:underline"
                      >
                        {detail.source_url}
                      </a>
                    </DetailRow>
                  )}
                </dl>

                {detail.error_message && (
                  <div
                    role="alert"
                    className="mt-3 rounded-xl border border-destructive/30 bg-destructive/5 px-4 py-3 text-xs text-destructive"
                  >
                    <p className="font-medium">Extraction failed</p>
                    <p className="mt-1 text-muted-foreground">
                      {detail.error_message}
                    </p>
                  </div>
                )}
              </div>
            ) : null}
          </section>
        )}

        <div className="hidden border-t border-border sm:block">
          <table className="w-full border-collapse text-left">
            <thead>
              <tr className="bg-muted/40 text-[11px] tracking-[0.04em] text-muted-foreground">
                {COLUMNS.map((column) => (
                  <th key={column} scope="col" className="px-5 py-2 font-medium">
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {loading && !list ? (
                [0, 1, 2].map((index) => (
                  <tr key={index} aria-hidden="true">
                    <td colSpan={COLUMNS.length} className="px-5 py-2.5">
                      <div className="h-9 animate-pulse rounded-lg bg-muted/60" />
                    </td>
                  </tr>
                ))
              ) : error ? (
                <tr>
                  <td colSpan={COLUMNS.length}>
                    <div role="alert" className="px-5 py-10 text-center">
                      <span className="mx-auto grid size-10 place-items-center rounded-xl border border-border bg-muted/50 text-muted-foreground">
                        <AlertTriangle className="size-[18px]" aria-hidden="true" />
                      </span>
                      <p className="mt-3.5 text-sm font-medium">
                        Could not load documents
                      </p>
                      <p className="mt-1.5 text-[13px] text-muted-foreground">
                        {error}
                      </p>
                      <Button
                        variant="outline"
                        size="sm"
                        className="mt-4"
                        onClick={() => {
                          beginRequest();
                          setReloadKey((key) => key + 1);
                        }}
                      >
                        <RefreshCw className="size-3.5" aria-hidden="true" />
                        Try again
                      </Button>
                    </div>
                  </td>
                </tr>
              ) : list && list.items.length > 0 ? (
                list.items.map((document) => (
                  <tr
                    key={document.id}
                    className={cn(
                      "border-t border-border transition-colors hover:bg-muted/30",
                      document.id === selectedId && "bg-muted/40",
                    )}
                  >
                    <td className="max-w-80 px-5 py-3">
                      <button
                        type="button"
                        onClick={() => selectDocument(document.id)}
                        aria-current={
                          document.id === selectedId ? "true" : undefined
                        }
                        className="block max-w-full truncate text-left text-[13px] font-medium underline-offset-4 outline-none hover:underline focus-visible:ring-2 focus-visible:ring-ring/30"
                      >
                        {document.title}
                      </button>
                      {document.original_filename && (
                        <span className="mt-0.5 block truncate text-[11px] text-muted-foreground">
                          {document.original_filename}
                        </span>
                      )}
                    </td>
                    <td className="px-5 py-3 text-[12px] text-muted-foreground">
                      {documentType(document)}
                    </td>
                    <td className="px-5 py-3 text-[12px] whitespace-nowrap text-muted-foreground">
                      {formatFileSize(document.file_size)}
                    </td>
                    <td className="px-5 py-3">
                      <StatusBadge tone={STATUS_TONE[document.status]}>
                        {DOCUMENT_STATUS_LABELS[document.status]}
                      </StatusBadge>
                    </td>
                    <td className="px-5 py-3 text-[12px] whitespace-nowrap text-muted-foreground">
                      {formatDateTime(document.updated_at)}
                    </td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td colSpan={COLUMNS.length}>
                    <EmptyState
                      icon={BookOpen}
                      title={emptyTitle}
                      description={emptyDescription}
                      action={
                        writer && !filtered ? (
                          <Button
                            size="sm"
                            onClick={() => {
                              setActionError(null);
                              setNotice(null);
                              setShowUpload(true);
                            }}
                          >
                            <Plus className="size-3.5" aria-hidden="true" />
                            Upload document
                          </Button>
                        ) : undefined
                      }
                    />
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="border-t border-border sm:hidden">
          {loading && !list ? (
            <div
              className="space-y-2 p-3"
              aria-busy="true"
              aria-label="Loading documents"
            >
              {[0, 1, 2].map((index) => (
                <div
                  key={index}
                  className="h-16 animate-pulse rounded-xl bg-muted/60"
                />
              ))}
            </div>
          ) : error ? (
            <div role="alert" className="px-5 py-10 text-center">
              <p className="text-[13px] font-medium">Could not load documents</p>
              <p className="mt-1 text-xs text-muted-foreground">{error}</p>
              <Button
                variant="outline"
                size="sm"
                className="mt-3"
                onClick={() => {
                  beginRequest();
                  setReloadKey((key) => key + 1);
                }}
              >
                <RefreshCw className="size-3.5" aria-hidden="true" />
                Try again
              </Button>
            </div>
          ) : list && list.items.length > 0 ? (
            <ul className="divide-y divide-border">
              {list.items.map((document) => (
                <li key={document.id}>
                  <button
                    type="button"
                    onClick={() => selectDocument(document.id)}
                    aria-current={
                      document.id === selectedId ? "true" : undefined
                    }
                    className={cn(
                      "block w-full px-5 py-3 text-left transition-colors outline-none hover:bg-muted/30 focus-visible:ring-2 focus-visible:ring-ring/30 focus-visible:ring-inset",
                      document.id === selectedId && "bg-muted/50",
                    )}
                  >
                    <span className="flex items-center justify-between gap-2">
                      <span className="truncate text-[13px] font-medium">
                        {document.title}
                      </span>
                      <StatusBadge tone={STATUS_TONE[document.status]}>
                        {DOCUMENT_STATUS_LABELS[document.status]}
                      </StatusBadge>
                    </span>
                    <span className="mt-1 block truncate text-[11px] text-muted-foreground">
                      {documentType(document)} ·{" "}
                      {formatFileSize(document.file_size)} ·{" "}
                      {formatDateTime(document.updated_at)}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <EmptyState
              icon={BookOpen}
              title={emptyTitle}
              description={emptyDescription}
              action={
                writer && !filtered ? (
                  <Button
                    size="sm"
                    onClick={() => {
                      setActionError(null);
                      setNotice(null);
                      setShowUpload(true);
                    }}
                  >
                    <Plus className="size-3.5" aria-hidden="true" />
                    Upload document
                  </Button>
                ) : undefined
              }
            />
          )}
        </div>

        <footer className="flex items-center justify-between gap-2 border-t border-border px-5 py-2.5">
          <span className="text-[11px] tabular-nums text-muted-foreground">
            {total === 0
              ? "0 of 0"
              : `${pageStart}–${pageEnd} of ${total}`}
          </span>
          <div className="flex items-center gap-1">
            <Button
              variant="outline"
              size="sm"
              disabled={!hasPrevious}
              onClick={() => {
                beginRequest();
                setOffset((current) => Math.max(0, current - PAGE_SIZE));
              }}
            >
              Previous
            </Button>
            <Button
              variant="outline"
              size="sm"
              disabled={!hasNext}
              onClick={() => {
                beginRequest();
                setOffset((current) => current + PAGE_SIZE);
              }}
            >
              Next
            </Button>
          </div>
        </footer>
      </section>
    </>
  );
}
