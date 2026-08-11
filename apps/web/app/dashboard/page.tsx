"use client";

import { useEffect, useState } from "react";

import PortalShell from "../../components/PortalShell";
import { Icon } from "../../components/Icon";
import { getToken, getUser } from "../../lib/auth.mjs";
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

const STATUS_META: Record<string, { color: string; label: string; icon: string }> = {
  UP: { color: "#34d399", label: "Operational", icon: "bi-check-circle-fill" },
  OFFLINE: { color: "#f87171", label: "Offline", icon: "bi-x-circle-fill" },
  DEGRADED: { color: "#fbbf24", label: "Degraded", icon: "bi-exclamation-triangle-fill" },
};

export default function Dashboard() {
  const [user, setUser] = useState<User | null>(null);
  const [overview, setOverview] = useState<Overview>({
    overall: OFFLINE,
    gateway: OFFLINE,
    services: [],
  });
  const [loading, setLoading] = useState(true);
  const [lastChecked, setLastChecked] = useState<string | null>(null);

  useEffect(() => {
    setUser(getUser());
    const gatewayUrl = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";
    let cancelled = false;

    async function refresh(): Promise<void> {
      try {
        const headers: Record<string, string> = {};
        const token = getToken();
        if (token) headers.Authorization = `Bearer ${token}`;
        const response = await fetch(`${gatewayUrl}/platform/status`, { headers });
        if (!response.ok) throw new Error(`gateway responded ${response.status}`);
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
  }, []);

  const overallMeta = STATUS_META[overview.overall] ?? { color: "#a2b3cc", label: overview.overall, icon: "bi-question-circle" };

  return (
    <PortalShell active="dashboard">
      <div className="mb-4">
        <h1 className="h3 fw-semibold mb-1">System Status</h1>
        <p className="text-dim mb-0" style={{ fontSize: "0.92rem" }}>
          {user ? `Signed in as ${user.email} · ${user.role} perspective` : "Loading profile…"}
        </p>
      </div>

      <div className="glass-panel metal-edge p-4 mb-4 d-flex flex-wrap align-items-center gap-3">
        <span
          style={{
            width: 16,
            height: 16,
            borderRadius: "50%",
            background: overallMeta.color,
            boxShadow: `0 0 18px ${overallMeta.color}`,
            display: "inline-block",
          }}
        />
        <div>
          <div className="fw-semibold" style={{ fontSize: "1.05rem" }}>
            {overallMeta.label}
          </div>
          <div className="text-faint" style={{ fontSize: "0.82rem" }}>
            {loading
              ? "Checking connectivity…"
              : lastChecked
                ? `Last checked ${lastChecked} · auto-refreshes every 15s`
                : "Connectivity unknown"}
          </div>
        </div>
        {loading && (
          <span className="spinner-border spinner-border-sm ms-auto text-light" role="status" aria-hidden="true" />
        )}
      </div>

      {!loading && (
        <div className="row g-3">
          <div className="col-12 col-lg-6">
            <ServiceCard name="Gateway" status={overview.gateway} />
          </div>
          {overview.services.map((item) => (
            <div className="col-12 col-lg-6" key={item.service}>
              <ServiceCard name={item.service} status={item.status} />
            </div>
          ))}
        </div>
      )}

      <p className="text-faint mt-4 mb-0" style={{ fontSize: "0.82rem" }}>
        Live health telemetry from the platform gateway. Partial outages are reflected on each service card.
      </p>
    </PortalShell>
  );
}

function ServiceCard({ name, status }: { name: string; status: string }) {
  const meta = STATUS_META[status] ?? { color: "#a2b3cc", label: status, icon: "bi-question-circle" };
  const isUp = status === UP;
  return (
    <div className="glass-row d-flex align-items-center gap-3 p-3 h-100">
      <span className="btn-icon" style={{ background: "rgba(255,255,255,0.06)", color: meta.color }}>
        <i className={`bi ${meta.icon}`} style={{ fontSize: "1.15rem" }} aria-hidden="true" />
      </span>
      <div className="flex-grow-1" style={{ minWidth: 0 }}>
        <div className="fw-semibold" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {name}
        </div>
        <div className="text-faint" style={{ fontSize: "0.82rem" }}>{meta.label}</div>
      </div>
      <span
        className="glass-chip"
        style={{ color: meta.color, borderColor: `${meta.color}55`, background: `${meta.color}14` }}
      >
        <span style={{ width: 8, height: 8, borderRadius: "50%", background: meta.color, display: "inline-block" }} />
        {isUp ? "UP" : status}
      </span>
    </div>
  );
}