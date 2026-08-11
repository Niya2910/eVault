"use client";

import { useCallback, useEffect, useState } from "react";

import PortalShell from "../../../components/PortalShell";
import { Icon } from "../../../components/Icon";
import {
  aiErrorMessage,
  aiStatusColor,
  aiStatusLabel,
  confidenceColor,
  confidenceLabel,
} from "../../../lib/ai.mjs";
import { canViewAll, getToken, getUser } from "../../../lib/auth.mjs";

const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";

type Asset = {
  asset_id: string;
  asset_name: string;
  owner_id?: string;
};

type User = {
  role: string;
  user_id?: string;
};

type AIStatus = {
  asset_id: string;
  ai_status: string;
  ai_error?: string | null;
};

type Citation = {
  chunk_id?: string;
  page_or_section?: string;
  text?: string;
};

type AIAnswer = {
  asset_id: string;
  answer: string;
  confidence?: string;
  citations?: Citation[];
};

type AnswerState =
  | { phase: "idle" }
  | { phase: "loading"; kind: "index" | "ask" | "summarize" }
  | { phase: "error"; message: string }
  | { phase: "indexed"; status: AIStatus }
  | { phase: "answer"; answer: AIAnswer };

export default function IntelligencePage() {
  const [user, setUser] = useState<User | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [statuses, setStatuses] = useState<Record<string, string>>({});
  const [question, setQuestion] = useState("");
  const [state, setState] = useState<AnswerState>({ phase: "idle" });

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

  const selected = assets.find((asset) => asset.asset_id === selectedId) || null;

  async function callAi(path: string, body: Record<string, unknown>) {
    const token = getToken();
    if (!token) throw new Error("Not signed in.");
    const response = await fetch(`${GATEWAY_URL}/api/ai/${path}`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body),
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(aiErrorMessage(response.status, payload, "The AI request failed."));
    }
    return payload;
  }

  async function indexAsset(assetId: string): Promise<void> {
    if (!assetId) return;
    setState({ phase: "loading", kind: "index" });
    try {
      const payload = (await callAi("index", { asset_id: assetId })) as AIStatus;
      setStatuses((prev) => ({ ...prev, [assetId]: payload.ai_status }));
      setState({ phase: "indexed", status: payload });
    } catch (error) {
      setState({ phase: "error", message: (error as Error).message });
    }
  }

  async function ask(assetId: string): Promise<void> {
    if (!assetId || !question.trim()) return;
    setState({ phase: "loading", kind: "ask" });
    try {
      const payload = (await callAi("query", {
        asset_id: assetId,
        question: question.trim(),
      })) as AIAnswer;
      setState({ phase: "answer", answer: payload });
    } catch (error) {
      setState({ phase: "error", message: (error as Error).message });
    }
  }

  async function summarize(assetId: string): Promise<void> {
    if (!assetId) return;
    setState({ phase: "loading", kind: "summarize" });
    try {
      const payload = (await callAi("summarize", { asset_id: assetId })) as AIAnswer;
      setState({ phase: "answer", answer: payload });
    } catch (error) {
      setState({ phase: "error", message: (error as Error).message });
    }
  }

  return (
    <PortalShell active="intelligence">
      <div className="mb-4">
        <h1 className="h3 fw-semibold mb-1">AI Intelligence</h1>
        <p className="text-dim mb-0" style={{ fontSize: "0.92rem" }}>
          Index legal documents, then ask grounded questions or generate summaries.
          Answers are limited to the document&apos;s own content and cite their sources.
        </p>
      </div>

      {state.phase === "error" && (
        <div className="glass-panel p-3 d-flex align-items-center gap-2 mb-3" style={{ borderColor: "var(--jc-bad)", color: "#fca5a5" }}>
          <Icon name="exclamation-triangle-fill" size="1.1rem" />
          <span>{state.message}</span>
        </div>
      )}

      {state.phase === "indexed" && (
        <div className="glass-panel p-3 d-flex align-items-center gap-2 mb-3" style={{ borderColor: "var(--jc-ok)", color: "var(--jc-ok)" }}>
          <Icon task="check" size="1.1rem" />
          <span>
            Index finished: <strong>{state.status.asset_id}</strong> → <strong>{aiStatusLabel(state.status.ai_status)}</strong>
          </span>
        </div>
      )}

      <section className="glass-panel metal-edge p-4 mb-4">
{/* UI fix: keep a single index — the circled-number icon duplicated the literal "1". */}
          <h2 className="h6 fw-semibold mb-3">1 · Choose a document</h2>
        {assets.length === 0 ? (
          <p className="text-dim mb-0">No assets available. Upload a PDF or DOCX from the Secure Vault first.</p>
        ) : (
          <select
            value={selectedId}
            onChange={(e) => {
              setSelectedId(e.target.value);
              setState({ phase: "idle" });
            }}
            className="form-select form-select-glass"
            style={{ maxWidth: 460 }}
          >
            <option value="">Select an asset…</option>
            {assets.map((asset) => (
              <option key={asset.asset_id} value={asset.asset_id}>
                {asset.asset_name}
              </option>
            ))}
          </select>
        )}
      </section>

      {selected && (
        <section className="glass-panel metal-edge p-4 mb-4">
          <h2 className="h6 fw-semibold mb-3">2 · Work with {selected.asset_name}</h2>
          {statuses[selected.asset_id] && (
            <p className="text-dim mb-3" style={{ fontSize: "0.9rem" }}>
              Index status:{" "}
              <span style={{ color: aiStatusColor(statuses[selected.asset_id]), fontWeight: 700, textTransform: "uppercase" }}>
                {aiStatusLabel(statuses[selected.asset_id])}
              </span>
            </p>
          )}
          <div className="d-flex gap-2 flex-wrap mb-3">
            <button
              type="button"
              className="btn btn-glass btn-glass-accent d-inline-flex align-items-center gap-2"
              disabled={state.phase === "loading"}
              onClick={() => void indexAsset(selected.asset_id)}
            >
              {state.phase === "loading" && state.kind === "index" ? (
                <><span className="spinner-border spinner-border-sm" role="status" aria-hidden="true" /> Indexing…</>
              ) : (
                <><Icon task="upload" size="1rem" /> Index for AI</>
              )}
            </button>
            <button
              type="button"
              className="btn btn-glass btn-glass-ghost d-inline-flex align-items-center gap-2"
              disabled={state.phase === "loading" || statuses[selected.asset_id] !== "INDEXED"}
              onClick={() => void summarize(selected.asset_id)}
            >
              {state.phase === "loading" && state.kind === "summarize" ? "Summarizing…" : <><Icon name="file-text-fill" size="1rem" /> Summarize</>}
            </button>
          </div>

          <label htmlFor="ai-question" className="form-label small text-dim">
            Ask a grounded question
          </label>
          <div className="d-flex gap-2">
            <input
              id="ai-question"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              className="form-control-glass flex-grow-1"
              placeholder="Ask a question grounded in this document…"
            />
            <button
              type="button"
              className="btn btn-glass btn-glass-accent d-inline-flex align-items-center gap-2"
              disabled={state.phase === "loading" || !question.trim()}
              onClick={() => void ask(selected.asset_id)}
            >
              {state.phase === "loading" && state.kind === "ask" ? "Asking…" : <><Icon task="search" size="0.95rem" /> Ask</>}
            </button>
          </div>
        </section>
      )}

      {state.phase === "answer" && (
        <AnswerCard answer={state.answer} onClose={() => setState({ phase: "idle" })} />
      )}
    </PortalShell>
  );
}

