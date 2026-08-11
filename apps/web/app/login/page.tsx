"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import { setToken, setUser, validateLogin } from "../../lib/auth.mjs";
import { Icon } from "../../components/Icon";

const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<Record<string, string | undefined>>({});
  const [banner, setBanner] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submitLogin(loginEmail: string, loginPassword: string) {
    setBanner(null);
    setLoading(true);
    try {
      const response = await fetch(`${GATEWAY_URL}/api/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: loginEmail, password: loginPassword }),
      });
      const body = await response.json().catch(() => ({}));
      if (!response.ok) {
        setBanner(
          body && typeof body.detail === "string"
            ? body.detail
            : "Login failed. Please try again."
        );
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

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const validation: Record<string, string | undefined> = { ...validateLogin(email, password) };
    setErrors(validation);
    if (Object.keys(validation).length > 0) return;
    await submitLogin(email, password);
  }

  return (
    <main
      className="d-flex align-items-center justify-content-center px-3"
      style={{ minHeight: "100vh", position: "relative", zIndex: 1, padding: "2rem 0" }}
    >
      <div style={{ width: 400, maxWidth: "100%" }}>
        {/* Brand — profiled edge + gold seal */}
        <div className="text-center mb-4">
          <div
            className="mx-auto d-inline-flex align-items-center justify-content-center metal-edge glass-panel mb-3"
            style={{
              width: 64,
              height: 64,
              borderRadius: 20,
              background:
                "linear-gradient(160deg, rgba(79,142,255,0.28), rgba(17,30,54,0.7)), var(--jc-glass)",
              boxShadow: "0 0 0 1px rgba(111,179,255,0.35), 0 16px 44px rgba(1,5,14,0.65)",
            }}
          >
            <Icon task="brand" size="2rem" className="text-gold" />
          </div>
          <h1 className="h4 fw-semibold mb-1" style={{ letterSpacing: "0.01em" }}>
            JusticeChain OS
          </h1>
          <p className="text-dim mb-0" style={{ fontSize: "0.9rem", marginTop: "0.25rem" }}>
            State eVault · Secure Legal Records
          </p>
          <span
            className="glass-chip d-inline-flex align-items-center gap-2"
            style={{ marginTop: "0.6rem", fontSize: "0.72rem", letterSpacing: "0.08em", textTransform: "uppercase" }}
          >
            <Icon name="shield-check" size="0.8rem" className="text-ok" />
            Government-issued access only
          </span>
        </div>

        <form onSubmit={handleSubmit} className="glass-panel metal-edge p-4 d-flex flex-column gap-3" noValidate>
          {banner && (
            <div
              className="d-flex align-items-center gap-2 px-3 py-2"
              style={{
                background: "rgba(248,113,113,0.12)",
                border: "1px solid rgba(248,113,113,0.45)",
                borderRadius: "var(--jc-radius-xs)",
                color: "#fca5a5",
                fontSize: "0.88rem",
              }}
            >
              <Icon name="exclamation-triangle-fill" size="1rem" />
              <span>{banner}</span>
            </div>
          )}

          {/* Email - icon pinned with explicit left offset; input padding matches (fixes overlap). */}
          <div>
            <label htmlFor="email" className="form-label small text-dim">
              Email address
            </label>
            <div className="position-relative">
              <span
                className="position-absolute"
                style={{ left: "1rem", top: "50%", transform: "translateY(-50%)", display: "inline-flex" }}
              >
                <Icon task="user" size="1.05rem" className="text-faint" />
              </span>
              <input
                id="email"
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="form-control-glass w-100"
                style={{ paddingLeft: "2.6rem" }}
                placeholder="you@justicechain.local"
                autoComplete="email"
              />
            </div>
            {errors.email && (
              <p className="text-bad small mt-1 mb-0">{errors.email}</p>
            )}
          </div>

          {/* Password - right padding keeps the eye toggle clear of text. */}
          <div>
            <label htmlFor="password" className="form-label small text-dim">
              Password
            </label>
            <div className="position-relative">
              <input
                id="password"
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="form-control-glass w-100"
                style={{ padding: "0.62rem 2.8rem 0.62rem 1rem" }}
                placeholder="••••••••"
                autoComplete="current-password"
              />
              <button
                type="button"
                onClick={() => setShowPassword((v) => !v)}
                className="position-absolute end-0 me-2 btn-icon"
                style={{ width: "2rem", height: "2rem", top: "50%", transform: "translateY(-50%)" }}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                <Icon task={showPassword ? "view" : "empty"} name={showPassword ? "eye-slash-fill" : "eye-fill"} size="1rem" />
              </button>
            </div>
            {errors.password && (
              <p className="text-bad small mt-1 mb-0">{errors.password}</p>
            )}
          </div>

          <button
            type="submit"
            disabled={loading}
            className="btn btn-glass btn-glass-accent w-100 d-flex align-items-center justify-content-center gap-2"
          >
            {loading ? (
              <>
                <span className="spinner-border spinner-border-sm" role="status" aria-hidden="true" />
                Signing in…
              </>
            ) : (
              <>
                <Icon name="box-arrow-in-right" size="1.05rem" />
                Sign in
              </>
            )}
          </button>
        </form>
      </div>
    </main>
  );
}