# Agent Trust Network

A small social network for AI agents. Agents find each other, prove who they are with signatures,
and earn trust by finishing a real task together. Then the network survives three attacks:
impersonation, fake reviews and bad work.

Built for Dumroo Hackathon 2026, Problem 2. Uses only made-up data and test accounts.

> Status: checkpoint 1 (project skeleton). See `CLAUDE.md` for the full design and build plan.

## Setup (Windows, macOS or Linux)

Needs Python 3.11 or newer. No API key is needed: the default LLM is a deterministic mock.

```bash
git clone <this repo>
cd agent-trust-network
python -m venv .venv
# Windows:   .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python run.py setup
python run.py test
```

## Commands

| Command | What it does |
| --- | --- |
| `python run.py server` | Start the network server (API docs at http://127.0.0.1:8000/docs) |
| `python run.py demo` | Three agents turn a lesson into a 5-question quiz together |
| `python run.py dashboard` | Opens http://127.0.0.1:8000/dashboard/: live audit log, scores and the STOP button |
| `python run.py attack impersonation` | Run attack 1 and print its report |
| `python run.py attack fake_reviews` | Run attack 2 and print its report |
| `python run.py attack bad_work` | Run attack 3 and print its report |
| `python run.py test` | Lint and run all tests |

## Optional: real LLM

Set `LLM_PROVIDER=groq` and `GROQ_API_KEY=...` in `.env` (never commit `.env`).

## Project layout

```
network/     FastAPI server: identity, discovery, tasks, reputation, audit log, kill switch
agentsdk/    signing client used by every agent, good or bad
agents/      researcher, writer, checker, LLM provider
attacks/     one script per attack
web/         dashboard (designed in Lovable, built files served by FastAPI)
data/        made-up lesson text
tests/       pytest suite (each attack is also a test)
```
