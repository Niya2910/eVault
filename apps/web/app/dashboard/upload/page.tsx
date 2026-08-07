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
  canDelete,
  canUpload,
  canVerify,
  canViewAll,
  clearToken,
  getToken,
  getUser,
  isAuthenticated,
} from "../../../lib/auth.mjs";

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
};

type User = {
  email?: string;
  role: string;
  user_id?: string;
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
      const visible = currentUser && !canViewAll(currentUser.role)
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

      {/* Asset list */}
      <section style={{ marginTop: "2rem" }}>
        <h2>Stored Assets</h2>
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
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {assets.map((asset) => (
                <tr
                  key={asset.asset_id}
                  style={{ borderTop: "1px solid #334155" }}
                >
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
                    <button style={ghostButton}>View</button>{" "}
                    {user && canDelete(user.role) && (
                      <button disabled style={disabledButton}>
                        Delete
                      </button>
                    )}
                    {user && canVerify(user.role) && (
                      <button disabled style={disabledButton}>
                        Verify
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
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

const disabledButton = {
  background: "none",
  border: "1px solid #334155",
  color: "#475569",
  borderRadius: "6px",
  padding: "0.3rem 0.8rem",
  cursor: "not-allowed",
  fontSize: "0.85rem",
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