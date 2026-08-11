"use client";

import { useCallback, useEffect, useState } from "react";

import PortalShell from "../../../components/PortalShell";
import { DocumentViewer } from "../../../components/PdfViewer";
import { Icon, fileIconFor } from "../../../components/Icon";
import { formatBytes, formatDate } from "../../../lib/assets.mjs";
import {
  canGenerateKeys,
  canUnlock,
  canViewAll,
  getToken,
  getUser,
} from "../../../lib/auth.mjs";

const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";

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
};

type User = {
  email?: string;
  role: string;
  user_id?: string;
};

type RevealedKey = {
  access_key: string;
  key_id: string;
  asset_id: string;
  created_by: string;
  created_at: string;
  anchor_transaction_id: string | null;
  anchored: boolean;
};

type UnlockResult = {
  asset_id: string;
  key_id: string;
  created_by: string;
  created_at: string;
};

export default function LockWorkbench() {
  const [user, setUser] = useState<User | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [loading, setLoading] = useState(true);

  const [revealed, setRevealed] = useState<RevealedKey | null>(null);
  const [activeKeys, setActiveKeys] = useState<Record<string, string>>({});
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const [generatingId, setGeneratingId] = useState<string | null>(null);

  const [unlockTarget, setUnlockTarget] = useState<Asset | null>(null);
  const [unlockKey, setUnlockKey] = useState("");
  const [unlockStatus, setUnlockStatus] = useState<"idle" | "unlocking" | "ok">("idle");
  const [unlockError, setUnlockError] = useState<string | null>(null);

  const [previewAsset, setPreviewAsset] = useState<Asset | null>(null);

  useEffect(() => {
    setUser(getUser());
  }, []);

  const refreshAssets = useCallback(async () => {
    const token = getToken();
    if (!token) return;
    try {
      const headers: Record<string, string> = { Authorization: `Bearer ${token}` };
      const response = await fetch(`${GATEWAY_URL}/api/assets`, { headers });
      if (!response.ok) return;
      const data = (await response.json()) as unknown;
      const currentUser = getUser();
      const raw = Array.isArray(data) ? (data as Asset[]) : [];
      const visible =
        currentUser && !canViewAll(currentUser.role)
          ? raw.filter((asset) => asset.owner_id === currentUser.user_id)
          : raw;
      setAssets(visible);
    } catch {
      setAssets([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user) void refreshAssets();
  }, [user, refreshAssets]);

  async function generateKey(asset: Asset): Promise<void> {
    const token = getToken();
    if (!token || !user || !canGenerateKeys(user.role)) return;
    setGeneratingId(asset.asset_id);
    setRevealed(null);
    try {
      const response = await fetch(`${GATEWAY_URL}/api/assets/${asset.asset_id}/access-key`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) {
        setRevealed(null);
        return;
      }
      setRevealed((await response.json()) as RevealedKey);
    } catch {
      setRevealed(null);
    } finally {
      setGeneratingId(null);
    }
  }

  async function submitUnlock(): Promise<void> {
    const token = getToken();
    if (!token || !unlockTarget) return;
    const key = unlockKey.trim();
    if (!key) {
      setUnlockError("Paste the access key issued by the Judge.");
      return;
    }
    setUnlockStatus("unlocking");
    setUnlockError(null);
    try {
      const response = await fetch(`${GATEWAY_URL}/api/assets/${unlockTarget.asset_id}/unlock`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ access_key: key }),
      });
      if (response.status === 403) {
        setUnlockStatus("idle");
        setUnlockError("Access key rejected. Check the key and try again.");
        return;
      }
      if (response.status === 429) {
        const retryAfter = response.headers.get("retry-after") ?? "30";
        setUnlockStatus("idle");
        setUnlockError(`Too many failed attempts. Retry in ${retryAfter} seconds.`);
        return;
      }
      if (!response.ok) {
        setUnlockStatus("idle");
        setUnlockError(`Unlock failed (HTTP ${response.status}).`);
        return;
      }
      const result = (await response.json()) as UnlockResult;
      setActiveKeys((prev) => ({ ...prev, [result.asset_id]: key }));
      setUnlockStatus("ok");
    } catch {
      setUnlockStatus("idle");
      setUnlockError("Network error while contacting the vault. Please try again.");
    }
  }

  async function copyKey(key: string, assetId: string): Promise<void> {
    try {
      await navigator.clipboard.writeText(key);
    } catch {
      const textarea = document.createElement("textarea");
      textarea.value = key;
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand("copy");
      textarea.remove();
    }
    setCopiedId(assetId);
    window.setTimeout(() => setCopiedId((id) => (id === assetId ? null : id)), 2000);
  }

  const judge = Boolean(user && canGenerateKeys(user.role));
  const canUnlockRole = Boolean(user && canUnlock(user.role));

  return (
    <PortalShell active="lock">
      <div className="mb-4 d-flex flex-wrap align-items-start justify-content-between gap-3">
        <div>
          <h1 className="h3 fw-semibold mb-1">Judge Lock</h1>
          <p className="text-dim mb-0" style={{ fontSize: "0.92rem" }}>
            {judge
              ? "Generate single-use access keys for locked documents. Each key is shown exactly once and never stored."
              : canUnlockRole
                ? "Unlock a locked document with the access key issued by the Judge."
                : "Locked documents view."}
          </p>
        </div>
        <span className="glass-chip">
          <Icon task="lock" size="0.9rem" className="text-warn" />
          Keys held in memory only
        </span>
      </div>

      <div className="glass-panel metal-edge p-3 mb-4 d-flex align-items-start gap-3">
        <Icon name="shield-check" size="1.4rem" className="text-ok flex-shrink-0" />
        <p className="text-dim mb-0" style={{ fontSize: "0.88rem" }}>
          The platform keeps only a <strong>SHA-256 digest</strong> of each access key, bound to its
          document. Access keys are never written to storage or logs — leaving this page discards
          them. For lawyers, unlocked documents are only readable in this session.
        </p>
      </div>

      {revealed && (
        <div className="glass-panel p-4 mb-4" style={{ borderColor: "var(--jc-accent)" }}>
          <div className="d-flex flex-wrap align-items-start justify-content-between gap-3">
            <div>
              <div className="d-flex align-items-center gap-2 fw-semibold" style={{ fontSize: "1rem" }}>
                <Icon task="key" size="1.1rem" className="text-accent" />
                Access key issued — shown once
              </div>
              <p className="text-dim mb-0 mt-1" style={{ fontSize: "0.85rem" }}>
                For <strong>{revealed.asset_id}</strong> · anchored on ledger
                {revealed.anchored ? " ✓" : " — ledger unavailable"}
              </p>
            </div>
            <button
              type="button"
              className="btn btn-glass btn-glass-accent d-inline-flex align-items-center gap-2"
              onClick={() => void copyKey(revealed.access_key, revealed.key_id)}
            >
              <Icon task={copiedId === revealed.key_id ? "check" : "copy"} size="1rem" />
              {copiedId === revealed.key_id ? "Copied" : "Copy key"}
            </button>
          </div>
          <code
            className="font-mono d-block mt-3"
            style={{
              wordBreak: "break-all",
              background: "rgba(4,9,18,0.6)",
              border: "1px solid var(--jc-glass-line)",
              borderRadius: "var(--jc-radius-sm)",
              padding: "0.7rem",
              color: "var(--jc-accent-2)",
            }}
          >
            {revealed.access_key}
          </code>
          <button
            type="button"
            className="btn-glass btn-glass-ghost btn-sm mt-3"
            onClick={() => setRevealed(null)}
          >
            Dismiss key
          </button>
        </div>
      )}

      <section>
        <div className="d-flex flex-wrap align-items-center gap-2 mb-3">
          <h2 className="h5 fw-semibold mb-0 me-auto">Locked Documents</h2>
          <span className="text-faint" style={{ fontSize: "0.82rem" }}>
            {activeKeysCount(activeKeys)} active unlock session(s)
          </span>
        </div>

        {loading ? (
          <div className="glass-panel p-5 text-center">
            <span className="spinner-border text-light" role="status" aria-hidden="true" />
            <p className="text-dim mt-3 mb-0">Loading documents…</p>
          </div>
        ) : assets.length === 0 ? (
          <div className="glass-panel p-5 text-center">
            <Icon task="docGeneric" size="2.4rem" className="text-faint" />
            <p className="text-dim mt-3 mb-0">No documents are available in your scope.</p>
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
                    <th>Access</th>
                    <th className="text-end">Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {assets.map((asset) => {
                    const unlocked = Boolean(activeKeys[asset.asset_id]);
                    return (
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
                            {unlocked && (
                              <span className="glass-chip" style={{ color: "var(--jc-ok)", borderColor: "var(--jc-ok)", background: "rgba(52,211,153,0.1)" }}>
                                <Icon task="unlock" size="0.8rem" />
                                unlocked
                              </span>
                            )}
                          </div>
                        </td>
                        <td className="d-none d-md-table-cell text-dim">{asset.asset_type}</td>
                        <td className="d-none d-lg-table-cell text-dim">{formatBytes(asset.file_size)}</td>
                        <td className="d-none d-lg-table-cell text-dim">{formatDate(asset.created_at)}</td>
                        <td>
                          {judge ? (
                            <span className="glass-chip">
                              <Icon task="lock" size="0.8rem" />
                              Judge-controlled
                            </span>
                          ) : unlocked ? (
                            <span className="glass-chip" style={{ color: "var(--jc-ok)", borderColor: "var(--jc-ok)", background: "transparent" }}>
                              <Icon task="unlock" size="0.8rem" />
                              Open
                            </span>
                          ) : (
                            <span className="glass-chip">
                              <Icon task="lock" size="0.8rem" />
                              Locked
                            </span>
                          )}
                        </td>
                        <td className="text-end">
                          <div className="d-flex gap-1 justify-content-end">
                            {judge && (
                              <button
                                type="button"
                                className="btn-icon"
                                disabled={generatingId === asset.asset_id}
                                onClick={() => void generateKey(asset)}
                                aria-label={`Generate access key for ${asset.asset_name}`}
                                title="Generate access key"
                              >
                                {generatingId === asset.asset_id ? (
                                  <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true" />
                                ) : (
                                  <Icon task="key" size="1rem" />
                                )}
                              </button>
                            )}
                            {canUnlockRole && (
                              <button
                                type="button"
                                className="btn-icon"
                                disabled={unlocked}
                                onClick={() => {
                                  setUnlockTarget(asset);
                                  setUnlockKey("");
                                  setUnlockStatus("idle");
                                  setUnlockError(null);
                                }}
                                aria-label={`Unlock ${asset.asset_name}`}
                                title={unlocked ? "Already unlocked in this session" : "Unlock with access key"}
                              >
                                <Icon task="unlock" size="1rem" />
                              </button>
                            )}
                            {/* Eye (View) action is JUDGE/ADMIN-only — hidden for LAWYER. */}
                            {judge && (
                              <button
                                type="button"
                                className="btn-icon"
                                onClick={() => setPreviewAsset(asset)}
                                aria-label={`View ${asset.asset_name}`}
                                title="View document"
                              >
                                <Icon task="view" size="1rem" />
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </section>

      {unlockTarget && (
        <div
          className="jc-modal-backdrop"
          onClick={() => setUnlockTarget(null)}
          role="dialog"
          aria-modal="true"
          aria-label={`Unlock ${unlockTarget.asset_name}`}
        >
          <div className="glass-panel jc-modal" onClick={(e) => e.stopPropagation()}>
            <div className="d-flex align-items-center justify-content-between gap-2 p-3 border-bottom" style={{ borderColor: "var(--jc-glass-line)" }}>
              <div className="d-flex align-items-center gap-2" style={{ minWidth: 0 }}>
                <Icon task="unlock" size="1.2rem" />
                <strong style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  Unlock — {unlockTarget.asset_name}
                </strong>
              </div>
              <button type="button" className="btn-icon" onClick={() => setUnlockTarget(null)} aria-label="Close unlock dialog">
                <Icon task="close" size="1.05rem" />
              </button>
            </div>
            <div className="jc-modal-body">
              {unlockStatus === "ok" ? (
                <div className="text-center py-4">
                  <Icon task="check" size="2.2rem" className="text-ok" />
                  <p className="fw-semibold mt-2 mb-1">Document unlocked</p>
                  <p className="text-dim mb-0" style={{ fontSize: "0.85rem" }}>
                    Use View to read it in this session.
                  </p>
                  <button
                    type="button"
                    className="btn btn-glass btn-glass-accent mt-3"
                    onClick={() => {
                      setPreviewAsset(unlockTarget);
                      setUnlockTarget(null);
                    }}
                  >
                    View document
                  </button>
                </div>
              ) : (
                <>
                  <label htmlFor="access-key-input" className="form-label small text-dim">
                    Access key issued by the Judge
                  </label>
                  <input
                    id="access-key-input"
                    className="form-control form-control-glass font-mono"
                    value={unlockKey}
                    onChange={(e) => setUnlockKey(e.target.value)}
                    placeholder="Paste the access key…"
                    autoComplete="off"
                    spellCheck={false}
                  />
                  {unlockError && (
                    <p className="text-bad mt-2 mb-0" style={{ fontSize: "0.85rem" }}>
                      {unlockError}
                    </p>
                  )}
                  <div className="d-flex gap-2 justify-content-end mt-3">
                    <button type="button" className="btn-glass btn-glass-ghost" onClick={() => setUnlockTarget(null)}>
                      Cancel
                    </button>
                    <button
                      type="button"
                      className="btn btn-glass btn-glass-accent d-inline-flex align-items-center gap-2"
                      disabled={unlockStatus === "unlocking"}
                      onClick={() => void submitUnlock()}
                    >
                      {unlockStatus === "unlocking" && (
                        <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true" />
                      )}
                      Unlock
                    </button>
                  </div>
                </>
              )}
            </div>
          </div>
        </div>
      )}

      {previewAsset && (
        <div
          className="jc-modal-backdrop"
          onClick={() => setPreviewAsset(null)}
          role="dialog"
          aria-modal="true"
          aria-label={`Preview ${previewAsset.asset_name}`}
        >
          <div className="glass-panel jc-modal" onClick={(e) => e.stopPropagation()}>
            <div className="d-flex align-items-center justify-content-between gap-2 p-3 border-bottom" style={{ borderColor: "var(--jc-glass-line)" }}>
              <div className="d-flex align-items-center gap-2" style={{ minWidth: 0 }}>
                <Icon task={fileIconFor(previewAsset.mime_type)} size="1.3rem" />
                <strong style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
                  {previewAsset.asset_name}
                </strong>
              </div>
              <button type="button" className="btn-icon is-danger" onClick={() => setPreviewAsset(null)} aria-label="Close preview">
                <Icon task="close" size="1.05rem" />
              </button>
            </div>
            <div className="jc-modal-body">
              <DocumentViewer
                assetId={previewAsset.asset_id}
                assetName={previewAsset.asset_name}
                mimeType={previewAsset.mime_type}
                accessKey={activeKeys[previewAsset.asset_id] ?? null}
                onClose={() => setPreviewAsset(null)}
              />
            </div>
          </div>
        </div>
      )}
    </PortalShell>
  );
}

function activeKeysCount(keys: Record<string, string>): number {
  return Object.keys(keys).length;
}
