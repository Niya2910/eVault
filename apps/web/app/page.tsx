import Link from "next/link";

export default function Home() {
  return (
    <main
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        gap: "1rem",
        background: "#0f172a",
        color: "#e2e8f0",
      }}
    >
      <h1 style={{ margin: 0 }}>JusticeChain OS</h1>
      <p style={{ margin: 0, opacity: 0.7 }}>
        Blockchain eVault for legal records
      </p>
      <Link
        href="/dashboard"
        style={{
          padding: "0.6rem 1.2rem",
          borderRadius: "8px",
          background: "#38bdf8",
          color: "#0f172a",
          textDecoration: "none",
          fontWeight: 600,
        }}
      >
        View Platform Status
      </Link>
    </main>
  );
}