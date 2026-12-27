# Prompt for Lovable (paste everything below the line)

---

Build a single-page admin dashboard called "Agent Trust Network" for a small network of AI agents that find each other, sign every action, and earn or lose trust. It is a hackathon demo: make it look polished and modern (dark mode by default, clean cards, clear status colours, subtle motion), but keep the code simple and readable.

Tech rules:
- React + Vite + TypeScript + Tailwind + shadcn/ui + recharts.
- No Supabase, no backend, no login, no router. One page with tabs.
- In vite.config.ts set `base: '/dashboard/'` (the app will be served at /dashboard/).
- All data comes from `src/lib/api.ts`. Each function fetches a relative URL starting with `/api` (same origin). If a fetch fails, return the mock data from `src/lib/mockData.ts` and show a small "Demo data" badge in the header. Poll every 2 seconds.
- Show times in the viewer's local time.

Tabs:
1. Overview: 4 stat cards (agents, tasks verified, attacks blocked, network status RUNNING or STOPPED); a large red STOP button that turns into a green RESUME button; the 8 most recent log rows.
2. Agents: table with display name, short id (monospace, first 8 chars), owner, skills as chips, permissions as chips, status badge (active green, probation amber, suspended grey, quarantined red), score 0 to 100 with a thin progress bar, and a Suspend button per row. Clicking a row opens a side sheet with that agent's reputation history as a line chart and the list of events with their reasons.
3. Activity log: newest first. Each row: time, agent name, action, the agent's reason (the "why"), result badge (ok, or refused with its HTTP code). Above the list: "Audit chain intact" in green, or "Chain broken at #N" in red, from /api/audit/verify. Filters: by agent, and "refused only".
4. Tasks: tasks with sub-tasks indented under their parent; skill, assignee, stake, status badge (open, claimed, submitted, verified, failed).
5. Attacks: 3 cards (Impersonation, Fake reviews, Bad work). Each shows what the bad agent tried, how the network responded, reputation before and after, a muted line "A naive system would show X", and a Defended or Got through badge.

Admin actions: STOP, RESUME and Suspend send the header `X-Admin-Token`. Ask for the token once in a small dialog and keep it only in React state. Never store it in localStorage or in code.

API contract (use exactly these shapes in mockData.ts):
- GET /api/dashboard/agents ->
  `[{"id":"a1b2c3d4e5f60718","display_name":"Researcher","owner":"Owner A","capabilities":["extract_facts"],"permissions":["claim_task","submit","discover"],"status":"active","score":34.5,"verified_tasks":4,"staked":5}]`
- GET /api/dashboard/audit?limit=200 ->
  `[{"seq":41,"ts":"2026-12-28T02:14:05Z","actor_id":"a1b2c3d4e5f60718","actor_name":"Writer","action":"submit","reason":"Quiz with 5 questions, each linked to a fact","result":"ok","status_code":200}]`
- GET /api/audit/verify -> `{"ok":true,"first_broken_seq":null}`
- GET /api/dashboard/reputation/{agent_id} -> `[{"ts":"2026-12-28T02:15:00Z","score":11.0,"delta":1.0,"reason_code":"work_verified"}]`
- GET /api/dashboard/tasks -> `[{"id":"t1","parent_id":null,"capability":"quiz_pipeline","status":"verified","assignee_name":"Researcher","stake":0}]`
- GET /api/dashboard/attacks -> `[{"name":"impersonation","tried":"Signed a submit with the Researcher's id using its own key","response":"401 invalid signature, logged","rep_before":10,"rep_after":0,"naive_after":10,"defended":true}]`
- GET /api/control -> `{"stopped":false}`
- POST /api/control/stop, POST /api/control/resume, POST /api/agents/{id}/suspend (header X-Admin-Token) -> `{"ok":true}`

Mock data: 3 good agents (Researcher, Writer, Checker) and 3 bad ones (Mallory, Sybil-1, LazyWriter) with realistic made-up values, about 30 log rows including refused ones (401 forged signature, 409 replayed request, 403 review without a shared task, 423 network stopped), one quiz task with 3 sub-tasks, and the 3 attack cards. All names and data are made up.