function AnswerCard({ answer, onClose }: { answer: AIAnswer; onClose: () => void }) {
  const color = confidenceColor(answer.confidence);
  return (
    <div className="glass-panel metal-edge p-4">
      <div className="d-flex align-items-center justify-content-between gap-2 flex-wrap">
        <span className="glass-chip" style={{ color, borderColor: color, background: "transparent" }}>
          <Icon task="verify" size="0.9rem" />
          {confidenceLabel(answer.confidence)}
        </span>
        <button type="button" className="btn-icon" onClick={onClose} aria-label="Close answer">
          <Icon task="close" size="1.05rem" />
        </button>
      </div>
      <p className="mt-3 mb-3" style={{ fontSize: "1.02rem", lineHeight: 1.65, whiteSpace: "pre-wrap" }}>
        {answer.answer}
      </p>
      {answer.citations && answer.citations.length > 0 && (
        <div className="mt-3">
          <div className="text-dim fw-semibold mb-2">
            <Icon name="link-45deg" size="0.95rem" className="me-1" />
            Sources
          </div>
          <ul style={{ listStyle: "none", padding: 0, margin: 0 }}>
            {answer.citations.map((citation) => (
              <li
                key={citation.chunk_id || citation.page_or_section}
                className="glass-row p-3 mb-2"
              >
                <div className="text-faint" style={{ fontSize: "0.8rem", fontWeight: 600 }}>
                  {citation.page_or_section || "chunk"}
                </div>
                <div className="text-dim mt-1" style={{ fontSize: "0.9rem" }}>
                  {citation.text}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
      <p className="text-faint mt-3 mb-0" style={{ fontSize: "0.78rem" }}>
        Answers are generated from indexed chunks and cite the source text; they are not legal advice.
      </p>
    </div>
  );
}