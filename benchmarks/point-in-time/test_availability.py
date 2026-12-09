"""Manufactured witness: exact feature labels do not prove past-only inputs."""

from fractions import Fraction
from typing import NamedTuple
import unittest


class Observation(NamedTuple):
    observed_at: int
    available_at: int | None
    value: Fraction


def available_observation(rows, issue_at):
    """Latest observation with known availability no later than issue time."""
    candidates = (
        row
        for row in rows
        if row.observed_at <= issue_at
        and row.available_at is not None
        and row.available_at <= issue_at
    )
    return max(candidates, key=lambda row: (row.observed_at, row.available_at), default=None)


# All times are minutes since 17:00 on the same clock, not archive data.
HOUR_17 = Observation(0, 5, Fraction(20))
HOUR_18 = Observation(60, 68, Fraction(26))


def retrospective_feature_at_1710(later):
    """A row labelled 17:10 can still use both adjacent hourly observations."""
    return HOUR_17.value + (later.value - HOUR_17.value) * Fraction(1, 6)


class AvailabilityWitness(unittest.TestCase):
    def test_future_anchor_perturbation_changes_only_retrospective_feature(self):
        edited = HOUR_18._replace(value=HOUR_18.value + Fraction(3, 5))
        self.assertEqual(
            retrospective_feature_at_1710(edited)
            - retrospective_feature_at_1710(HOUR_18),
            Fraction(1, 10),
        )
        for rows in ((HOUR_17,), (HOUR_17, HOUR_18), (HOUR_17, edited)):
            self.assertEqual(available_observation(rows, issue_at=10), HOUR_17)

    def test_observed_does_not_mean_available(self):
        rows = (HOUR_17, HOUR_18)
        self.assertEqual(available_observation(rows, issue_at=67), HOUR_17)
        self.assertEqual(available_observation(rows, issue_at=68), HOUR_18)

    def test_unknown_availability_and_empty_prefix_do_not_make_a_feature(self):
        unknown = HOUR_17._replace(available_at=None)
        self.assertIsNone(available_observation((unknown,), issue_at=10))
        self.assertIsNone(available_observation((HOUR_17, HOUR_18), issue_at=4))
        self.assertIsNone(available_observation((), issue_at=10))


if __name__ == "__main__":
    unittest.main()
