import { getToken } from "./auth.mjs";

const GATEWAY_URL = process.env.NEXT_PUBLIC_GATEWAY_URL || "http://localhost:8000";

export async function fetchAssetBytes(assetId) {
  const token = getToken();
  if (!token) throw new Error("Not signed in.");
  const response = await fetch(`${GATEWAY_URL}/api/assets/${assetId}/content`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (response.status === 403) throw new Error("403: access denied");
  if (response.status === 404) throw new Error("404: not found");
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const arrayBuffer = await response.arrayBuffer();
  const mime = response.headers.get("content-type") || "application/octet-stream";
  return { blob: new Blob([arrayBuffer], { type: mime }), mime };
}

export function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename || "document";
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

export async function downloadAsset(assetId, filename) {
  const { blob } = await fetchAssetBytes(assetId);
  downloadBlob(blob, filename);
}