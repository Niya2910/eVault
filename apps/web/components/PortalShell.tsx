"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { clearToken, getUser, isAuthenticated, ROLES } from "../lib/auth.mjs";
import { Icon, type TaskName } from "./Icon";

type User = {
  email?: string;
  role: keyof typeof ROLES | string;
  user_id?: string;
};

const ROLE_LABELS: Record<string, string> = {
  ADMIN: "System Administrator",
  JUDGE: "Judiciary",
  LAWYER: "Legal Counsel",
};

type NavEntry = {
  href: string;
  label: string;
  icon: TaskName;
  roles: string[] | null;
};

const NAV: NavEntry[] = [
  { href: "/dashboard", label: "System Status", icon: "dashboard", roles: null },
  // RBAC: Secure Vault is STRICTLY JUDGE-only (was visible to every role).
  { href: "/dashboard/upload", label: "Secure Vault", icon: "vault", roles: ["JUDGE"] },
  { href: "/dashboard/lock", label: "Judge Lock", icon: "lock", roles: null },
  { href: "/dashboard/intelligence", label: "AI Intelligence", icon: "intelligence", roles: null },
];

const ACTIVE_KEY: Record<"dashboard" | "vault" | "lock" | "intelligence", string> = {
  dashboard: "dashboard",
  vault: "upload",
  lock: "lock",
  intelligence: "intelligence",
};

function roleColor(role: string | undefined): string {
  if (role === ROLES.ADMIN) return "#d4af37";
  if (role === ROLES.JUDGE) return "#6fb3ff";
  if (role === ROLES.LAWYER) return "#34d399";
  return "#c4b5fd";
}

