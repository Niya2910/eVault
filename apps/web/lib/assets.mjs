export const ALLOWED_EXTENSIONS = ["pdf", "docx", "png", "jpg", "jpeg"];
export const MAX_UPLOAD_BYTES = 25 * 1024 * 1024;

export function isAllowedFile(file) {
  const ext = file.name.split(".").pop() || "";
  return ALLOWED_EXTENSIONS.includes(ext.toLowerCase());
}

export function isTooLarge(file) {
  return file.size > MAX_UPLOAD_BYTES;
}

export function formatBytes(bytes) {
  if (bytes === 0) return "0 B";
  const units = ["B", "KB", "MB", "GB"];
  const i = Math.min(Math.floor(Math.log(bytes) / Math.log(1024)), units.length - 1);
  return `${(bytes / 1024 ** i).toFixed(1)} ${units[i]}`;
}

export function formatDate(value) {
  if (!value) return "-";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "-";
  return date.toLocaleString();
}

export function errorMessageFor(status) {
  switch (status) {
    case 400:
      return "Unsupported file type. Allowed: PDF, DOCX, PNG, JPG (max 25 MB).";
    case 413:
      return "File too large. Maximum upload size is 25 MB.";
    case 404:
      return "Asset not found.";
    case 500:
      return "Encryption or storage failed on the server. Please try again.";
    case 502:
    case 503:
      return "Vault service is unreachable. Please try again later.";
    default:
      return "Upload failed. Please check the file and try again.";
  }
}

export function extractStatus(error) {
  if (!error) return 0;
  if (error.status) return error.status;
  if (typeof error.getStatus === "function") return error.getStatus();
  return 0;
}