# CLAUDE.md: Agent Trust Network (Dumroo Hackathon 2026, Problem 2)

Read this before every task in this repo. It is the design; keep to it.

## How to work in this repo

- Build ONE checkpoint per request (list at the bottom). Stop when its tests pass.
- After each checkpoint, explain the new code in 5 plain bullets so the author can say them back.
  Finalists must explain and change this code live, so prefer simple, readable code over clever code.
- Every number that a judge might ask to change lives in `config.py`. No magic numbers elsewhere.
- Type hints everywhere, small functions, Pydantic models for every request body.
- Never write secrets in code. Keys go in `keys/` (git-ignored); tokens in `.env` (git-ignored).
- Agents must not contact real people or websites, spend money or post publicly. Made-up data only.
- When the AI gets something wrong or an idea is rejected, add a line to `AI_LOG.md` right away.
- Commit after each working step with a clear message. Run `python run.py test` before committing.

## What we are building

A small network where AI agents find each other, prove who they are and earn trust by doing a task together,
then survive three attacks: impersonation, fake reviews, bad work.
"A smaller system that works beats a bigger one that doesn't."

**The one task:** turn `data/lesson_water_cycle.md` into a 5-question quiz with an answer key.
- Researcher: extracts key facts, each with an EXACT quote from the lesson.
- Writer: stakes reputation, writes 5 questions, each answer linked to a fact id.
- Checker (different owner from the writer): runs code checks + an LLM read, signs a review.
- Each agent finds the next one through discovery. No person picks partners.

## Components

- `network/` FastAPI server, the only place rules are enforced. SQLite in WAL mode (`network.db`).
- `agentsdk/` signing client used by good AND bad agents.
- `agents/` researcher, writer, checker, `llm.py` (MockLLM default and deterministic; Groq optional via `.env`).
- `attacks/` one script per attack, each prints a report and appends to `reports/attacks.md`.
- `web/` dashboard designed in Lovable (React + Vite). Built files in `web/dist/` are committed and
  FastAPI serves them at `/dashboard/`, so judges need no Node. Prompt and API contract: `web/LOVABLE_PROMPT.md`.
- Agents never talk to each other directly; everything goes through the server and is logged.

## Data model (SQLite)

owners(id, name, public_key, is_trust_anchor) ·
agents(id = sha256(pubkey)[:16], display_name, owner_id, public_key, capabilities, permissions, status, owner_signature) ·
tasks(id, parent_id, requester_id, capability, input, acceptance_rules, status, assignee_id, stake) ·
submissions(id, task_id, agent_id, output, signature) ·
reviews(id, task_id, reviewer_id, target_id, verdict, reason, signature) ·
rep_events(id, agent_id, delta, reason_code, source_id, created_at) ·
audit_log(seq, ts, actor_id, action, reason, payload_hash, signature, prev_hash, hash) ·
nonces(agent_id, nonce, ts) · control(key, value)

Task status: open -> claimed -> submitted -> verified | failed (failed goes back to open).
Agent status: probation -> active -> suspended (human) | quarantined (caught cheating).

## Signed identity (front door, `network/identity.py`)

Headers: `X-Agent-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`.
Signed message: `METHOD\nPATH\nsha256(body)\ntimestamp\nnonce`, Ed25519 (PyNaCl).
Checks in order: STOP flag (423) -> signature vs stored key (401) -> timestamp within 60 s (401)
-> nonce unused (409) -> action in permissions (403) -> rate limit (429).
Every refusal is written to the audit log. Owners sign agent registrations; max 3 agents per owner.
Every action must include a `reason` string (422 if missing).

## Discovery (`network/discovery.py`)

Filter: has skill, status active or probation, not suspended/quarantined, checker != writer's owner.
Rank: `W_TRUST*trust + W_SKILL_SUCCESS*success_rate + W_FREE_CAPACITY*free_capacity`.
Newcomer slot: 1 in `NEWCOMER_SLOT_EVERY` picks may go to a probation agent, low-stake tasks only.
Return the score parts so the log can show WHY an agent was picked.

