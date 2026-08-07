"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { setToken, setUser, validateLogin } from "../../lib/auth.mjs";

const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [banner, setBanner] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const validation = validateLogin(email, password);
    const nextErrors: Record<string, string | undefined> = { ...validation };
    setErrors(nextErrors);
    setBanner(null);
    if (Object.keys(validation).length > 0) return;

    setLoading(true);
    try {
      const response = await fetch(`${GATEWAY_URL}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const body = await response.json();
      if (!response.ok) {
        const detail =
          body && typeof body.detail === "string"
            ? body.detail
            : "Login failed. Please try again.";
        setBanner(detail);
        return;
      }
      setToken(body.access_token);
      setUser(body.user);
      router.push("/dashboard");
    } catch {
      setBanner("Network error. Please ensure the gateway is reachable.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main
      style={{
        minHeight: "100vh",
        background: "#0f172a",
        color: "#e2e8f0",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        fontFamily: "system-ui, sans-serif",
      }}
    >
      <form
        onSubmit={handleSubmit}
        style={{
          background: "#1e293b",
          border: "1px solid #334155",
          borderRadius: "12px",
          padding: "2rem",
          width: "360px",
          display: "flex",
          flexDirection: "column",
          gap: "1rem",
        }}
      >
        <h1 style={{ margin: 0 }}>JusticeChain Sign In</h1>

        {banner && (
          <div
            style={{
              background: "#450a0a",
              border: "1px solid #ef4444",
              color: "#fca5a5",
              padding: "0.7rem 1rem",
              borderRadius: "8px",
            }}
          >
            {banner}
          </div>
        )}

        <div>
          <label htmlFor="email" style={labelStyle}>
            Email
          </label>
          <input
            id="email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            style={inputStyle}
            placeholder="you@justicechain.local"
          />
          {errors.email && <p style={errorStyle}>{errors.email}</p>}
        </div>

        <div>
          <label htmlFor="password" style={labelStyle}>
            Password
          </label>
          <div style={{ position: "relative" }}>
            <input
              id="password"
              type={showPassword ? "text" : "password"}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              style={inputStyle}
              placeholder="••••••••"
            />
            <button
              type="button"
              onClick={() => setShowPassword((value) => !value)}
              style={toggleStyle}
            >
              {showPassword ? "Hide" : "Show"}
            </button>
          </div>
          {errors.password && <p style={errorStyle}>{errors.password}</p>}
        </div>

        <button type="submit" disabled={loading} style={submitStyle(loading)}>
          {loading ? "Signing in…" : "Sign in"}
        </button>

        <p style={{ opacity: 0.6, fontSize: "0.8rem", margin: 0 }}>
          Demo credentials: admin@justicechain.local / Admin@123
        </p>
      </form>
    </main>
  );
}

const labelStyle = {
  display: "block",
  marginBottom: "0.4rem",
  opacity: 0.85,
} as const;

const inputStyle = {
  width: "100%",
  boxSizing: "border-box" as const,
  padding: "0.6rem 0.8rem",
  borderRadius: "8px",
  border: "1px solid #475569",
  background: "#0f172a",
  color: "#e2e8f0",
} as const;

const toggleStyle = {
  position: "absolute",
  right: "0.5rem",
  top: "50%",
  transform: "translateY(-50%)",
  background: "none",
  border: "none",
  color: "#38bdf8",
  cursor: "pointer",
  fontSize: "0.85rem",
} as const;

const errorStyle = {
  color: "#fca5a5",
  fontSize: "0.8rem",
  margin: "0.3rem 0 0",
} as const;

function submitStyle(loading: boolean) {
  return {
    padding: "0.7rem 1rem",
    borderRadius: "8px",
    border: "none",
    fontWeight: 600,
    cursor: loading ? "not-allowed" : "pointer",
    background: loading ? "#0e7490" : "#38bdf8",
    color: "#0f172a",
  } as const;
}