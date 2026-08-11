"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { getToken } from "../lib/auth.mjs";
import { Icon, fileIconFor } from "./Icon";

const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";

async function readErrorDetail(response: Response): Promise<string | null> {
  try {
    const body = (await response.json()) as { detail?: unknown };
    if (typeof body.detail === "string") return body.detail;
  } catch {
    /* non-JSON error bodies are ignored */
  }
  return null;
}

type LoadState = { phase: "loading" } | { phase: "ready" } | { phase: "error"; message: string };

const IOS_INLINE_PDF_WEAK = /iP(hone|ad|od)/.test(
  typeof navigator !== "undefined" ? navigator.userAgent : ""
);

export function DocumentViewer({
  assetId,
  assetName,
  mimeType,
  accessKey,
  onClose,
}: {
  assetId: string;
  assetName: string;
  mimeType?: string | null;
  accessKey?: string | null;
  onClose: () => void;
}) {
  const [state, setState] = useState<LoadState>({ phase: "loading" });
  const [mode, setMode] = useState<"native" | "pdfjs">("native");
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const blobRef = useRef<Blob | null>(null);
  const isPdf = Boolean(mimeType && mimeType.includes("pdf"));
  const isImage = mimeType?.startsWith("image/") ?? false;

  useEffect(() => {
    let cancelled = false;
    let url: string | null = null;

    async function load() {
      const token = getToken();
      if (!token) {
        setState({ phase: "error", message: "You must be signed in to view documents." });
        return;
      }
      try {
        const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
        if (accessKey) headers["X-Access-Key"] = accessKey;
        const response = await fetch(`${GATEWAY_URL}/api/assets/${assetId}/content`, { headers });
        if (response.status === 403) {
          const detail = await readErrorDetail(response);
          setState({ phase: "error", message: detail ?? "Access denied: you are not authorized to view this document." });
          return;
        }
        if (response.status === 404) {
          const detail = await readErrorDetail(response);
          setState({ phase: "error", message: detail ?? "Document not found." });
          return;
        }
        if (!response.ok) {
          const detail = await readErrorDetail(response);
          setState({ phase: "error", message: detail ?? `Unable to load document (HTTP ${response.status}).` });
          return;
        }
        const data = await response.arrayBuffer();
        if (cancelled) return;
        const type = response.headers.get("content-type") || mimeType || "application/octet-stream";
        const blob = new Blob([data], { type });
        blobRef.current = blob;
        url = URL.createObjectURL(blob);
        setBlobUrl(url);
        setState({ phase: "ready" });
        if (isPdf && IOS_INLINE_PDF_WEAK) setMode("pdfjs");
      } catch {
        if (!cancelled) {
          setState({ phase: "error", message: "Network error while loading the document." });
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
      if (url) URL.revokeObjectURL(url);
    };
  }, [assetId, mimeType, isPdf, accessKey]);

  const download = useCallback(() => {
    if (!blobRef.current) return;
    const url = URL.createObjectURL(blobRef.current);
    const link = document.createElement("a");
    link.href = url;
    link.download = assetName || "document";
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 2000);
  }, [assetName]);

  if (state.phase === "loading") {
    return (
      <div className="text-center py-5">
        <span className="spinner-border text-light" role="status" aria-hidden="true" />
        <div className="text-dim mt-2">Decrypting and loading document…</div>
      </div>
    );
  }

  if (state.phase === "error") {
    return (
      <div className="text-center py-5">
        <Icon task="docPdf" size="2.6rem" className="text-bad" />
        <p className="text-bad mt-3 mb-0" style={{ fontWeight: 600 }}>
          Preview unavailable
        </p>
        <p className="text-dim">{state.message}</p>
      </div>
    );
  }

  if (isImage) {
    return (
      <div>
        <ViewerToolbar
          isPdf={false}
          canPdf={false}
          mode="native"
          onToggle={() => undefined}
          onDownload={download}
          onClose={onClose}
        />
        {blobUrl && (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={blobUrl}
            alt={assetName}
            className="w-100"
            style={{ borderRadius: "var(--jc-radius-sm)", maxHeight: "72vh", objectFit: "contain" }}
          />
        )}
      </div>
    );
  }

  if (!isPdf) {
    return (
      <div>
        <ViewerToolbar
          isPdf={false}
          canPdf={false}
          mode="native"
          onToggle={() => undefined}
          onDownload={download}
          onClose={onClose}
        />
        <div className="text-center py-5">
          <Icon task={fileIconFor(mimeType ?? "")} size="3rem" className="text-dim" />
          <p className="mt-3 mb-0 fw-semibold">No inline preview for this file type</p>
          <p className="text-dim">Use Download to open {assetName} in your desktop application.</p>
        </div>
      </div>
    );
  }

  return (
    <div>
      <ViewerToolbar
        isPdf
        canPdf
        mode={mode}
        onToggle={() => setMode((m) => (m === "native" ? "pdfjs" : "native"))}
        onDownload={download}
        onClose={onClose}
      />
      {mode === "native" ? (
        // eslint-disable-next-line jsx-a11y/iframe-has-title
        <iframe
          key={blobUrl}
          title={`Document preview: ${assetName}`}
          src={blobUrl ?? undefined}
          className="jc-pdf-frame"
          sandbox="allow-same-origin"
        />
      ) : (
        blobRef.current && <PdfJsRenderer blob={blobRef.current} />
      )}
    </div>
  );
}

function ViewerToolbar({
  isPdf,
  canPdf,
  mode,
  onToggle,
  onDownload,
  onClose,
}: {
  isPdf: boolean;
  canPdf: boolean;
  mode: "native" | "pdfjs";
  onToggle: () => void;
  onDownload: () => void;
  onClose: () => void;
}) {
  return (
    <div className="d-flex align-items-center gap-2 mb-2 flex-wrap">
      <Icon task={isPdf ? "docPdf" : "docGeneric"} className="text-dim" size="1.3rem" />
      <span className="fw-semibold" style={{ marginRight: "auto" }}>
        {isPdf ? (mode === "native" ? "Browser PDF renderer" : "JusticeChain PDF renderer") : "Document"}
      </span>
      {canPdf && (
        <button type="button" className="btn-glass btn-glass-ghost btn-sm" onClick={onToggle}>
          {mode === "native" ? "Switch to built-in renderer" : "Switch to browser viewer"}
        </button>
      )}
      <button type="button" className="btn-icon" onClick={onDownload} aria-label="Download document">
        <Icon task="download" size="1.05rem" />
      </button>
      <button type="button" className="btn-icon is-danger" onClick={onClose} aria-label="Close preview">
        <Icon task="close" size="1.05rem" />
      </button>
    </div>
  );
}

function PdfJsRenderer({ blob }: { blob: Blob }) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const docRef = useRef<import("pdfjs-dist").PdfDocumentProxy | null>(null);
  const renderTaskRef = useRef<import("pdfjs-dist").PdfRenderTask | null>(null);
  const pageRef = useRef(1);
  const scaleRef = useRef(1.15);
  const [numPages, setNumPages] = useState(0);
  const [page, setPage] = useState(1);
  const [scale, setScale] = useState(1.15);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    let doc: import("pdfjs-dist").PdfDocumentProxy | null = null;

    async function open() {
      try {
        const pdfjs = await import("pdfjs-dist");
        pdfjs.GlobalWorkerOptions.workerSrc = "/pdf.worker.min.js";
        const data = await blob.arrayBuffer();
        doc = await pdfjs.getDocument({ data }).promise;
        if (cancelled) {
          void doc.destroy();
          return;
        }
        docRef.current = doc;
        setNumPages(doc.numPages);
        void render();
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "PDF renderer failed.");
      }
    }

    void open();
    return () => {
      cancelled = true;
      renderTaskRef.current?.cancel();
      renderTaskRef.current = null;
      if (docRef.current) {
        void docRef.current.destroy();
        docRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [blob]);

  async function render() {
    const pdfDoc = docRef.current;
    const canvas = canvasRef.current;
    if (!pdfDoc || !canvas) return;
    try {
      renderTaskRef.current?.cancel();
      const pdfPage = await pdfDoc.getPage(pageRef.current);
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const wrapWidth = wrapRef.current?.clientWidth ?? 620;
      const baseVp = pdfPage.getViewport({ scale: 1 });
      const fit = Math.max(0.35, Math.min(1.5, wrapWidth / baseVp.width));
      const viewport = pdfPage.getViewport({ scale: Math.min(scaleRef.current, fit) });
      canvas.width = Math.floor(viewport.width * dpr);
      canvas.height = Math.floor(viewport.height * dpr);
      canvas.style.width = `${Math.floor(viewport.width)}px`;
      canvas.style.height = `${Math.floor(viewport.height)}px`;
      const context = canvas.getContext("2d");
      if (!context) return;
      const renderTask = pdfPage.render({
        canvasContext: context,
        viewport,
        transform: dpr !== 1 ? [dpr, 0, 0, dpr, 0, 0] : undefined,
      });
      renderTaskRef.current = renderTask;
      await renderTask.promise;
    } catch (err) {
      if (err instanceof Error && err.name !== "RenderingCancelledException") {
        setError(err instanceof Error ? err.message : "PDF render failed.");
      }
    }
  }

  useEffect(() => {
    renderTaskRef.current?.cancel();
    void render();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [page, scale]);

  function first() {
    pageRef.current = 1;
    setPage(1);
  }

  function go(delta: number) {
    const next = Math.min(Math.max(1, pageRef.current + delta), numPages || 1);
    pageRef.current = next;
    setPage(next);
  }

  function zoom(delta: number) {
    const next = Math.min(2.4, Math.max(0.5, scaleRef.current + delta));
    scaleRef.current = next;
    setScale(next);
  }

  if (error) {
    return (
      <div className="text-center py-5">
        <Icon task="docPdf" size="2.6rem" className="text-bad" />
        <p className="text-bad mt-3 mb-0" style={{ fontWeight: 600 }}>PDF renderer error</p>
        <p className="text-dim">{error}</p>
        <p className="text-dim">Try the browser PDF renderer instead.</p>
      </div>
    );
  }

  return (
    <div>
      <div className="d-flex align-items-center gap-2 mb-2 flex-wrap">
        <button type="button" className="btn-icon" onClick={first} aria-label="First page">
          <Icon name="skip-start-fill" size="1rem" />
        </button>
        <button type="button" className="btn-icon" onClick={() => go(-1)} disabled={page <= 1} aria-label="Previous page">
          <Icon name="chevron-left" size="1.05rem" />
        </button>
        <span className="form-control-glass" style={{ padding: "0.2rem 0.6rem", fontSize: "0.82rem" }}>
          {numPages === 0 ? "…" : `${page} / ${numPages}`}
        </span>
        <button type="button" className="btn-icon" onClick={() => go(1)} disabled={page >= numPages} aria-label="Next page">
          <Icon name="chevron-right" size="1.05rem" />
        </button>
        <span className="ms-auto d-flex align-items-center gap-2">
          <button type="button" className="btn-icon" onClick={() => zoom(-0.25)} aria-label="Zoom out">
            <Icon task="zoomOut" size="1.05rem" />
          </button>
          <span className="text-dim" style={{ fontSize: "0.8rem", minWidth: 40, textAlign: "center" }}>
            {Math.round(scale * 100)}%
          </span>
          <button type="button" className="btn-icon" onClick={() => zoom(0.25)} aria-label="Zoom in">
            <Icon task="zoomIn" size="1.05rem" />
          </button>
        </span>
      </div>
      <div ref={wrapRef} className="jc-pdf-canvas-wrap">
        <canvas ref={canvasRef} className="jc-pdf-canvas" />
      </div>
    </div>
  );
}