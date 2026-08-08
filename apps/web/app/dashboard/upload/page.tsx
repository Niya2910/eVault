"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  isAllowedFile,
  isTooLarge,
  formatBytes,
  formatDate,
  errorMessageFor,
} from "../../../lib/assets.mjs";
import {
  canUpload,
  canVerify,
  canViewAll,
  getToken,
  getUser,
  isAuthenticated,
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
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [uploadState, setUploadState] = useState<UploadState>({
    phase: "idle",
    progress: 0,
  });
  const [dragActive, setDragActive] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [verifyResult, setVerifyResult] = useState<VerifyResult | null>(null);
  const [auditOpen, setAuditOpen] = useState(false);
  const [auditEvents, setAuditEvents] = useState<AuditEvent[]>([]);
  const [auditAsset, setAuditAsset] = useState<Asset | null>(null);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/login");
      return;
    }
    setUser(getUser());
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

  function uploadFile(file: File): void {
    if (!isAllowedFile(file)) {
      setUploadState({
        phase: "error",
        message: "Unsupported file type. Allowed: PDF, DOCX, PNG, JPG.",
      });
      return;
    }
    if (isTooLarge(file)) {
      setUploadState({
        phase: "error",
        message: `File too large (max ${formatBytes(MAX_UPLOAD_BYTES)}).`,
      });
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
        setUploadState({
          phase: "uploading",
          progress: Math.round((event.loaded / event.total) * 100),
        });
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
      setUploadState({
        phase: "error",
        message: "Network error during upload. Please try again.",
      });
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
      setVerifyResult({
        status: "ERROR",
        actual_hash: null,
      });
    }
  }

  async function openAudit(asset: Asset): Promise<void> {
    const token = getToken();
    if (!token) return;
    try {
      const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
      const response = await fetch(`${GATEWAY_URL}/api/assets/${asset.asset_id}/audit`, {
        headers,
      });
      if (!response.ok) throw new Error(`audit responded ${response.status}`);
      const body = (await response.json()) as { events: AuditEvent[] };
      setAuditEvents(Array.isArray(body.events) ? body.events : []);
      setAuditAsset(asset);
      setAuditOpen(true);
    } catch {
      setAuditEvents([]);
      setAuditAsset(asset);
      setAuditOpen(true);
    }
  }

  return (
    <main
      style={{
        minHeight: "100vh",
        background: "#0f172a",
        color: "#e2e8f0",
        padding: "2rem",
        fontFamily: "system-ui, sans-serif",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-start",
        }}
      >
        <div>
          <h1 style={{ marginTop: 0 }}>Vault — Encrypted Upload</h1>
          <p style={{ opacity: 0.7, marginTop: -8 }}>
            {user ? (
              <>
                Signed in as {user.email} ({user.role}).{" "}
                {canUpload(user.role)
                  ? "Files are AES-256-GCM encrypted before storage. Accepted: PDF, DOCX, PNG, JPG (max 25 MB)."
                  : `Role ${user.role} cannot upload assets; this view is read-only.`}
              </>
            ) : (
              "Loading profile…"
            )}
          </p>
        </div>
        <button onClick={() => router.push("/dashboard")} style={ghostButton}>
          Platform status
        </button>
      </div>

      {/* Dropzone — only for roles that can upload */}
      {user && canUpload(user.role) ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={onDrop}
          style={dropzoneStyle(dragActive)}
        >
          <p>Drag & drop a file here, or</p>
          <button onClick={() => inputRef.current?.click()} style={buttonStyle}>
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
        <p style={{ opacity: 0.5, marginTop: "1rem" }}>
          Upload is restricted to ADMIN and LAWYER roles.
        </p>
      )}

      {/* Upload status */}
      {uploadState.phase === "uploading" && (
        <div style={{ marginTop: "1rem" }}>
          <div style={progressTrack}>
            <div style={{ ...progressFill, width: `${uploadState.progress}%` }} />
          </div>
          <p style={{ opacity: 0.7 }}>{uploadState.progress}%</p>
        </div>
      )}
      {(uploadState.phase === "success" || uploadState.phase === "error") && (
        <div
          style={{
            marginTop: "1rem",
            padding: "0.8rem 1rem",
            borderRadius: "8px",
            border: `1px solid ${
              uploadState.phase === "success" ? "#22c55e" : "#ef4444"
            }`,
            color: uploadState.phase === "success" ? "#22c55e" : "#fca5a5",
          }}
        >
          {uploadState.message}
        </div>
      )}

      {/* Trust verification result card */}
      {verifyResult && (
        <TrustCard result={verifyResult} onClose={() => setVerifyResult(null)} />
      )}

      {/* Asset list */}
      <section style={{ marginTop: "2rem" }}>
        <h2>Stored Assets</h2>
        <p style={{ opacity: 0.6, fontSize: "0.85rem" }}>
          Integrity is anchored to a Demo Blockchain Ledger (SHA-256 + transaction ID).
        </p>
        {assets.length === 0 ? (
          <p style={{ opacity: 0.6 }}>No assets stored yet.</p>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse" }}>
            <thead>
              <tr style={{ textAlign: "left", opacity: 0.7 }}>
                <th>Name</th>
                <th>Type</th>
                <th>Size</th>
                <th>Created</th>
                <th>Status</th>
                <th>Integrity</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {assets.map((asset) => (
                <tr key={asset.asset_id} style={{ borderTop: "1px solid #334155" }}>
                  <td>{asset.asset_name}</td>
                  <td>{asset.asset_type}</td>
                  <td>{formatBytes(asset.file_size)}</td>
                  <td>{formatDate(asset.created_at)}</td>
                  <td>
                    <span
                      style={{
                        color: asset.status === "STORED" ? "#22c55e" : "#eab308",
                        textTransform: "uppercase",
                      }}
                    >
                      {asset.status}
                    </span>
                  </td>
                  <td>
                    <span
                      style={{
                        color: trustColor(
                          asset.integrity_status || asset.status,
                        ),
                        textTransform: "uppercase",
                      }}
                    >
                      {trustLabel(asset.integrity_status || asset.status)}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: "flex", gap: "0.5rem" }}>
                      {user && canVerify(user.role) && (
                        <button style={ghostButton} onClick={() => verifyIntegrity(asset)}>
                          Verify Integrity
                        </button>
                      )}
                      <button style={ghostButton} onClick={() => openAudit(asset)}>
                        View Audit Trail
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      {/* Audit trail modal */}
      {auditOpen && auditAsset && (
        <div style={modalBackdrop} onClick={() => setAuditOpen(false)}>
          <div style={modalPanel} onClick={(e) => e.stopPropagation()}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <h3 style={{ margin: 0 }}>
                Audit Trail — {auditAsset.asset_name}
              </h3>
              <button style={ghostButton} onClick={() => setAuditOpen(false)}>
                Close
              </button>
            </div>
            {auditEvents.length === 0 ? (
              <p style={{ opacity: 0.6 }}>No audit events recorded.</p>
            ) : (
              <ul style={{ listStyle: "none", padding: 0 }}>
                {auditEvents.map((event) => (
                  <li
                    key={event.event_id}
                    style={{
                      border: "1px solid #334155",
                      borderRadius: "8px",
                      padding: "0.6rem 0.9rem",
                      marginTop: "0.5rem",
                      background: "#1e293b",
                    }}
                  >
                    <div style={{ fontWeight: 600 }}>{event.event_type}</div>
                    <div style={{ opacity: 0.7, fontSize: "0.85rem" }}>
                      {event.actor_user_id} · {formatDate(event.timestamp)}
                    </div>
                    {event.metadata && (
                      <pre
                        style={{
                          fontSize: "0.75rem",
                          opacity: 0.6,
                          overflowX: "auto",
                          margin: "0.3rem 0 0",
                        }}
                      >
                        {JSON.stringify(event.metadata, null, 2)}
                      </pre>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}
    </main>
  );
}

function TrustCard({
  result,
  onClose,
}: {
  result: VerifyResult;
  onClose: () => void;
}) {
  const isBad = result.status === "FAILED" || result.status === "NOT_REGISTERED";
  const accent = isBad ? "#ef4444" : "#22c55e";
  return (
    <div
      style={{
        marginTop: "1rem",
        border: `1px solid ${accent}`,
        borderRadius: "8px",
        padding: "1rem",
        background: "#1e293b",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <strong style={{ color: accent }}>
          {result.status === "VERIFIED"
            ? "Integrity Verified"
            : result.status === "NOT_REGISTERED"
              ? "Not Registered on Ledger"
              : "Integrity Failed"}
        </strong>
        <button style={ghostButton} onClick={onClose}>
          Close
        </button>
      </div>
      <p style={{ margin: "0.5rem 0" }}>{verifyMessage(result.status)}</p>
      {result.status === "VERIFIED" && (
        <div style={{ fontSize: "0.8rem", opacity: 0.8 }}>
          <div>
            SHA-256: <code>{result.actual_hash}</code>
          </div>
          <div>
            Transaction ID: <code>{result.record?.transaction_id}</code>
          </div>
          {result.verified_at && <div>Verified: {formatDate(result.verified_at)}</div>}
        </div>
      )}
      {result.status === "FAILED" && (
        <p style={{ color: accent, fontWeight: 600 }}>
          The current file does not match the registered cryptographic record.
        </p>
      )}
    </div>
  );
}

function dropzoneStyle(active: boolean) {
  return {
    marginTop: "1.5rem",
    padding: "3rem",
    border: `2px dashed ${active ? "#38bdf8" : "#475569"}`,
    borderRadius: "12px",
    textAlign: "center",
    background: active ? "#1e293b" : "#111827",
    cursor: "pointer",
  } as const;
}

const buttonStyle = {
  padding: "0.6rem 1.2rem",
  borderRadius: "8px",
  background: "#38bdf8",
  color: "#0f172a",
  border: "none",
  fontWeight: 600,
  cursor: "pointer",
} as const;

const ghostButton = {
  background: "none",
  border: "1px solid #334155",
  color: "#94a3b8",
  borderRadius: "6px",
  padding: "0.3rem 0.8rem",
  cursor: "pointer",
} as const;

const progressTrack = {
  background: "#1e293b",
  borderRadius: "6px",
  height: "12px",
  overflow: "hidden",
} as const;

const progressFill = {
  background: "#38bdf8",
  height: "100%",
  transition: "width 0.2s ease",
} as const;

const modalBackdrop = {
  position: "fixed",
  inset: 0,
  background: "rgba(2, 6, 23, 0.7)",
  display: "flex",
  alignItems: "center",
  justifyContent: "center",
  zIndex: 50,
} as const;

const modalPanel = {
  background: "#0f172a",
  border: "1px solid #334155",
  borderRadius: "12px",
  padding: "1.2rem",
  width: "560px",
  maxWidth: "90vw",
  maxHeight: "80vh",
  overflowY: "auto",
} as const;