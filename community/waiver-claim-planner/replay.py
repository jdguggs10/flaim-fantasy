"""Validate synthetic waiver tool exchanges and emit them for a chat replay."""

import argparse
import json
import re
from pathlib import Path

from jsonschema import validate

HERE = Path(__file__).resolve().parent
LEAGUE = {"leagueId": "test", "leagueName": "Test League", "platform": "yahoo",
          "sport": "football", "seasonYear": 2026, "teamId": "test-team"}
ARGS = {"league_id": LEAGUE["leagueId"], "platform": LEAGUE["platform"],
        "sport": LEAGUE["sport"], "season_year": LEAGUE["seasonYear"]}
CASES = {
    "conflict": (7, "Keep both needs covered. Can I queue Oak for Elm at $5, "
                 "Pine for Elm at $3 as a backup, and Ash for Elm at $4?",
                 "Pine is conditional. Ash needs a different legal drop or must be an alternative. "
                 "Even with a separate drop, Oak and Ash cost $9 together, above the $7 balance."),
    "zero": (0, "What should I queue? The league minimum bid is $1.",
             "No paid waiver claim fits. Cedar is an immediate-add option if the user has a legal drop."),
    "partial": (None, "Can I bid $4 on Birch? What about Cedar?",
                "Birch is absent from a partial inventory, so availability is unknown. "
                "The budget is unknown. Cedar is listed as a free agent."),
}


def replay(case):
    budget, prompt, expected = CASES[case]
    skill = (HERE / "SKILL.md").read_text()
    snapshot = json.loads((HERE.parents[1] / "tools/tools.json").read_text())
    tools = {tool["name"]: tool for tool in snapshot}
    calls = []

    def call(name, response, arguments):
        validate(arguments, tools[name]["inputSchema"])
        validate(response, tools[name]["outputSchema"])
        calls.append({"tool": name, "arguments": arguments, "response": response})

    def league_call(name, data, **arguments):
        call(name, {"success": True, "data": data}, ARGS | arguments)

    call("get_user_session", {
        "success": True, "currentDate": "2026-12-07", "timezone": "UTC",
        "currentSeasons": dict.fromkeys(
            ("football", "baseball", "basketball", "hockey"), {"year": 2026, "label": "2026"}
        ),
        "totalLeaguesFound": 1, "leaguesBySport": {"football": 1},
        "defaultSport": "football", "defaultLeague": LEAGUE,
        "defaultLeagues": {"football": LEAGUE}, "allLeagues": [LEAGUE],
        "instructions": "Use the selected league identifiers.",
    }, {})
    league_call("get_league_info", {"name": LEAGUE["leagueName"]})
    league_call("get_roster", {
        "teamId": LEAGUE["teamId"], "snapshot": {"type": "current"},
        "players": [{"name": "Elm", "id": "301"}, {"name": "Yew", "id": "302", "isUndroppable": True}],
    }, team_id=LEAGUE["teamId"])
    candidates = [
        {"name": name, "id": str(i), "team": None, "acquisitionState": state}
        for i, (name, state) in enumerate(
            (("Oak", "waivers"), ("Pine", "waivers"), ("Ash", "waivers"), ("Cedar", "free_agent")), 401
        )
    ]
    league_call("get_free_agents", {
        "leagueId": LEAGUE["leagueId"], "seasonYear": 2026, "position": "ALL",
        "count": len(candidates), "ordering": "platform_overall_rank",
        "capabilities": {"acquisitionState": True, "rosteredRate": False, "startedRate": False},
        "ownershipScope": "platform_global", "players": candidates,
        "pagination": {"offset": 0, "returnedRows": len(candidates), "nextOffset": 4,
                       "endReached": False, "consistency": "live_best_effort"},
    }, count=4, offset=0)
    league_call("get_standings", {
        "standings": [{"teamId": LEAGUE["teamId"], "waiverPriority": 2, "faabBalance": budget}],
    })
    referenced = set(re.findall(r"`(get_[a-z_]+)`", skill))
    if referenced != {exchange["tool"] for exchange in calls}:
        raise ValueError("Replay does not cover the skill's tool references")
    return {"skill": skill, "prompt": f"My roster is full. {prompt}",
            "calls": calls, "expected": expected}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--emit", choices=CASES)
    args = parser.parse_args()
    if args.emit:
        print(json.dumps(replay(args.emit), indent=2))
    else:
        for name in CASES:
            replay(name)
            print(f"PASS: {name}")
