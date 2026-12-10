#!/usr/bin/env python3
"""Offline reference for Sweat Check's window and score edge cases."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import NamedTuple
import unittest


class Player(NamedTuple):
    side: str
    name: str
    starter: bool
    kickoff: datetime | None
    state: str


def briefing(now, user, opponent, players, *, final=False, complete=True):
    if final:
        return {"final": True}
    future = [p for p in players if p.starter and p.state == "scheduled"
              and p.kickoff is not None and p.kickoff > now]
    first = min((p.kickoff for p in future), default=None)
    unknown = any(p.starter and (p.state == "unknown" or
                  (p.state == "scheduled" and
                   (p.kickoff is None or p.kickoff <= now))) for p in players)
    remaining_opponent = any(p.starter and p.side == "opponent"
                             and p.state not in ("final", "inactive") for p in players)
    margin = None if user is None or opponent is None else Decimal(opponent) - Decimal(user)
    return {
        "window": first,
        "in_window": tuple(p.name for p in future if p.kickoff == first),
        "later": tuple(p.name for p in future if p.kickoff != first),
        "live": tuple(p.name for p in players if p.starter and p.state == "live"),
        "net_to_tie": margin,
        "opponent_done": complete and not unknown and not remaining_opponent,
        "partial": not complete or unknown or margin is None,
    }


def stamp(day, hour):
    return datetime(2026, 12, day, hour, tzinfo=timezone.utc)


class SweatCheckTests(unittest.TestCase):
    now = stamp(11, 19)
    early = stamp(13, 18)
    late = stamp(13, 21)
    monday = stamp(15, 1)  # Monday in the local U.S. time zone.

    def test_single_kicker_uses_fractional_threshold(self):
        k = Player("user", "K", True, stamp(12, 21), "scheduled")
        result = briefing(self.now, "89.75", "100", [k])
        self.assertEqual(result["net_to_tie"], Decimal("10.25"))
        self.assertTrue(result["opponent_done"])
        self.assertGreater(3 * 3 + 2, result["net_to_tie"])

    def test_shared_window_dedupes_and_retains_later_player(self):
        a = Player("user", "WR", True, self.early, "scheduled")
        b = Player("opponent", "RB", True, self.early, "scheduled")
        c = Player("opponent", "TE", True, self.late, "scheduled")
        result = briefing(self.now, "90", "100", [a, b, c])
        self.assertEqual(result["in_window"], ("WR", "RB"))
        self.assertEqual(result["later"], ("TE",))
        self.assertFalse(result["opponent_done"])

    def test_live_points_are_not_added_twice(self):
        p = Player("opponent", "QB", True, stamp(11, 18), "live")
        result = briefing(self.now, "90", "102", [p])
        self.assertEqual(result["net_to_tie"], Decimal("12"))
        self.assertIsNone(result["window"])
        self.assertEqual(result["live"], ("QB",))
        self.assertFalse(result["opponent_done"])

    def test_flex_reorders_and_bench_does_not_count(self):
        moved = Player("user", "WR", True, self.monday, "scheduled")
        other = Player("opponent", "RB", True, self.late, "scheduled")
        bench = Player("user", "Bench", False, self.early, "scheduled")
        result = briefing(self.now, "90", "100", [moved, other, bench])
        self.assertEqual(result["in_window"], ("RB",))
        self.assertEqual(result["later"], ("WR",))

    def test_unknown_is_not_zero_or_done(self):
        p = Player("opponent", "Unknown", True, None, "unknown")
        result = briefing(self.now, "90", None, [p], complete=False)
        self.assertIsNone(result["window"])
        self.assertIsNone(result["net_to_tie"])
        self.assertTrue(result["partial"])
        self.assertFalse(result["opponent_done"])

    def test_stale_scheduled_window_is_unknown(self):
        p = Player("opponent", "WR", True, self.now, "scheduled")
        result = briefing(self.now, "90", "100", [p])
        self.assertIsNone(result["window"])
        self.assertTrue(result["partial"])
        self.assertFalse(result["opponent_done"])

    def test_confirmed_final_short_circuits(self):
        self.assertEqual(briefing(self.now, "90", "100", [], final=True),
                         {"final": True})


if __name__ == "__main__":
    unittest.main(verbosity=2)
