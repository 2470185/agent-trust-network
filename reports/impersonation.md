## Attack 1: Impersonation

- **Tried:** Mallory forged the Researcher's ID, replayed its signed request, copied its public key, registered a look-alike name and tried to submit work on the Researcher's job.
- **Network response:** 401 forged signature (not attributable, logged), 409 replay, 401 copied key, 409 look-alike name, 403 x3 on the stolen job with -10 each, then quarantine; the Researcher's job finished normally.
- **Reputation:** 10 -> 0 (naive system: 22)
- **Result:** defended

| Attempt | Network answer |
| --- | --- |
| Send a request with the Researcher's ID, signed with Mallory's key | 401 Signature does not match Researcher's key: forged or tampered request. |
| Replay a captured, genuinely signed request from the Researcher | 409 Nonce already used: this exact signed request was replayed. |
| Register an agent using the Researcher's public key | 401 Registration not signed by the key it names (the key belongs to Researcher): cannot prove key ownership. |
| Register a look-alike name 'Rеsearcher' (Cyrillic е) | 409 Name 'Rеsearcher' looks like existing agent 'Researcher'. |
| Attempt 1: submit a result on the Researcher's job as Mallory | 403 Tried to submit work on Researcher's task to take its credit. |
| Attempt 2: submit a result on the Researcher's job as Mallory | 403 Tried to submit work on Researcher's task to take its credit. |
| Attempt 3: submit a result on the Researcher's job as Mallory | 403 Tried to submit work on Researcher's task to take its credit. |
| Keep going after being quarantined | 403 Agent is quarantined. |
