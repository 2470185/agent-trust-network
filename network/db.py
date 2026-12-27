"""SQLite tables and helpers (WAL mode).

Tables: owners, agents, tasks, submissions, reviews, rep_events, audit_log, nonces, control.

Checkpoint: 2 (Identity + kill switch). See CLAUDE.md for the design.
"""
