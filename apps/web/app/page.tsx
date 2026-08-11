import Link from "next/link";

export default function Home() {
  return (
    <main
      className="d-flex align-items-center justify-content-center px-3"
      style={{ minHeight: "100vh", position: "relative", zIndex: 1, padding: "2rem 0" }}
    >
      <div style={{ width: 620, maxWidth: "100%", textAlign: "center" }}>
        <div
          className="mx-auto d-inline-flex align-items-center justify-content-center metal-edge glass-panel mb-4"
          style={{ width: 88, height: 88, borderRadius: 26 }}
        >
          <i className="bi bi-bank text-gold" style={{ fontSize: "2.6rem" }} aria-hidden="true" />
        </div>
        <h1
          className="fw-semibold mb-2"
          style={{ fontSize: "clamp(2rem, 5vw, 3.2rem)", letterSpacing: "-0.02em", background: "linear-gradient(180deg, #ffffff, #c8d6ea)", WebkitBackgroundClip: "text", backgroundClip: "text", color: "transparent" }}
        >
          JusticeChain OS
        </h1>
        <p className="text-dim mb-0" style={{ fontSize: "1.05rem" }}>
          Blockchain eVault for legal records — encrypted at rest, integrity-anchored,
          governed by role-based access.
        </p>

        <div className="d-flex justify-content-center gap-3 mt-4 flex-wrap">
          <Link
            href="/login"
            className="btn btn-glass btn-glass-accent d-inline-flex align-items-center gap-2"
          >
            <i className="bi bi-box-arrow-in-right" aria-hidden="true" />
            Sign in
          </Link>
          <Link
            href="/dashboard"
            className="btn btn-glass btn-glass-ghost d-inline-flex align-items-center gap-2"
          >
            <i className="bi bi-grid-1x2-fill text-dim" aria-hidden="true" />
            View platform status
          </Link>
        </div>

        <div className="d-flex justify-content-center gap-2 flex-wrap mt-5">
          <span className="glass-chip"><i className="bi bi-shield-lock-fill text-ok" aria-hidden="true" /> AES-256-GCM</span>
          <span className="glass-chip"><i className="bi bi-patch-check-fill text-ok" aria-hidden="true" /> SHA-256 anchored</span>
          <span className="glass-chip"><i className="bi bi-clock-history text-warn" aria-hidden="true" /> Durable audit trail</span>
          <span className="glass-chip"><i className="bi bi-cpu-fill text-ok" aria-hidden="true" /> Grounded AI review</span>
        </div>
      </div>
    </main>
  );
}