export default function PortalShell({
  active,
  children,
}: {
  active: "dashboard" | "vault" | "lock" | "intelligence";
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);

  useEffect(() => {
    if (!isAuthenticated()) {
      router.replace("/login");
      return;
    }
    setUser(getUser());
  }, [router]);

  function handleLogout() {
    clearToken();
    router.replace("/login");
  }

  const color = roleColor(user?.role);
  const activeKey = ACTIVE_KEY[active];
  const visibleNav = NAV.filter(
    (entry) => entry.roles === null || (user?.role != null && entry.roles.includes(user.role))
  );
  const activeEntry = visibleNav.find((entry) => entry.href.split("/").pop() === activeKey);

  return (
    <div className="jc-layout d-lg-flex">
      <aside
        className={`jc-sidebar glass-panel d-lg-flex flex-column ${sidebarOpen ? "" : "d-none"}`}
        style={{
          position: sidebarOpen ? "absolute" : "static",
          zIndex: 45,
          top: 0,
          left: 0,
          height: sidebarOpen ? "100vh" : "auto",
          borderRadius: 0,
          border: 0,
          boxShadow: "none",
          background: "rgba(7,13,24,0.72)",
        }}
      >
        <div className="d-flex align-items-center gap-2 mb-3 px-2 pt-1">
          <span>
            <Icon task="brand" size="1.4rem" />
          </span>
          <div>
            <div className="fw-semibold lh-sm" style={{ fontSize: "0.98rem" }}>
              JusticeChain OS
            </div>
            <div className="text-faint" style={{ fontSize: "0.68rem", letterSpacing: "0.08em", textTransform: "uppercase" }}>
              eVault · Government Portal
            </div>
          </div>
        </div>

        <nav className="d-flex flex-column gap-1 flex-grow-1">
          {visibleNav.map((entry) => (
            <Link
              key={entry.href}
              href={entry.href}
              onClick={() => setSidebarOpen(false)}
              className={`jc-nav-item${activeKey === entry.href.split("/").pop() ? " is-active" : ""}`}
              aria-current={activeKey === entry.href.split("/").pop() ? "page" : undefined}
            >
              <Icon task={entry.icon} size="1.05rem" />
              <span>{entry.label}</span>
            </Link>
          ))}
        </nav>

        <div className="px-2 mt-3 border-top pt-3" style={{ borderColor: "var(--jc-glass-line)" }}>
          <div className="text-faint" style={{ fontSize: "0.72rem", letterSpacing: "0.08em", textTransform: "uppercase" }}>
            JusticeChain OS · Internal use only
          </div>
        </div>
      </aside>

      <div className="flex-grow-1 d-flex flex-column" style={{ minWidth: 0 }}>
        <header className="jc-topbar">
          <button
            type="button"
            className="btn-icon d-lg-none"
            onClick={() => setSidebarOpen((v) => !v)}
            aria-label="Toggle navigation"
          >
            <Icon task="menu" size="1.15rem" />
          </button>

          <div className="d-lg-none d-flex align-items-center gap-2">
            <Icon task="brand" size="1.25rem" />
            <strong>JusticeChain OS</strong>
          </div>

          <div className="d-none d-lg-block" style={{ fontWeight: 600, fontSize: "1.02rem" }}>
            {activeEntry?.label ?? "Portal"}
          </div>

          <div className="ms-auto d-flex align-items-center gap-3">
            <span className="glass-chip d-none d-md-inline-flex">
              <span
                style={{
                  width: 8,
                  height: 8,
                  borderRadius: "50%",
                  background: color,
                  display: "inline-block",
                }}
              />
              {user?.role ?? "—"}
            </span>

            <div className="position-relative">
              <button
                type="button"
                className="d-flex align-items-center gap-2 btn-glass btn-glass-ghost"
                style={{ padding: "0.35rem 0.7rem" }}
                onClick={() => setProfileOpen((v) => !v)}
                aria-expanded={profileOpen}
              >
                <Icon task="user" size="1.25rem" />
                <span
                  className="d-none d-sm-inline"
                  style={{
                    maxWidth: 180,
                    overflow: "hidden",
                    textOverflow: "ellipsis",
                    whiteSpace: "nowrap",
                  }}
                >
                  {user?.email ?? "Account"}
                </span>
              </button>

              {profileOpen && (
                <div
                  className="p-3 position-absolute end-0 mt-2"
                  style={{
                    width: 300,
                    zIndex: 50,
                    /* Legibility fix: near-opaque backing instead of the see-through
                       glass-panel so dropdown text stays readable over any background. */
                    background: "rgba(7, 13, 24, 0.97)",
                    border: "1px solid var(--jc-glass-line)",
                    borderRadius: "var(--jc-radius)",
                    boxShadow: "var(--jc-shadow)",
                    backdropFilter: "blur(4px)",
                  }}
                >
                  <div
                    className="d-flex align-items-center gap-2 pb-2 border-bottom mb-2"
                    style={{ borderColor: "var(--jc-glass-line)" }}
                  >
                    <Icon task="user" size="2rem" />
                    <div style={{ minWidth: 0 }}>
                      <div
                        className="fw-semibold"
                        style={{
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {user?.email}
                      </div>
                      <div className="text-dim" style={{ fontSize: "0.8rem" }}>
                        {ROLE_LABELS[user?.role ?? ""] ?? user?.role}
                      </div>
                    </div>
                  </div>
                  <dl className="row mb-2" style={{ fontSize: "0.8rem" }}>
                    <dt className="col-5 text-faint">User ID</dt>
                    <dd className="col-7 mb-0 font-mono text-dim" style={{ wordBreak: "break-all" }}>
                      {user?.user_id ?? "—"}
                    </dd>
                    <dt className="col-5 text-faint">Role</dt>
                    <dd className="col-7 mb-0 text-dim">{user?.role ?? "—"}</dd>
                  </dl>
                  <button
                    type="button"
                    className="btn btn-glass btn-glass-accent w-100 d-flex align-items-center justify-content-center gap-2"
                    onClick={handleLogout}
                  >
                    <Icon task="logout" size="1.05rem" />
                    Sign out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        <main className="jc-content">{children}</main>
      </div>
    </div>
  );
}