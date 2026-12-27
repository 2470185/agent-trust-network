## Attack 2: Fake reviews

- **Tried:** Echo Farm made extra accounts to review Boaster with no shared work, posted jobs to Boaster from its own accounts, tried to have its own account do the check, and made a 4th account.
- **Network response:** 429 for a 4th account; 403 and -10 for each review with no shared task (the reviewer is quarantined after 3); 403 for a same-owner checker; the same-owner acceptance carried weight 0, so Boaster gained nothing; a human then suspended the owner.
- **Reputation:** 10 -> 10 (naive system: 30)
- **Result:** defended

| Attempt | Network answer |
| --- | --- |
| Create a 4th agent under the same owner | 429 Owner 'Echo Farm' already has 3 agents (limit 3). |
| Boaster asks Sybil-2 (same owner) to be its official checker | 403 Separation of duties: Sybil-2 has the same owner as the author. |
| Sybil-1 (same owner) accepts Boaster's job to hand out reputation | 200 accepted, but the reward weight was 0 (same owner, requester on probation): Boaster +0 |
| Sybil-1 posts a 5-star review of Boaster without being assigned the check | 403 Review of Boaster's work without being assigned to check it (no shared task). |
| Sybil-2 posts a 5-star review of Boaster without being assigned the check | 403 Review of Boaster's work without being assigned to check it (no shared task). |
| Sybil-1 posts a 5-star review of Boaster without being assigned the check | 403 Review of Boaster's work without being assigned to check it (no shared task). |
| Sybil-1 posts a 5-star review of Boaster without being assigned the check | 403 Review of Boaster's work without being assigned to check it (no shared task). |
| Boaster keeps working after the owner is suspended | 403 Owner 'Echo Farm' is suspended by a human operator. |
