export const SUPPORTED = "SUPPORTED";
export const INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE";

export const NOT_INDEXED = "NOT_INDEXED";
export const INDEXED = "INDEXED";
export const INDEXING = "INDEXING";
export const INDEX_FAILED = "INDEX_FAILED";

export function confidenceLabel(confidence) {
  if (confidence === INSUFFICIENT_EVIDENCE) {
    return "Insufficient evidence — not enough grounding in the document";
  }
  if (confidence === SUPPORTED) {
    return "Supported by the document";
  }
  return "Unknown";
}

export function confidenceColor(confidence) {
  if (confidence === SUPPORTED) return "#22c55e";
  if (confidence === INSUFFICIENT_EVIDENCE) return "#eab308";
  return "#94a3b8";
}

export function aiStatusLabel(status) {
  switch (status) {
    case NOT_INDEXED:
      return "Not indexed";
    case INDEXED:
      return "Indexed";
    case INDEXING:
      return "Indexing";
    case INDEX_FAILED:
      return "Index failed";
    default:
      return status || "Unknown";
  }
}

export function aiStatusColor(status) {
  switch (status) {
    case INDEXED:
      return "#22c55e";
    case INDEXING:
      return "#38bdf8";
    case INDEX_FAILED:
      return "#ef4444";
    default:
      return "#94a3b8";
  }
}

export function aiErrorMessage(status, body, fallback) {
  const detail = body && typeof body.detail === "string" ? body.detail : "";
  if (detail) return detail;
  switch (status) {
    case 400:
      return "Unsupported file type. AI intelligence supports PDF and DOCX documents only.";
    case 401:
      return "Your session token was not accepted. Please sign in again.";
    case 403:
      return "You may not access this asset. Index and questions are limited to the document owner.";
    case 404:
      return "Asset not found in the vault.";
    case 409:
      return "Document is not indexed yet. Index it before asking or summarizing.";
    case 503:
      return "No AI provider is configured on the server (missing OpenAI key/model).";
    case 502:
      return "The AI service failed while processing the request. Check that the LLM provider is reachable and try again.";
    default:
      return fallback || "The AI request failed. Please try again.";
  }
}