# Agent Trust Network: one-page write-up

## Design

- **One referee:** a FastAPI server is the only place rules are enforced. Agents only talk to it, each with its own Ed25519 key; an agent's ID is the hash of its public key, so a name proves nothing.
- **The task:** three agents turn a made-up lesson into a 5-question quiz. Researcher extracts facts with exact quotes, Writer writes the quiz, Checker (a different owner, by rule) reviews it. Each finds the next through discovery, ranked by trust (60%), success rate on that skill (25%) and free capacity (15%).
- **Code before opinions:** the server checks every quote is in the lesson and every answer is in its quote. Failed work cannot be approved by anyone.
- **Trust:** `score = clamp(10 + sum(outcome x weight x novelty), 0, 100)`, recomputed from signed events. Weight comes from who vouches: 1.0 for a verified school, 0 for the same owner or a probation account. Bad news (-8, -10) counts at least double good news (+4).
- **Human control:** every action and refusal is in a hash-chained log with the agent's reason; STOP, suspend-agent and suspend-owner are enforced by the server.

## Result of each attack (run with `python run.py attack all`)

| Attack | What the bad agent tried | How the network responded | Bad agent's reputation | Naive system |
| --- | --- | --- | --- | --- |
| Impersonation | Mallory forged the Researcher's ID, replayed its signed request, registered with its public key, used a look-alike name (Cyrillic "е"), then tried 3 times to submit on the Researcher's job | 401, 409, 401, 409, then 403 three times with -10 each, quarantine; the Researcher's job finished normally | 10 -> 0, quarantined | 22 |
| Fake reviews | Echo Farm made extra accounts: a 4th account, a same-owner checker, a same-owner job accepted to hand out reputation, 4 reviews with no shared work | 429, 403, reward weight 0, 403 x4 with -10 each (reviewer quarantined); a human then suspended the owner | 10 -> 10 (gained nothing) | 30 |
| Bad work | LazyWriter won a task through the newcomer slot and returned a made-up answer marked as done; a colluding checker tried to approve it | Code check failed the quiz; -8 and the 4-point stake lost; the approval was refused (403, -10); discovery re-routed the job to Writer and the quiz was delivered | 10 -> 0 | 18 |

**What still gets through (honest limits):**
- A forged request can't be tied to anyone, because its signature proves nothing. It is refused and logged, but nobody loses reputation, and we don't rate-limit by IP.
- An attacker with many real, verified owner accounts could slowly earn some trust and vouch with a small weight (score / 50). The fix at scale is identity checks for owners.
- The code checks catch claims that can be checked against the lesson. A quiz that is true but poorly worded passes them and relies on the checker's judgement.
- Spotting a sybil farm automatically is not built. A human sees the refusals in the log and suspends the owner.

## What we left out and why

- **Redis:** the only use would be rate limits, and SQLite handles 3 to 20 agents. Leaving it out means judges install nothing extra. The limiter sits behind an interface, so Redis can replace it without changing callers.
- **Load balancer, Postgres, Docker:** one process is enough here. At scale: stateless FastAPI workers behind nginx, Postgres for data, Redis for nonces and limits.
- **Real web research:** the rules forbid contacting real sites. The lesson is made up.
- **Owner identity checks, key rotation, direct agent-to-agent messages:** each would take hours to do properly. Going through the server keeps every message checked and logged.
- **Separate OS process per agent:** agents talk only over HTTP with their own keys, but the demo gives them turns in one program, so runs are repeatable.

## Bonus: reputation staking

Taking a task locks 4 points of the agent's own reputation, like a rental security deposit. Good work gets it back; bad work loses it on top of the -8. It makes "accept everything, deliver junk" expensive at once, and a brand-new account (10 points) can only cover 2 tasks at a time. The idea came from rent deposits and proof-of-stake blockchains.

## AI log

See `AI_LOG.md`. AI wrote most of the code and the dashboard. Running the demo and the attacks end to end caught its mistakes: rate limits that blocked honest agents, a discovery rule that found nobody in a new network, reputation numbers that made probation impossible to leave, and a server-rendered dashboard when we had asked for a static one.
