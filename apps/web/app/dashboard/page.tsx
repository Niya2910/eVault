"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { canUpload, clearToken, getToken, getUser, isAuthenticated } from "../../lib/auth.mjs";
import { classifyStatus, UP, OFFLINE, DEGRADED } from "../../lib/status.mjs";

type ServiceRow = { service: string; status: string };
type Overview = {
  overall: string;
  gateway: string;
  services: ServiceRow[];
};

type User = {
  email?: string;
  role: string;
};

const STATUS_COLORS: Record<string, string> = {
  UP: "#22c55e",
  OFFLINE: "#ef4444",
  DEGRADED: "#eab308",
};

export default function Dashboard() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [overview, setOverview] = useState<Overview>({
    overall: OFFLINE,
    gateway: OFFLINE,
    services: [],
  });
  const [loading, setLoading] = useState(true);
  const [lastChecked, setLastChecked] = useState<string | null>(null);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/login");
      return;
    }
    setUser(getUser());

    const gatewayUrl =
      process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";
    let cancelled = false;

    async function refresh(): Promise<void> {
      try {
        const headers: Record<string, string> = {};
        const token = getToken();
        if (token) headers.Authorization = `Bearer ${token}`;
        const response = await fetch(`${gatewayUrl}/platform/status`, { headers });
        if (!response.ok) {
          throw new Error(`gateway responded ${response.status}`);
        }
        const payload = await response.json();
        if (!cancelled) {
          setOverview(classifyStatus(payload, undefined));
          setLastChecked(new Date().toLocaleTimeString());
        }
      } catch (error) {
        if (!cancelled) {
          setOverview(classifyStatus(undefined, error as Error));
          setLastChecked(new Date().toLocaleTimeString());
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void refresh();
    const timer = setInterval(refresh, 15000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [router]);

  const overallColor = STATUS_COLORS[overview.overall] ?? "#94a3b8";

  function handleLogout() {
    clearToken();
    router.replace("/login");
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
          alignItems: "center",
          marginBottom: "1.5rem",
        }}
      >
        <h1 style={{ margin: 0 }}>Platform Status</h1>
        {user && (
          <div style={{ textAlign: "right" }}>
            <div style={{ fontWeight: 600 }}>{user.email}</div>
            <div style={{ opacity: 0.7, textTransform: "uppercase" }}>{user.role}</div>
            <button onClick={handleLogout} style={logoutStyle}>
              Log out
            </button>
          </div>
        )}
      </div>

      <div
        style={{
          display: "flex",
          gap: "1rem",
          alignItems: "center",
          marginBottom: "1.5rem",
        }}
      >
        <span
          style={{
            width: "14px",
            height: "14px",
            borderRadius: "50%",
            background: overallColor,
            display: "inline-block",
          }}
        />
        <strong>{overview.overall}</strong>
        {lastChecked && (
          <span style={{ opacity: 0.6 }}>last checked {lastChecked}</span>
        )}
      </div>

      {loading ? (
        <p>Checking connectivity…</p>
      ) : (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
          <StatusCard name="gateway" status={overview.gateway} />
          {overview.services.map((item) => (
            <StatusCard key={item.service} name={item.service} status={item.status} />
          ))}
        </div>
      )}

      <p style={{ opacity: 0.6, marginTop: "2rem" }}>
        Dashboard auto-refreshes every 15 seconds and reflects partial outages.
      </p>

      <p style={{ marginTop: "1rem" }}>
        {user && canUpload(user.role) && (
          <>
            <Link href="/dashboard/upload" style={{ color: "#38bdf8" }}>
              Go to Vault upload
            </Link>
            {" · "}
          </>
        )}
        <Link href="/dashboard/intelligence" style={{ color: "#38bdf8" }}>
          AI Intelligence
        </Link>
        <Link href="/" style={{ color: "#38bdf8" }}>
          Home
        </Link>
      </p>
    </main>
  );
}

function StatusCard({ name, status }: { name: string; status: string }) {
  const color = STATUS_COLORS[status] ?? "#94a3b8";
  const isUp = status === UP;
  return (
    <div
      style={{
        border: "1px solid #334155",
        borderRadius: "8px",
        padding: "0.9rem 1.2rem",
        display: "flex",
        justifyContent: "space-between",
        alignItems: "center",
        background: "#1e293b",
      }}
    >
      <span>{name}</span>
      <span style={{ color, fontWeight: 600, textTransform: "uppercase" }}>
        {isUp ? "UP" : status}
      </span>
    </div>
  );
}

const logoutStyle = {
  marginTop: "0.5rem",
  background: "none",
  border: "1px solid #334155",
  color: "#94a3b8",
  borderRadius: "6px",
  padding: "0.3rem 0.8rem",
  cursor: "pointer",
} as const;