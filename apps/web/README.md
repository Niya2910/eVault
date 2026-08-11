# Web App

Public portal for JusticeChain OS (Next.js 14, App Router).

Role-aware glass portal for Admin, Judge, and Lawyer users with
Apple-inspired Liquid Glass & metallic styling (Bootstrap 5 layout, custom CSS
design system, Three.js 3D background) and a unified Bootstrap Icons task-icon
system.

## Run

```bash
npm install
NEXT_PUBLIC_GATEWAY_URL=http://localhost:8000 npm run dev
```

Open http://localhost:3000.

## Pages

- `/` — landing page with Sign in / platform status actions.
- `/login` — JWT login with demo role account quick-access.
- `/dashboard` — platform health telemetry (`GET /platform/status`).
- `/dashboard/upload` — Secure Vault: encrypted upload, live document
  preview + download, integrity verification (JUDGE), case timeline, filters.
- `/dashboard/intelligence` — grounded AI index / query / summarize.

All portal pages share `components/PortalShell` (glass sidebar + topbar,
role-aware navigation, profile menu).

## Document preview

`components/PdfViewer.tsx` fetches decrypted bytes via
`GET /api/assets/{asset_id}/content` (JWT carried in the header — never in the
URL), materialises a same-origin Blob URL, and renders natively in an iframe.
A hardware fallback to the Mozilla PDF.js canvas renderer is built in,
particularly for iOS devices with weak inline-PDF support. The PDF.js worker is
served from `public/pdf.worker.min.js`.

Secure download uses the same Blob path (`lib/documents.mjs`).

## Configuration

- `NEXT_PUBLIC_GATEWAY_URL` — base URL of the gateway (runtime env).