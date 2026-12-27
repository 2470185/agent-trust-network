"""Attack scripts a judge can run: python run.py attack <name>."""

from attacks import bad_work, fake_reviews, impersonation

ATTACKS = {"impersonation": impersonation.run, "fake_reviews": fake_reviews.run, "bad_work": bad_work.run}
