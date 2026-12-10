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


def provider_brief(now, platform, matchup, home_players, away_players, *,
                   matchup_week, roster_weeks, lineup_complete=(True, True)):
    """Fixture adapter for score selection and aligned starter evidence."""
    home, away = matchup.get("home"), matchup.get("away")
    if not home or not away:
        return {"matchup_unverified": True}
    score = "currentPoints" if platform == "espn" else "points"
    home_week, away_week = roster_weeks
    final = matchup.get("status") == "final"
    players = (home_players if home_week == matchup_week else []) + (
        away_players if away_week == matchup_week else [])
    return briefing(
        now, home.get(score), away.get(score), players, final=final,
        complete=all(lineup_complete) and home_week == away_week == matchup_week,
    )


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

    def test_espn_prefers_current_over_zero_final_totals(self):
        fixture = {"home": {"currentPoints": "90", "totalPoints": 0},
                   "away": {"currentPoints": "100", "totalPoints": 0}}
        result = provider_brief(self.now, "espn", fixture, [], [],
                                matchup_week=14, roster_weeks=(14, 14))
        self.assertEqual(result["net_to_tie"], Decimal("10"))

    def test_yahoo_actuals_and_selected_starters(self):
        fixture = {"home": {"points": "92.5", "projectedPoints": 130},
                   "away": {"points": "100", "liveProjectedPoints": 118}}
        bench = Player("user", "Bench eligible at FLEX", False, self.early, "scheduled")
        starter = Player("opponent", "RB", True, self.late, "scheduled")
        result = provider_brief(self.now, "yahoo", fixture, [bench], [starter],
                                matchup_week=14, roster_weeks=(14, 14))
        self.assertEqual(result["net_to_tie"], Decimal("7.5"))
        self.assertEqual(result["in_window"], ("RB",))

    def test_yahoo_missing_score_is_not_replaced_by_projection(self):
        fixture = {"home": {"points": 0}, "away": {"projectedPoints": 99}}
        result = provider_brief(self.now, "yahoo", fixture, [], [],
                                matchup_week=14, roster_weeks=(14, 14),
                                lineup_complete=(True, False))
        self.assertIsNone(result["net_to_tie"])
        self.assertTrue(result["partial"])
        self.assertFalse(result["opponent_done"])

    def test_sleeper_in_progress_week_precedes_real_kickoff(self):
        fixture = {"status": "in_progress", "home": {"points": 0}, "away": {"points": 0}}
        starter = Player("user", "K", True, self.monday, "scheduled")
        result = provider_brief(self.now, "sleeper", fixture, [starter], [],
                                matchup_week=14, roster_weeks=(14, 14))
        self.assertEqual(result["net_to_tie"], Decimal("0"))
        self.assertEqual(result["in_window"], ("K",))
        self.assertEqual(result["live"], ())

    def test_sleeper_unpaired_and_week_rollover_stay_partial(self):
        unpaired = {"home": {"points": 0}, "away": None}
        self.assertEqual(provider_brief(self.now, "sleeper", unpaired, [], [],
                                        matchup_week=15, roster_weeks=(14, 14)),
                         {"matchup_unverified": True})
        paired = {"home": {"points": 0}, "away": {"points": 0}}
        stale = Player("opponent", "Old starter", True, self.early, "scheduled")
        result = provider_brief(self.now, "sleeper", paired, [], [stale],
                                matchup_week=15, roster_weeks=(15, 14))
        self.assertIsNone(result["window"])
        self.assertTrue(result["partial"])
        self.assertFalse(result["opponent_done"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
