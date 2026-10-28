# Kensa AI dashboard

Next.js 16 (App Router, Turbopack) + React 19 + Tailwind CSS 4 + Recharts. See the
[project README](../README.md) for the full picture.

```bash
npm ci
npm run dev          # http://localhost:3000, expects the API at NEXT_PUBLIC_KENSA_API_URL (default http://localhost:8000)
npm run lint && npm run typecheck && npm run build
```

Pages (`src/app`): overview, runs (list and detail), new run, compare, error analysis, dataset explorer,
methodology, settings. Data fetching and views live in `src/views`, shared UI in `src/components`,
the typed API client in `src/lib/api.ts`.
