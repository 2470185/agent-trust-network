"""python run.py demo: three agents finish real quiz jobs together, then a human presses STOP."""

from __future__ import annotations

from agents.runtime import network
from agents.world import build_world, run_job


def print_quiz(job: dict) -> None:
    quiz = job["submission"]["output"]["quiz"]["questions"]
    print("\n  Finished quiz (every answer is backed by a quote from the lesson):")
    for n, q in enumerate(quiz, start=1):
        print(f"   {n}. {q['question']}")
        print(f"      options: {', '.join(q['options'])}   answer: {q['answer']}")


def print_scores(http) -> None:
    print("\n  Agent            Owner            Status       Score  Verified tasks")
    for a in http.get("/api/dashboard/agents").json():
        print(f"  {a['display_name']:<16} {a['owner']:<16} {a['status']:<12} {a['score']:>5g}  {a['verified_tasks']}")


def main(jobs: int = 3) -> int:
    with network() as (http, token):
        print("Setting up a fresh network: 1 requester and 3 working agents, each with its own key.")
        world = build_world(http, token)
        job = {}
        for n in range(1, jobs + 1):
            print(f"\n--- Job {n}: quiz on 'The Water Cycle' ---")
            job = run_job(world)
        print_quiz(job)
        print_scores(http)

        print("\n--- Human control: a person presses STOP ---")
        world.admin("/api/control/stop")
        blocked = world.agents["Researcher"].client.get("/api/tasks/inbox")
        print(f"  Researcher tries to work: {blocked.status_code} {blocked.json()['detail']}")
        world.admin("/api/control/resume")
        print(f"  RESUME pressed: {world.agents['Researcher'].client.get('/api/tasks/inbox').status_code} OK")

        chain = http.get("/api/audit/verify").json()
        rows = len(http.get("/api/dashboard/audit?limit=1000").json())
        print(f"\n  Audit log: {rows} signed rows, hash chain intact: {chain['ok']}")
        print("  Tip: run 'python run.py server' in another window first to watch this live at "
              "http://127.0.0.1:8000/dashboard/")
    return 0