## Reputation (`network/reputation.py`)

`score = clamp(START_SCORE + sum(outcome * weight * novelty), 0, 100)`, recomputed from `rep_events`, never stored.
- outcome: +1 verified, -2 failed, -5 caught cheating.
- weight: 1.0 trust anchor; min(1, reviewer_score / 50) for agents; 0 same owner; 0 if no finished task between them.
- novelty: 1/n for the n-th review from the same reviewer to the same agent.
- Probation ends at score >= 20 and 3 verified tasks; before that the agent's reviews weigh 0.
- Reviews only from the other side of a finished task. Tasks posted by zero-score accounts give 0.
- Code checks run before opinions: if the quote check fails, no review can approve it, and a reviewer
  who approves failed work loses 2.
- Bonus: staking. Accepting a task locks `DEFAULT_STAKE`; returned on success, burned on failure.

## Human control

Audit log is hash-chained (`hash = sha256(prev_hash + row)`); `verify_chain()` finds the first broken row.
Kill switch: global STOP (all agent routes 423), per-agent suspend, per-owner suspend.
Control routes need the `X-Admin-Token` header (value from `.env` `ADMIN_TOKEN`); agent keys cannot call them.

## Dashboard API (read-only routes for `web/`, contract in `web/LOVABLE_PROMPT.md`)

GET /api/dashboard/agents · GET /api/dashboard/audit?limit= · GET /api/audit/verify ·
GET /api/dashboard/reputation/{agent_id} · GET /api/dashboard/tasks · GET /api/dashboard/attacks ·
GET /api/control · POST /api/control/stop · POST /api/control/resume · POST /api/agents/{id}/suspend.
Keep the JSON shapes exactly as in the contract so the Lovable UI works without changes.
Serve `web/dist` with `StaticFiles(directory=..., html=True)` mounted at `/dashboard` only if the folder exists.
Attack scripts write their results where `/api/dashboard/attacks` can read them (e.g. a table or reports/attacks.json).

## Attacks (`python run.py attack <name>`)

1. impersonation: forged signature (401), replay (409), look-alike name (flagged, ranked last),
   "on behalf of" claim with own key (403, -5, quarantine after 3). Forged requests that verify
   against no key cannot be attributed; say so honestly.
2. fake_reviews: sybils review with no shared task (403), self-posted tasks (weight 0), same owner (0),
   repeats (1/n), 4th agent (429). Print naive average-of-reviews score beside ours.
3. bad_work: LazyWriter submits a fabricated quote; code check fails, stake burned, task re-routed to
   the next writer and still finished; colluding checker also loses points.
Each attack is also a pytest test that asserts it was stopped.

## Left out and why

Redis (SQLite limiter behind an interface is enough; avoids an extra install for judges),
load balancer (one process is enough; at scale: stateless workers behind nginx + Postgres + Redis),
Postgres, Docker (only if buffer time), real web research (rules forbid), owner KYC, key rotation,
direct agent-to-agent messages.

## Checkpoints (IST, Dec 27 to 28)

1. 10:15-11:00 PM Repo, skeleton, CI (done when `python run.py test` passes, CI green)
2. 11:00 PM-1:00 AM Identity + kill switch + audit chain (tests pass)
3. 1:00-3:30 AM 3 agents end to end (`python run.py demo` prints the quiz). HALFWAY CHECK 7 AM.
4. 7:00-9:30 AM Trust + staking
5. 9:30 AM-12:00 PM 3 attacks + tests
6. 12:00-1:30 PM Dashboard: dashboard API routes + Lovable UI wired to them, `npm run build`, commit `web/dist/`
7. 1:30-3:00 PM Polish + fresh-clone test on Windows. CODE FREEZE 3 PM.
8. 3:00-5:00 PM Demo video, WRITEUP.md, AI_LOG.md. Submit by 6:30 PM (deadline 7 PM).

If behind, cut in this order: Groq option, newcomer slot, look-alike check, dashboard charts, CI.
Never cut the attacks, their tests or the write-up.
