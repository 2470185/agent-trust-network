# CLAUDE.md: Agent Trust Network (Dumroo Hackathon 2026, Problem 2)

Read this before every task in this repo. It describes the code as built; keep to it.

## How to work in this repo

- The system is built and tested (60 tests). Today's work is understanding it, small changes and polish.
- When asked to explain a file, give 5 plain bullets, an analogy, and the one line of code that matters most.
  Finalists must explain and change this code live, so prefer simple, readable code over clever code.
- Every number a judge might ask to change lives in `config.py`. No magic numbers elsewhere.
- Type hints, small functions, Pydantic models for request bodies. Run `python run.py test` before committing.
- Never write secrets in code. Tokens live in `.env` (git-ignored).
- Agents must not contact real people or websites, spend money or post publicly. Made-up data only.
- When the AI gets something wrong or an idea is rejected, add a line to `AI_LOG.md` right away.
- Code freeze is 3 PM IST, Dec 28. After that: demo video, WRITEUP.md, submission only.

## File map

| File | What it does |
| --- | --- |
| `run.py` | Every command: setup, server, demo, attack, dashboard, test, build-dashboard |
| `config.py` | All weights and limits |
| `agentsdk/signing.py` | The signed message format, shared by server and agents |
| `agentsdk/keys.py`, `agentsdk/client.py` | Ed25519 keys; `SignedClient` adds ID, timestamp, nonce, signature |
| `network/identity.py` | The front door checks (and look-alike name detection, admin token check) |
| `network/routes_agents.py` | Register owners/agents, discover, post/claim/submit/review/accept tasks |
| `network/routes_admin.py` | Dashboard data, STOP/RESUME, suspend agent/owner, reset, attack results |
| `network/reputation.py` | Score formula, requester weight, novelty, status changes, staking |
| `network/discovery.py` | Filter + rank partners |
| `network/verify.py` | Code checks for facts and quizzes |
| `network/audit.py` | Hash-chained log + `verify_chain()` |
| `network/db.py`, `control.py`, `ratelimit.py`, `models.py`, `main.py` | Storage, kill switch, token bucket, request models, app factory |
| `agents/teacher.py`, `researcher.py`, `writer.py`, `checker.py` | The requester and the 3 working agents |
| `agents/llm.py` | `MockLLM` (default) and optional `GroqLLM` |
| `agents/world.py`, `runtime.py`, `demo.py` | Network setup, server start-up, `python run.py demo` |
| `attacks/*.py` | One script per attack; `common.py` holds the report format |
| `web/` | Lovable dashboard source; `web/build` is what the server serves at `/dashboard/` |

## The one task

TeacherDesk (owner "Sunrise School", a trust anchor) posts a `quiz_pipeline` job for `data/lesson_water_cycle.md`.
Researcher claims it, does `extract_facts` itself (every fact has an exact quote), discovers a Writer for
`write_quiz`, the Writer discovers an independent Checker (`check_quiz`, must be a different owner), the Checker
reviews, the Researcher delivers, TeacherDesk accepts and everyone with verified work earns reputation.
Sub-tasks always carry the root job's lesson text, so code checks use the real lesson.

## Front door (network/identity.py)

Headers `X-Agent-Id`, `X-Timestamp`, `X-Nonce`, `X-Signature`; signed text is
`METHOD\nPATH?QUERY\nsha256(body)\ntimestamp\nnonce`. Order: STOP 423 -> headers 401 -> known agent 401 ->
signature 401 -> timestamp 60 s 401 -> nonce 409 -> owner suspended / agent suspended or quarantined 403 ->
permission 403 -> rate limit 429. Every refusal is logged. Every action needs a `reason` (422 without).

## Reputation (network/reputation.py)

`score = clamp(10 + sum(outcome * weight * novelty), 0, 100)` from `rep_events`, never stored.
- outcome: +4 verified (paid when the requester accepts the job), -8 failed work or a wrong review,
  -10 caught cheating (submitting on someone else's task, reviewing without an assigned check), minus the stake.
- weight (requester of the job vs worker): 1.0 trust anchor; 0 same owner; 0 requester not active; else score/50.
- novelty: 1/sqrt(n) for the n-th reward from the same requester owner.
- probation -> active at score >= 18 and 3 verified tasks; 3 strikes -> quarantined.
- staking: claiming locks 4 points; discovery hides agents that cannot cover it.
- Each reputation event is sealed in the audit log; editing one breaks `verify_chain()`.

## Discovery (network/discovery.py)

Filter: has the skill, active or probation, owner not suspended, not the requester, under 3 open tasks, can cover
the stake, and for checks not the author's owner. Rank: 0.6 trust + 0.25 success rate + 0.15 free capacity.
Normal slot = active agents (probation only if no active one exists); newcomer slot = probation agents only.

## Attacks (`python run.py attack <name>`)

1. impersonation: forged ID 401, replay 409, copied public key 401, look-alike name 409, submit on the
   Researcher's job 403 x3 with -10 each, then quarantine.
2. fake_reviews: 4th account 429, same-owner checker 403, same-owner acceptance pays weight 0, reviews with no
   assigned check 403 with -10, then a human suspends the owner.
3. bad_work: LazyWriter (newcomer slot) submits a made-up answer, code check fails, -8 and stake lost;
   Rubberstamp's approval 403 with -10; the job is re-routed to Writer and delivered.

## Dashboard API (shapes in web/LOVABLE_PROMPT.md; tested in tests/test_dashboard_api.py)

GET /api/dashboard/agents · /api/dashboard/audit?limit= · /api/audit/verify · /api/dashboard/reputation/{id} ·
/api/dashboard/tasks · /api/dashboard/attacks · /api/control. POST /api/control/stop|resume,
/api/agents/{id}/suspend|resume, /api/owners/{id}/suspend (header X-Admin-Token).

## Left out and why

Redis, load balancer, Postgres, Docker, real web research, owner identity checks, key rotation, direct
agent-to-agent messages, automatic sybil-cluster detection, one OS process per agent. Reasons in WRITEUP.md.
