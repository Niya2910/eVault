"use client";

export type TaskName =
  | "dashboard"
  | "vault"
  | "intelligence"
  | "upload"
  | "download"
  | "view"
  | "verify"
  | "audit"
  | "filter"
  | "search"
  | "user"
  | "logout"
  | "close"
  | "menu"
  | "plus"
  | "check"
  | "back"
  | "refresh"
  | "zoomIn"
  | "zoomOut"
  | "fullscreen"
  | "brand"
  | "docPdf"
  | "docImage"
  | "docGeneric"
  | "folder"
  | "empty"
  | "lock"
  | "unlock"
  | "key"
  | "copy";

export const TASK_ICONS: Record<TaskName, string> = {
  dashboard: "bi-grid-1x2-fill",
  vault: "bi-shield-lock-fill",
  intelligence: "bi-cpu-fill",
  upload: "bi-cloud-arrow-up-fill",
  download: "bi-file-earmark-arrow-down-fill",
  view: "bi-eye-fill",
  verify: "bi-patch-check-fill",
  audit: "bi-clock-history",
  filter: "bi-funnel-fill",
  search: "bi-search",
  user: "bi-person-circle",
  logout: "bi-box-arrow-right",
  close: "bi-x-lg",
  menu: "bi-list",
  plus: "bi-plus-lg",
  check: "bi-check2",
  back: "bi-arrow-left-circle",
  refresh: "bi-arrow-clockwise",
  zoomIn: "bi-zoom-in",
  zoomOut: "bi-zoom-out",
  fullscreen: "bi-arrows-fullscreen",
  brand: "bi-bank",
  docPdf: "bi-file-earmark-pdf-fill",
  docImage: "bi-file-earmark-image-fill",
  docGeneric: "bi-file-earmark-text-fill",
  folder: "bi-folder-fill",
  empty: "",
  lock: "bi-lock-fill",
  unlock: "bi-unlock-fill",
  key: "bi-key-fill",
  copy: "bi-clipboard",
};

type IconProps = {
  task?: TaskName;
  name?: string;
  size?: number | string;
  className?: string;
  label?: string;
};

export function Icon({ task, name, size, className = "", label }: IconProps) {
  const iconClass = task ? TASK_ICONS[task] : name ? `bi-${name}` : "";
  if (!iconClass) return null;
  return (
    <i
      className={`bi ${iconClass}${className ? ` ${className}` : ""}`}
      style={{ fontSize: size ?? "1.1rem", lineHeight: 1 }}
      role={label ? "img" : undefined}
      aria-hidden={label ? undefined : true}
      aria-label={label}
    />
  );
}

export function fileIconFor(mimeType: string): TaskName {
  if (!mimeType) return "docGeneric";
  if (mimeType.includes("pdf")) return "docPdf";
  if (mimeType.startsWith("image/")) return "docImage";
  return "docGeneric";
}