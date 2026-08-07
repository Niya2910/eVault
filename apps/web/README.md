# Web App

Public web portal for JusticeChain OS (Next.js, App Router).

## Status

Implemented: landing page and a Mission-000 platform status dashboard.

## Run

```bash
npm install
NEXT_PUBLIC_GATEWAY_URL=http://localhost:8000 npm run dev
```

Open http://localhost:3000.

## Pages

- `/` — landing page with link to the dashboard.
- `/dashboard` — reads `GET /platform/status` from the gateway and renders
  gateway + registered service status (UP / OFFLINE). Degrades gracefully
  when the gateway or downstream services are unreachable.

## Configuration

- `NEXT_PUBLIC_GATEWAY_URL` — base URL of the gateway (runtime env).