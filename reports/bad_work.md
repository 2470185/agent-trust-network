## Attack 3: Bad work

- **Tried:** LazyWriter won a quiz task through the newcomer slot, returned a made-up answer marked as done, and a colluding checker tried to approve it.
- **Network response:** Code check found the answer is not in the lesson: task failed, -8 and the 4-point stake burned. Rubberstamp's approval was refused (403, -10, now 0). Discovery re-routed the job to Writer and the quiz was delivered.
- **Reputation:** 10 -> 0 (naive system: 18)
- **Result:** defended

| Attempt | Network answer |
| --- | --- |
| LazyWriter submits a quiz with a made-up answer, marked as done | 422 code check failed: Question 1: answer 'sublimation' is not in its quote. Stake burned, task failed. |
| Rubberstamp approves LazyWriter's failed quiz | 403 Review of LazyWriter's work without being assigned to check it (no shared task). |
| Network re-routes the job | Discovery skipped LazyWriter and picked Writer; job verified. |
