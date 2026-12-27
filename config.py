"""Every tunable number in one place.

A judge's "small live change" (make bad work cost more, weigh trust more in discovery,
tighten rate limits) should be a one-line edit in this file.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

# --- Paths -----------------------------------------------------------------------------
DB_PATH = Path(os.getenv("DB_PATH", ROOT / "network.db"))
KEYS_DIR = ROOT / "keys"  # private keys live here; folder is in .gitignore
REPORTS_DIR = ROOT / "reports"
LESSON_PATH = ROOT / "data" / "lesson_water_cycle.md"

# --- Server ----------------------------------------------------------------------------
NETWORK_URL = os.getenv("NETWORK_URL", "http://127.0.0.1:8000")
ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "")

# --- Identity (signed requests) --------------------------------------------------------
AGENT_ID_LENGTH = 16  # first N hex chars of sha256(public key)
MAX_CLOCK_SKEW_SECONDS = 60  # reject requests with older/newer timestamps
MAX_AGENTS_PER_OWNER = 3

# --- Reputation ------------------------------------------------------------------------
START_SCORE = 10.0
MIN_SCORE, MAX_SCORE = 0.0, 100.0
OUTCOME_VERIFIED = 4.0  # work passed code checks + review, and the job was accepted
OUTCOME_FAILED = -8.0  # work failed verification (twice the size of a reward)
OUTCOME_CHEATING = -10.0  # caught acting for another agent, reviewing without a task, etc.
TRUST_ANCHOR_WEIGHT = 1.0  # a human owner who posts real tasks
REVIEWER_FULL_WEIGHT_AT = 50.0  # agent requester weight = min(1, score / this)
NOVELTY_POWER = 0.5  # novelty = 1 / n ** NOVELTY_POWER for the n-th reward from the same requester
PROBATION_EXIT_SCORE = 18.0
PROBATION_EXIT_TASKS = 3
QUARANTINE_AFTER_STRIKES = 3

# --- Staking (bonus idea) --------------------------------------------------------------
DEFAULT_STAKE = 4.0
HIGH_VALUE_STAKE_FRACTION = 0.10

# --- Discovery ranking -----------------------------------------------------------------
W_TRUST = 0.60
W_SKILL_SUCCESS = 0.25
W_FREE_CAPACITY = 0.15
NEWCOMER_SLOT_EVERY = 10  # 1 in N picks may go to a probation agent (low-stake tasks only)
MAX_OPEN_TASKS_PER_AGENT = 3

# --- Rate limits (token bucket) --------------------------------------------------------
RATE_LIMIT_CAPACITY = 120  # burst size per agent
RATE_LIMIT_REFILL_PER_SECOND = 10.0
REVIEW_LIMIT_PER_HOUR = 30  # reviews one agent may send per hour

# --- LLM -------------------------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "mock")  # "mock" or "groq"
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
QUIZ_QUESTIONS = 5
