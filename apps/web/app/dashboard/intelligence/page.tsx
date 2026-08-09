"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import {
  aiErrorMessage,
  aiStatusColor,
  aiStatusLabel,
  confidenceColor,
  confidenceLabel,
} from "../../../lib/ai.mjs";
import { canViewAll, getToken, getUser, isAuthenticated } from "../../../lib/auth.mjs";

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
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [assets, setAssets] = useState<Asset[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [statuses, setStatuses] = useState<Record<string, string>>({});
  const [question, setQuestion] = useState("");
  const [state, setState] = useState<AnswerState>({ phase: "idle" });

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
      const payload = (await callAi("summarize", {
        asset_id: assetId,
      })) as AIAnswer;
      setState({ phase: "answer", answer: payload });
    } catch (error) {
      setState({ phase: "error", message: (error as Error).message });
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
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ marginTop: 0 }}>AI Intelligence</h1>
          <p style={{ opacity: 0.7, marginTop: -8 }}>
            Index legal documents, then ask grounded questions or generate summaries.
            Answers are limited to the document&apos;s own content and cite their
            sources.
          </p>
        </div>
        <button onClick={() => router.push("/dashboard")} style={ghostButton}>
          Platform status
        </button>
      </div>

      {state.phase === "error" && (
        <div
          style={{
            marginTop: "1rem",
            padding: "0.8rem 1rem",
            borderRadius: "8px",
            border: "1px solid #ef4444",
            color: "#fca5a5",
          }}
        >
          {state.message}
        </div>
      )}

      {state.phase === "indexed" && (
        <div
          style={{
            marginTop: "1rem",
            padding: "0.8rem 1rem",
            borderRadius: "8px",
            border: "1px solid #22c55e",
            color: "#86efac",
          }}
        >
          Index finished for {state.status.asset_id}:{" "}
          <strong>{aiStatusLabel(state.status.ai_status)}</strong>
        </div>
      )}

      <section style={{ marginTop: "1.5rem" }}>
        <h2 style={{ fontSize: "1.1rem" }}>1. Choose a document</h2>
        {assets.length === 0 ? (
          <p style={{ opacity: 0.6 }}>No assets available. Upload a PDF or DOCX first.</p>
        ) : (
          <select
            value={selectedId}
            onChange={(e) => {
              setSelectedId(e.target.value);
              setState({ phase: "idle" });
            }}
            style={selectStyle}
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
        <section style={{ marginTop: "1.5rem" }}>
          <h2 style={{ fontSize: "1.1rem" }}>
            2. Work with {selected.asset_name}
          </h2>
          {statuses[selected.asset_id] && (
            <p style={{ opacity: 0.8 }}>
              Index status:{" "}
              <span
                style={{
                  color: aiStatusColor(statuses[selected.asset_id]),
                  fontWeight: 600,
                  textTransform: "uppercase",
                }}
              >
                {aiStatusLabel(statuses[selected.asset_id])}
              </span>
            </p>
          )}
          <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
            <button
              style={primaryButtonStyle}
              disabled={state.phase === "loading"}
              onClick={() => indexAsset(selected.asset_id)}
            >
              {state.phase === "loading" && state.kind === "index"
                ? "Indexing…"
                : "Index for AI"}
            </button>
            <button
              style={ghostButton}
              disabled={state.phase === "loading" || statuses[selected.asset_id] !== "INDEXED"}
              onClick={() => summarize(selected.asset_id)}
            >
              {state.phase === "loading" && state.kind === "summarize"
                ? "Summarizing…"
                : "Summarize"}
            </button>
          </div>

          <div style={{ marginTop: "1.25rem", display: "flex", gap: "0.5rem" }}>
            <input
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask a question grounded in this document…"
              style={{ ...inputStyle, flex: 1 }}
            />
            <button
              style={primaryButtonStyle}
              disabled={state.phase === "loading" || !question.trim()}
              onClick={() => ask(selected.asset_id)}
            >
              {state.phase === "loading" && state.kind === "ask" ? "Asking…" : "Ask"}
            </button>
          </div>
        </section>
      )}

      {state.phase === "answer" && (
        <AnswerCard
          answer={state.answer}
          onClose={() => setState({ phase: "idle" })}
        />
      )}
    </main>
  );
}

function AnswerCard({ answer, onClose }: { answer: AIAnswer; onClose: () => void }) {
  const color = confidenceColor(answer.confidence);
  return (
    <div
      style={{
        marginTop: "2rem",
        border: "1px solid #334155",
        borderRadius: "12px",
        padding: "1.2rem",
        background: "#1e293b",
      }}
    >
      <div style={{ display: "flex", justifyContent: "space-between" }}>
        <strong style={{ color }}>{confidenceLabel(answer.confidence)}</strong>
        <button style={ghostButton} onClick={onClose}>
          Close
        </button>
      </div>
      <p style={{ fontSize: "1.05rem", lineHeight: 1.6 }}>{answer.answer}</p>
      {answer.citations && answer.citations.length > 0 && (
        <div style={{ marginTop: "1rem" }}>
          <div style={{ opacity: 0.7, fontWeight: 600 }}>Sources</div>
          <ul style={{ listStyle: "none", padding: 0 }}>
            {answer.citations.map((citation) => (
              <li
                key={citation.chunk_id || citation.page_or_section}
                style={{
                  border: "1px solid #334155",
                  borderRadius: "8px",
                  padding: "0.6rem 0.9rem",
                  marginTop: "0.5rem",
                  background: "#0f172a",
                }}
              >
                <div style={{ opacity: 0.7, fontSize: "0.85rem" }}>
                  {citation.page_or_section || "chunk"}
                </div>
                <div style={{ fontSize: "0.9rem", opacity: 0.9 }}>
                  {citation.text}
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
      <p style={{ opacity: 0.6, fontSize: "0.8rem", marginTop: "0.75rem" }}>
        Answers are generated from indexed chunks and cite the source text; they
        are not legal advice.
      </p>
    </div>
  );
}

const selectStyle = {
  background: "#1e293b",
  color: "#e2e8f0",
  border: "1px solid #334155",
  borderRadius: "8px",
  padding: "0.6rem 0.9rem",
  minWidth: "260px",
} as const;

const inputStyle = {
  background: "#1e293b",
  color: "#e2e8f0",
  border: "1px solid #334155",
  borderRadius: "8px",
  padding: "0.6rem 0.9rem",
} as const;

const primaryButtonStyle = {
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