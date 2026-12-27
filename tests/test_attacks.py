"""Each attack script runs as a test: CI proves the defences on every push."""

from __future__ import annotations

import pytest

from attacks import bad_work, fake_reviews, impersonation
from attacks.common import honest_world
from tests.conftest import ADMIN


@pytest.fixture()
def trusted_world(http):
    return honest_world(http, ADMIN, verbose=False)


def test_impersonation_is_defended(trusted_world) -> None:
    report = impersonation.run(trusted_world)
    assert report.defended
    assert report.rep_after == 0 and report.rep_after < report.naive_after


def test_fake_reviews_are_defended(trusted_world) -> None:
    report = fake_reviews.run(trusted_world)
    assert report.defended
    assert report.rep_after <= report.rep_before < report.naive_after


def test_bad_work_is_defended(trusted_world) -> None:
    report = bad_work.run(trusted_world)
    assert report.defended
    assert report.rep_after < report.rep_before


def test_all_three_in_a_row_and_dashboard_shows_them(trusted_world, http) -> None:
    for attack in (impersonation, fake_reviews, bad_work):
        assert attack.run(trusted_world).defended
    rows = http.get("/api/dashboard/attacks").json()
    assert [r["name"] for r in rows] == ["impersonation", "fake_reviews", "bad_work"]
    assert all(r["defended"] for r in rows)
    assert http.get("/api/audit/verify").json()["ok"] is True
