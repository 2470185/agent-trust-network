# AI log

What we used AI for, what it got wrong, and what we changed or rejected. Entries are added as they
happen. Tools used: Claude (planning, most of the Python code, tests), Claude Code, Lovable (dashboard UI).

| Time (IST) | What AI was used for | What it got wrong, or what we rejected | What we did instead |
| --- | --- | --- | --- |
| Dec 27, 10 PM | Plan the architecture | First advice was to use Redis for rate limits; that adds an install judges must do to run the attacks | SQLite token bucket behind a small interface; Redis listed under "left out and why" |
| Dec 27, 11 PM | Lovable: build the dashboard | Asked for a static single-page app; it built a server-rendered app for its own hosting, plus an "AI activity brief" that used its paid AI service | Asked Lovable to switch to static SPA mode and remove the AI feature |
| Dec 28, 12:30 AM | Lovable: report where the build goes | Said the output was `dist/client`; our build put it in `.output/public` | `python run.py build-dashboard` looks in both and copies to `web/build` |
| Dec 28, 12:35 AM | Install the dashboard | Plain `npm install` crashed (npm dependency-tree bug) | `npm install --legacy-peer-deps` |
| Dec 28, 1 AM | Reputation numbers | First numbers (+1 / -2 / -5, leave probation at 20) meant no agent could ever leave probation in a demo-length run | Rescaled to +4 / -8 / -10, probation exit at 18 with 3 verified tasks, novelty 1/sqrt(n); kept "bad news counts double" |
| Dec 28, 1 AM | Discovery | First version only returned active agents, so a brand-new network found nobody at all | Normal slot uses active agents first and falls back to probation agents only when none are active |
| Dec 28, 1:15 AM | Rate limits | First limits (30 burst, 2/s; 5 reviews per hour) blocked the honest agents in our own demo | Raised the limits and added polite back-off on 429 in the agent client; the sybils are stopped by the shared-task rule, not by limits |
| Dec 28, 1:20 AM | Database reset for demo runs | Reset failed on foreign keys when run against an existing database | Reset turns foreign-key checks off while it wipes the tables |
| Dec 28, 1:30 AM | Fake-reviews attack script | First version quarantined the sybil before the "accept" step, so the weight-0 defence never got shown | Reordered the script so each defence is tested and reported on its own |
| Dec 28, 1:30 AM | Idea: detect sybil clusters automatically (graph analysis) | Rejected: too big for 24 hours and hard to explain live | A human sees the pattern in the log and suspends the owner with one call |
| Dec 28, 1:50 AM | Robustness tests on bad input | Sending a non-JSON body to agent registration crashed the server (500) because the error message held raw bytes | Return a clean 422 listing only field names and messages; added a test that sends 15 kinds of bad input |
| Dec 28, 10:55 AM | Lovable dashboard "Trust, over time" chart | It drew a made-up rising curve up to 95, labelled "demo trend", while real scores were about 19. A judge could fairly call that misleading | Replaced it with real data: the chart now reads each agent's reputation events from the API and plots the score after every event |
