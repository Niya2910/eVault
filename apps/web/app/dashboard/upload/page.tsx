"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";

import PortalShell from "../../../components/PortalShell";
import { Icon, fileIconFor } from "../../../components/Icon";
import {
  isAllowedFile,
  isTooLarge,
  formatBytes,
  formatDate,
  errorMessageFor,
} from "../../../lib/assets.mjs";
import {
  ROLES,
  canUpload,
  canVerify,
  canViewAll,
  getToken,
  getUser,
} from "../../../lib/auth.mjs";
import { trustLabel, trustColor, verifyMessage } from "../../../lib/trust.mjs";

const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";

const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;
const ACCEPT = ".pdf,.docx,.png,.jpg,.jpeg";

type Asset = {
  asset_id: string;
  asset_name: string;
  asset_type: string;
  file_size: number;
  created_at: string;
  status: string;
  mime_type: string;
  owner_id?: string;
  integrity_status?: string;
  content_hash?: string | null;
  transaction_id?: string | null;
};

type User = {
  email?: string;
  role: string;
  user_id?: string;
};

type VerifyResult = {
  status: string;
  expected_hash?: string | null;
  actual_hash?: string | null;
  verified_at?: string;
  record?: {
    transaction_id?: string;
    timestamp?: string;
  } | null;
};

type AuditEvent = {
  event_id: string;
  event_type: string;
  actor_user_id: string;
  asset_id: string;
  timestamp: string;
  metadata?: Record<string, unknown>;
};

type UploadState =
  | { phase: "idle" | "uploading"; progress: number }
  | { phase: "success"; message: string }
  | { phase: "error"; message: string };

