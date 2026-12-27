# Project decisions
- Use the platform-supported TanStack Start React + TypeScript scaffold with Tailwind, shadcn/ui and Recharts; platform routing is infrastructure only, and the dashboard uses tabs.
- Keep demo REST polling and fallback behavior in src/lib/api.ts, calling same-origin paths that start with /api; there is no sign-in.
- The app ships as a static SPA (TanStack Start spa mode, shell written to dist/client/index.html) for a non-Node host: no server routes, server functions or AI calls, and '/' is the only route.
- Vite base is '/dashboard/' and router basepath is '/dashboard'; build asset URLs from import.meta.env.BASE_URL, never a root-relative path.
- Keep API response contracts and fixtures in src/lib/mockData.ts, and never persist the admin token.
