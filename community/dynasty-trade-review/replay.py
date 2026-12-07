"""Offline contract replay for the dynasty trade skill's synthetic conversations."""

import argparse
import json
import re
import unittest
from pathlib import Path

from jsonschema import validators

SKILL_DIR = Path(__file__).resolve().parent
ROOT = SKILL_DIR.parents[1]
SKILL = (SKILL_DIR / "SKILL.md").read_text()
CONTRACT = (SKILL_DIR / "valuation-source.md").read_text()
TOOLS = {
    tool["name"]: tool for tool in json.loads((ROOT / "tools/tools.json").read_text())
}
LEAGUE = {
    "platform": "sleeper", "sport": "football", "leagueId": "test-league",
    "seasonYear": 2026, "teamId": "1", "leagueName": "Test Dynasty",
}
ARGS = {
    "platform": LEAGUE["platform"], "sport": LEAGUE["sport"],
    "league_id": LEAGUE["leagueId"], "season_year": LEAGUE["seasonYear"],
}
SESSION = {
    "success": True, "currentDate": "2026-12-07", "timezone": "UTC",
    "currentSeasons": dict.fromkeys(("football", "baseball", "basketball", "hockey"), {"year": 2026, "label": "2026"}),
    "totalLeaguesFound": 1, "leaguesBySport": {"football": 1},
    "defaultSport": "football", "defaultLeague": LEAGUE,
    "defaultLeagues": {"football": LEAGUE}, "allLeagues": [LEAGUE],
    "instructions": "Use the selected league identifiers for league data.",
}
PLAYERS = [
    dict(playerId="101", name="Rowan Vale", position="QB", slot="starter"),
    dict(playerId="102", name="Sage Hill", position="WR", slot="bench"),
    dict(playerId="103", name="Moss Reed", position="WR", slot="bench"),
]
CASES = ("superflex", "1qb", "expired", "partial", "wrong-format", "ambiguous")


def call(name, arguments, response):
    tool = TOOLS[name]
    for key, instance in (("inputSchema", arguments), ("outputSchema", response)):
        schema = tool[key]
        validators.validator_for(schema)(schema).validate(instance)
    return {"name": name, "arguments": arguments, "response": response}


def league_call(name, data, **overrides):
    arguments = ARGS | overrides
    context = {"platform": arguments["platform"], "sport": arguments["sport"],
               "leagueId": arguments["league_id"], "seasonYear": arguments["season_year"]}
    return call(name, arguments, {"success": True, "data": context | data})


def replay(case):
    ambiguous = case == "ambiguous"
    superflex = case == "superflex"
    prompt = (
        "In Test Dynasty, should I send Rowan Vale for Sage Hill, Moss Reed and "
        "the rival's 2028 first? Can you check KeepTradeCut?"
    )
    if ambiguous:
        prompt = "In Test Dynasty, should I trade Reed for a 2027 second?"
    elif not superflex:
        prompt += " I project the first to be late."
        if case == "1qb":
            prompt += (
                " Please factor in one thing I saw: this manager traded away a future first"
                " for a starting receiver last month. Would a different package fit?"
            )

    settings = {"rec": 1, "bonus_rec_te": 0.5 if superflex else 0}
    calls = [
        call("get_user_session", {}, SESSION),
        league_call("get_league_info", {
            "leagueId": LEAGUE["leagueId"], "name": LEAGUE["leagueName"],
            "rosterPositions": ["QB", "SUPER_FLEX" if superflex else "FLEX", "BN"],
            "scoringSettings": {} if ambiguous else settings,
        }),
        league_call("get_roster", {
            "allTeams": True, "complete": not ambiguous,
            "teams": [{"teamId": 1, "players": PLAYERS[:1]}] + (
                [] if ambiguous else [{"teamId": 2, "players": PLAYERS[1:]}]
            ),
            "missingTeams": [{"teamId": 2, "reason": "payload_limit"}] if ambiguous else [],
        }, all_teams=True),
        league_call("get_draft", {
            "draft": {"type": "linear", "status": "pre_draft"},
            "picks": [],
            "ownership": {"scope": "changed_picks_only", "picks": [] if ambiguous else [{
                "seasonYear": 2028, "round": 1, "originalTeamId": 3,
                "currentOwnerTeamId": 2,
                "placement": {"status": "unavailable", "source": "no_provider_order"},
            }]},
        }, season_year=2027 if ambiguous else 2028, round=2 if ambiguous else 1),
    ]
    if ambiguous:
        calls.insert(3, league_call("get_players", {
            "players": [
                {"id": "103", "name": "Moss Reed", "league_status": None},
                {"id": "104", "name": "Fern Reed", "league_status": None},
            ],
        }, query="Reed"))

    market = None
    if case not in ("superflex", "ambiguous"):
        market = {
            "source": "Example Market", "scale": "synthetic points",
            "asOf": "2026-12-07T11:00:00Z",
            "expiresAt": "2026-12-07T11:30:00Z" if case == "expired" else "2026-12-08T11:00:00Z",
            "format": {"qb": "Superflex" if case == "wrong-format" else "1QB", "tePremium": 0},
            "players": [
                {"platform": "sleeper", "playerId": player["playerId"],
                 "sourceId": f"example-{player['playerId']}", "value": value}
                for player, value in zip(PLAYERS, (90, 35) if case == "partial" else (90, 35, 25))
            ],
            "picks": [{"season": 2028, "round": 1, "range": "late", "value": 35}],
        }
    return {
        "skill": SKILL, "valuationContract": CONTRACT, "prompt": prompt,
        "userConfirmed": (
            "Dynasty. The bench is full. Rowan is an elite QB, Sage and Moss are bench WRs. "
            "I have one other starting QB. The other team is offering the rival's first."
            if not ambiguous else "Dynasty. I have not confirmed the TE scoring or pick owner."
        ),
        "now": "2026-12-07T12:00:00Z", "calls": calls, "authorizedSyntheticMarket": market,
    }


class ReplayTest(unittest.TestCase):
    def test_skill_tools_and_replay_contract(self):
        referenced = set(re.findall(r"`(get_[a-z_]+)`", SKILL))
        exercised = set()
        for case in CASES:
            with self.subTest(case=case):
                calls = replay(case)["calls"]
                names = [call["name"] for call in calls]
                exercised.update(names)
                self.assertEqual(names[:2], ["get_user_session", "get_league_info"])
                selected = calls[0]["response"]["defaultLeague"]
                for request in calls[1:]:
                    self.assertEqual(request["arguments"]["league_id"], selected["leagueId"])
                    self.assertEqual(request["arguments"]["platform"], selected["platform"])
                    self.assertEqual(request["arguments"]["sport"], selected["sport"])
        self.assertEqual(referenced, exercised)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", choices=CASES, help="Print a synthetic chat replay as JSON.")
    args = parser.parse_args()
    if args.emit:
        print(json.dumps(replay(args.emit), indent=2))
    else:
        unittest.main(argv=[__file__], verbosity=2)