export default function UploadDashboard() {
  const [user, setUser] = useState<User | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [uploadState, setUploadState] = useState<UploadState>({ phase: "idle", progress: 0 });
  const [dragActive, setDragActive] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [verifyResult, setVerifyResult] = useState<VerifyResult | null>(null);
  const [auditOpen, setAuditOpen] = useState(false);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const [auditAsset, setAuditAsset] = useState<Asset | null>(null);
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("all");
  const [statusFilter, setStatusFilter] = useState("all");

  const router = useRouter();

  useEffect(() => {
    const current = getUser();
    if (!current) return;
    // RBAC: block direct deep-links to Secure Vault for non-JUDGE roles.
    if (current.role !== ROLES.JUDGE) router.replace("/dashboard");
    setUser(current);
  }, [router]);

  const refreshAssets = useCallback(async () => {
    const token = getToken();
    if (!token) return;
    try {
      const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
      const response = await fetch(`${GATEWAY_URL}/api/assets`, { headers });
      if (!response.ok) return;
      const data = await response.json();
      const currentUser = getUser();
      const raw = Array.isArray(data) ? data : [];
      const visible =
        currentUser && !canViewAll(currentUser.role)
          ? raw.filter((asset: Asset) => asset.owner_id === currentUser.user_id)
          : raw;
      setAssets(visible);
    } catch {
      setAssets([]);
    }
  }, []);

  useEffect(() => {
    if (user) void refreshAssets();
  }, [user, refreshAssets]);

  const types = useMemo(() => Array.from(new Set(assets.map((a) => a.asset_type).filter(Boolean))), [assets]);
  const statuses = useMemo(() => Array.from(new Set(assets.map((a) => a.status).filter(Boolean))), [assets]);

  const filteredAssets = useMemo(() => {
    const q = query.trim().toLowerCase();
    return assets.filter((asset) => {
      if (q && !asset.asset_name.toLowerCase().includes(q)) return false;
      if (typeFilter !== "all" && asset.asset_type !== typeFilter) return false;
      if (statusFilter !== "all" && asset.status !== statusFilter) return false;
      return true;
    });
  }, [assets, query, typeFilter, statusFilter]);

  function uploadFile(file: File): void {
    if (!isAllowedFile(file)) {
      setUploadState({ phase: "error", message: "Unsupported file type. Allowed: PDF, DOCX, PNG, JPG." });
      return;
    }
    if (isTooLarge(file)) {
      setUploadState({ phase: "error", message: `File too large (max ${formatBytes(MAX_UPLOAD_BYTES)}).` });
      return;
    }

    setUploadState({ phase: "uploading", progress: 0 });

    const form = new FormData();
    form.append("file", file);
    const currentUser = getUser();
    form.append("owner_id", currentUser?.user_id || "anonymous");

    const request = new XMLHttpRequest();
    request.open("POST", `${GATEWAY_URL}/api/assets/upload`);
    const token = getToken();
    if (token) request.setRequestHeader("Authorization", `Bearer ${token}`);

    request.upload.onprogress = (event) => {
      if (event.lengthComputable) {
        setUploadState({ phase: "uploading", progress: Math.round((event.loaded / event.total) * 100) });
      }
    };

    request.onload = () => {
      if (request.status === 201) {
        setUploadState({ phase: "success", message: "Upload successful." });
        void refreshAssets();
      } else {
        let detail = "Upload failed. Please try again.";
        try {
          const body = JSON.parse(request.responseText);
          if (body && typeof body.detail === "string") detail = body.detail;
        } catch {
          detail = errorMessageFor(request.status);
        }
        setUploadState({ phase: "error", message: detail });
      }
    };

    request.onerror = () => {
      setUploadState({ phase: "error", message: "Network error during upload. Please try again." });
    };

    request.send(form);
  }

  function onDrop(event: React.DragEvent) {
    event.preventDefault();
    setDragActive(false);
    const file = event.dataTransfer.files?.[0];
    if (file) uploadFile(file);
  }

  async function verifyIntegrity(asset: Asset): Promise<void> {
    const token = getToken();
    if (!token) return;
    try {
      const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
      const response = await fetch(`${GATEWAY_URL}/api/assets/${asset.asset_id}/verify`, {
        method: "POST",
        headers,
      });
      if (!response.ok) throw new Error(`verify responded ${response.status}`);
      setVerifyResult((await response.json()) as VerifyResult);
      void refreshAssets();
    } catch {
      setVerifyResult({ status: "ERROR", actual_hash: null });
    }
  }

  async function openAudit(asset: Asset): Promise<void> {
    const token = getToken();
    if (!token) return;
    try {
      const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
      const response = await fetch(`${GATEWAY_URL}/api/assets/${asset.asset_id}/audit`, { headers });
      if (!response.ok) throw new Error(`audit responded ${response.status}`);
      const body = (await response.json()) as { events: AuditEvent[] };
      setAuditEvents(Array.isArray(body.events) ? body.events : []);
    } catch {
      setAuditEvents([]);
    }
    setAuditAsset(asset);
    setVerifyResult(null);
    setAuditOpen(true);
  }

  return (
    <PortalShell active="vault">
      <div className="mb-4 d-flex flex-wrap align-items-start justify-content-between gap-3">
        <div>
          <h1 className="h3 fw-semibold mb-1">Secure Vault</h1>
          <p className="text-dim mb-0" style={{ fontSize: "0.92rem" }}>
            {user
              ? canUpload(user.role)
                ? "Files are AES-256-GCM encrypted before storage. Accepted: PDF, DOCX, PNG, JPG (max 25 MB)."
                : "Read-only view. Upload is restricted to JUDGE, ADMIN and LAWYER roles."
              : "Loading profile…"}
          </p>
        </div>
        <span className="glass-chip">
          <Icon name="shield-check" size="0.9rem" className="text-ok" />
          Integrity anchored
        </span>
      </div>

      {user && canUpload(user.role) ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={onDrop}
          className="glass-panel metal-edge"
          style={{
            padding: "2.6rem 1.4rem",
            textAlign: "center",
            borderStyle: "dashed",
            cursor: "pointer",
            background: dragActive ? "rgba(79,142,255,0.14)" : undefined,
            borderColor: dragActive ? "var(--jc-accent)" : undefined,
          }}
        >
          <Icon task="upload" size="2.4rem" className="text-dim d-block mx-auto" />
          <p className="text-dim mt-2 mb-3" style={{ fontSize: "0.95rem" }}>
            Drag &amp; drop a document here, or
          </p>
          <button onClick={() => inputRef.current?.click()} className="btn btn-glass btn-glass-accent d-inline-flex align-items-center gap-2">
            <Icon task="folder" size="1.05rem" />
            Browse files
          </button>
          <input
            ref={inputRef}
            type="file"
            accept={ACCEPT}
            hidden
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) uploadFile(file);
              e.target.value = "";
            }}
          />
        </div>
      ) : (
        <div className="glass-panel p-4 d-flex align-items-center gap-3">
          <Icon task="vault" size="1.6rem" className="text-faint" />
          <p className="text-dim mb-0">
            Upload is restricted to <strong>JUDGE</strong>, <strong>ADMIN</strong> and <strong>LAWYER</strong> roles. You can still view and download documents you have access to.
          </p>
        </div>
      )}

      {uploadState.phase === "uploading" && (
        <div className="mt-4 glass-panel p-3">
          <div className="d-flex justify-content-between small text-dim mb-1">
            <span>Encrypting and uploading…</span>
            <span>{uploadState.progress}%</span>
          </div>
          <div style={{ background: "rgba(255,255,255,0.1)", borderRadius: 6, height: 10, overflow: "hidden" }}>
            <div
              style={{
                background: "linear-gradient(90deg, var(--jc-accent), var(--jc-accent-2))",
                height: "100%",
                width: `${uploadState.progress}%`,
                transition: "width 0.2s ease",
              }}
            />
          </div>
        </div>
      )}
      {(uploadState.phase === "success" || uploadState.phase === "error") && (
        <div
          className="glass-panel p-3 mt-4 d-flex align-items-center gap-2"
          style={{
            borderColor: uploadState.phase === "success" ? "var(--jc-ok)" : "var(--jc-bad)",
            color: uploadState.phase === "success" ? "var(--jc-ok)" : "#fca5a5",
          }}
        >
          <Icon task={uploadState.phase === "success" ? "check" : "close"} />
          <span>{uploadState.message}</span>
        </div>
      )}

      {verifyResult && <TrustCard result={verifyResult} onClose={() => setVerifyResult(null)} />}

      <section className="mt-4">
        <div className="d-flex flex-wrap align-items-center gap-2 mb-3">
          <h2 className="h5 fw-semibold mb-0 me-auto">Stored Documents</h2>
          <button
            type="button"
            className={`btn-icon${filtersOpen ? " is-accent" : ""}`}
            onClick={() => setFiltersOpen((v) => !v)}
            aria-expanded={filtersOpen}
            aria-label="Toggle filters"
          >
            <Icon task="filter" size="1.05rem" />
          </button>
        </div>

        {filtersOpen && (
          <div className="glass-panel p-3 mb-3">
            <div className="row g-2 align-items-end">
              <div className="col-12 col-md-5">
                <label htmlFor="asset-search" className="form-label small text-dim">
                  Search
                </label>
                <div className="position-relative">
                  <Icon task="search" size="0.95rem" className="text-faint position-absolute top-50 translate-middle-y start-0 ms-3" />
                  <input
                    id="asset-search"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    className="form-control-glass w-100"
                    placeholder="Search by file name…"
                    style={{ paddingLeft: "2.3rem" }}
                  />
                </div>
              </div>
              <div className="col-6 col-md-3">
                <label htmlFor="type-filter" className="form-label small text-dim">
                  Type
                </label>
                <select
                  id="type-filter"
                  value={typeFilter}
                  onChange={(e) => setTypeFilter(e.target.value)}
                  className="form-select form-select-glass w-100"
                >
                  <option value="all">All types</option>
                  {types.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-6 col-md-3">
                <label htmlFor="status-filter" className="form-label small text-dim">
                  Status
                </label>
                <select
                  id="status-filter"
                  value={statusFilter}
                  onChange={(e) => setStatusFilter(e.target.value)}
                  className="form-select form-select-glass w-100"
                >
                  <option value="all">All statuses</option>
                  {statuses.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
              <div className="col-12 col-md-1 d-flex justify-content-md-end">
                <button
                  type="button"
                  className="btn btn-glass btn-glass-ghost w-100"
                  onClick={() => {
                    setQuery("");
                    setTypeFilter("all");
                    setStatusFilter("all");
                  }}
                >
                  Clear
                </button>
              </div>
            </div>
          </div>
        )}

        {filteredAssets.length === 0 ? (
          <div className="glass-panel p-5 text-center">
            <Icon task="docGeneric" size="2.4rem" className="text-faint" />
            <p className="text-dim mt-3 mb-0">No documents match the current view.</p>
          </div>
        ) : (
          <div className="glass-panel p-0 overflow-hidden">
            <div className="table-responsive">
              <table className="table jc-table align-middle mb-0">
                <thead>
                  <tr>
                    <th>Name</th>
                    <th className="d-none d-md-table-cell">Type</th>
                    <th className="d-none d-lg-table-cell">Size</th>
                    <th className="d-none d-lg-table-cell">Created</th>
                    <th>Status</th>
                    <th className="d-none d-md-table-cell">Integrity</th>
                    <th className="text-end">PDF Status</th>
                  </tr>
                </thead>
                <tbody>
                  {filteredAssets.map((asset) => (
                    <tr key={asset.asset_id}>
                      <td>
                        <div className="d-flex align-items-center gap-2" style={{ minWidth: 0 }}>
                          <Icon task={fileIconFor(asset.mime_type)} className="text-dim" />
                          <span
                            className="fw-semibold"
                            style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap", maxWidth: 260 }}
                          >
                            {asset.asset_name}
                          </span>
                        </div>
                      </td>
                      <td className="d-none d-md-table-cell text-dim">{asset.asset_type}</td>
                      <td className="d-none d-lg-table-cell text-dim">{formatBytes(asset.file_size)}</td>
                      <td className="d-none d-lg-table-cell text-dim">{formatDate(asset.created_at)}</td>
                      <td>
                        <span
                          className="glass-chip"
                          style={{
                            color: asset.status === "STORED" ? "var(--jc-ok)" : "var(--jc-warn)",
                            borderColor: asset.status === "STORED" ? "var(--jc-ok)" : "var(--jc-warn)",
                            background: "transparent",
                          }}
                        >
                          {asset.status}
                        </span>
                      </td>
                      <td className="d-none d-md-table-cell">
                        <span
                          className="glass-chip"
                          style={{
                            color: trustColor(asset.integrity_status || asset.status),
                            borderColor: "transparent",
                            background: "transparent",
                            textTransform: "uppercase",
                          }}
                        >
                          {trustLabel(asset.integrity_status || asset.status)}
                        </span>
                      </td>
                      <td className="text-end">
                        <div className="d-flex gap-1 align-items-center justify-content-end">
                          {/* PDF Status Bar — replaces the removed View/Download action bar. */}
                          <span
                            className="glass-chip"
                            style={{
                              color: pdfState(asset) === "unlocked" ? "var(--jc-ok)" : "var(--jc-warn)",
                              borderColor: pdfState(asset) === "unlocked" ? "var(--jc-ok)" : "var(--jc-warn)",
                              background: "transparent",
                            }}
                          >
                            <Icon task={pdfState(asset) === "unlocked" ? "unlock" : "lock"} size="0.85rem" />
                            {pdfState(asset) === "unlocked" ? "Unlocked" : "Locked"}
                          </span>
                          {user && canVerify(user.role) && (
                            <button
                              type="button"
                              className="btn-icon"
                              onClick={() => void verifyIntegrity(asset)}
                              aria-label={`Verify integrity of ${asset.asset_name}`}
                              title="Verify document integrity"
                            >
                              <Icon task="verify" size="1rem" />
                            </button>
                          )}
                          <button
                            type="button"
                            className="btn-icon"
                            onClick={() => void openAudit(asset)}
                            aria-label={`Case timeline for ${asset.asset_name}`}
                            title="View case timeline"
                          >
                            <Icon task="audit" size="1rem" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {auditOpen && auditAsset && (
        <div className="jc-modal-backdrop" onClick={() => setAuditOpen(false)} role="dialog" aria-modal="true" aria-label={`Case timeline for ${auditAsset.asset_name}`}>
          <div className="glass-panel jc-modal" onClick={(e) => e.stopPropagation()}>
            <div className="d-flex align-items-center justify-content-between gap-2 p-3 border-bottom" style={{ borderColor: "var(--jc-glass-line)" }}>
              <div className="d-flex align-items-center gap-2" style={{ minWidth: 0 }}>
                <Icon task="audit" size="1.2rem" />
                <strong style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  Case Timeline — {auditAsset.asset_name}
                </strong>
              </div>
              <button type="button" className="btn-icon" onClick={() => setAuditOpen(false)} aria-label="Close timeline">
                <Icon task="close" size="1.05rem" />
              </button>
            </div>
            <div className="jc-modal-body">
              {auditEvents.length === 0 ? (
                <p className="text-dim text-center py-4 mb-0">No audit events recorded.</p>
              ) : (
                <AuditTimeline events={auditEvents} asset={auditAsset} />
              )}
            </div>
          </div>
        </div>
      )}
    </PortalShell>
  );
}

/**
 * PDF Status Bar driver. Docs are encrypted at rest and therefore "Locked";
 * a Judge-issued access key opens them in the Judge Lock workbench. Extend
 * OPEN_STATUSES if the vault ever emits an explicit unlocked/open status.
 */
function pdfState(asset: Asset): "locked" | "unlocked" {
  const OPEN_STATUSES = new Set<string>(["UNLOCKED", "OPEN"]);
  return OPEN_STATUSES.has(asset.status) ? "unlocked" : "locked";
}

function AuditTimeline({ events, asset }: { events: AuditEvent[]; asset: Asset }) {
  const sorted = [...events].sort((a, b) => a.timestamp.localeCompare(b.timestamp));
  return (
    <ol style={{ listStyle: "none", margin: 0, padding: 0 }}>
      {sorted.map((event, index) => (
        <li key={event.event_id} className="position-relative" style={{ paddingLeft: "2rem", paddingBottom: "1rem" }}>
          {index < sorted.length - 1 && (
            <span
              className="position-absolute"
              style={{ left: "0.42rem", top: "1.4rem", bottom: 0, width: 2, background: "var(--jc-glass-line)" }}
            />
          )}
          <span
            className="position-absolute"
            style={{ left: 0, top: "0.15rem", width: "0.85rem", height: "0.85rem", borderRadius: "50%", background: "linear-gradient(180deg, var(--jc-accent-2), var(--jc-accent))", boxShadow: "0 0 10px var(--jc-accent-glow)" }}
          />
          <div className="glass-row p-3">
            <div className="d-flex flex-wrap align-items-center gap-2">
              <span className="glass-chip" style={{ background: "rgba(79,142,255,0.16)", color: "var(--jc-accent-2)", borderColor: "transparent" }}>
                <Icon name="record-circle" size="0.8rem" />
                {event.event_type}
              </span>
              <span className="text-faint ms-auto" style={{ fontSize: "0.78rem" }}>
                {formatDate(event.timestamp)}
              </span>
            </div>
            <div className="text-dim mt-2" style={{ fontSize: "0.85rem" }}>
              <Icon task="user" size="0.9rem" /> {event.actor_user_id}
              <span className="text-faint"> · asset {event.asset_id === asset.asset_id ? "self" : event.asset_id}</span>
            </div>
            {event.metadata && Object.keys(event.metadata).length > 0 && (
              <pre
                className="font-mono mt-2 mb-0"
                style={{
                  fontSize: "0.74rem",
                  color: "var(--jc-text-dim)",
                  overflowX: "auto",
                  whiteSpace: "pre-wrap",
                  marginLeft: 0,
                  background: "rgba(4,9,18,0.5)",
                  border: "1px solid var(--jc-glass-line)",
                  borderRadius: "var(--jc-radius-xs)",
                  padding: "0.6rem",
                }}
              >
                {JSON.stringify(event.metadata, null, 2)}
              </pre>
            )}
          </div>
        </li>
      ))}
    </ol>
  );
}

function TrustCard({ result, onClose }: { result: VerifyResult; onClose: () => void }) {
  const isBad = result.status === "FAILED" || result.status === "NOT_REGISTERED";
  const accent = isBad ? "var(--jc-bad)" : "var(--jc-ok)";
  return (
    <div className="glass-panel p-4 mt-4" style={{ borderColor: accent }}>
      <div className="d-flex align-items-center justify-content-between gap-2 flex-wrap">
        <div className="d-flex align-items-center gap-2" style={{ color: accent, fontWeight: 700 }}>
          <Icon task={isBad ? "close" : "verify"} size="1.3rem" />
          {result.status === "VERIFIED"
            ? "Integrity Verified"
            : result.status === "NOT_REGISTERED"
              ? "Not Registered on Ledger"
              : "Integrity Failed"}
        </div>
        <button type="button" className="btn-glass btn-glass-ghost btn-sm" onClick={onClose}>
          Close
        </button>
      </div>
      <p className="text-dim mt-2 mb-2">{verifyMessage(result.status)}</p>
      {result.status === "VERIFIED" && (
        <div className="d-flex flex-column gap-1" style={{ fontSize: "0.82rem" }}>
          <div>
            SHA-256: <code className="font-mono">{result.actual_hash}</code>
          </div>
          <div>
            Transaction ID: <code className="font-mono">{result.record?.transaction_id}</code>
          </div>
          {result.verified_at && <div>Verified: {formatDate(result.verified_at)}</div>}
        </div>
      )}
      {result.status === "FAILED" && (
        <p style={{ color: accent, fontWeight: 600, marginBottom: 0 }}>
          The current file does not match the registered cryptographic record.
        </p>
      )}
    </div>
  );
}