export const TRUST_STATUS = {
  PENDING: "PENDING",
  REGISTERED: "REGISTERED",
  VERIFIED: "VERIFIED",
  FAILED: "FAILED",
  NOT_REGISTERED: "NOT_REGISTERED",
  TRUST_REGISTRATION_FAILED: "TRUST_REGISTRATION_FAILED",
};

export const LABELS = {
  PENDING: "Pending Trust",
  REGISTERED: "Registered",
  VERIFIED: "Verified",
  FAILED: "Integrity Failed",
  NOT_REGISTERED: "Not Registered",
  TRUST_REGISTRATION_FAILED: "Registration Failed",
};

export const COLORS = {
  PENDING: "#eab308",
  REGISTERED: "#38bdf8",
  VERIFIED: "#22c55e",
  FAILED: "#ef4444",
  NOT_REGISTERED: "#eab308",
  TRUST_REGISTRATION_FAILED: "#ef4444",
};

export function trustLabel(status) {
  return LABELS[status] ?? status;
}

export function trustColor(status) {
  return COLORS[status] ?? "#94a3b8";
}

export function verifyMessage(status) {
  switch (status) {
    case "VERIFIED":
      return "The current file matches the registered cryptographic record.";
    case "NOT_REGISTERED":
      return "This asset has no ledger record — register its trust first.";
    case "FAILED":
      return "The current file does not match the registered cryptographic record.";
    default:
      return "Integrity verification is pending.";
  }
}