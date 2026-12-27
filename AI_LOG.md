# AI log

What we used AI for, what it got wrong, and what we changed or rejected.
Add one line as it happens; do not wait until the end.

| Time (IST) | What I asked the AI | What it got wrong or I rejected | What I did instead |
| --- | --- | --- | --- |
| Dec 27, 10 PM | Plan the architecture | First advice was to use Redis for rate limits; on review that adds an install judges must do to run the attacks | SQLite token bucket behind an interface, Redis listed under "left out and why" |
