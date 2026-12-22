#!/usr/bin/env python3
"""Offline reference for Roster Health Check selection, normalization, and evidence rules."""
from __future__ import annotations

import json
import os
import re
import unittest
from datetime import date
from typing import Any


SUPPORTED = {
    "espn": {"football", "baseball", "basketball", "hockey"},
    "yahoo": {"football", "baseball", "basketball", "hockey"},
    "sleeper": {"football", "basketball"},
}
PROVIDER_NAMES = {"espn": "ESPN", "yahoo": "Yahoo", "sleeper": "Sleeper"}
INACTIVE_SLOTS = {
    "bn", "bench", "be", "ir", "il", "ir+", "il+", "reserve",
    "injured_reserve", "injured-reserve", "injuredreserve", "taxi", "na", "n/a",
}
ACTIVE_SLOTS = {
    "starters", "starter", "active",
    "qb", "rb", "wr", "te", "flex", "op", "superflex",
    "w/r", "w/t", "w/r/t", "q/w/r/t", "rb/wr", "wr/te", "rb/wr/te",
    "d/st", "dst", "def", "k", "p", "hc",
    "util", "utility", "u",
    "c", "1b", "2b", "3b", "ss", "of", "lf", "cf", "rf", "dh", "ci", "mi", "if",
    "sp", "rp", "g", "f", "pg", "sg", "sf", "pf",
    "lw", "rw", "w", "d",
    "dl", "de", "dt", "lb", "db", "cb", "s", "edr", "dp",
}
RISK_TRANSLATIONS = {
    "questionable": "Questionable",
    "doubtful": "Doubtful",
    "out": "Out",
    "ir": "injured reserve",
    "injured reserve": "injured reserve",
    "pup": "physically unable to perform",
    "sus": "suspended",
    "suspended": "suspended",
    "gtd": "game-time decision",
    "dtd": "day-to-day",
}
MAX_EVIDENCE_AGE_DAYS = 2
RISK_TEXT = re.compile(
    r"\b(out|doubtful|questionable|injured|injury|ir|pup|suspended|suspension|"
    r"unavailable|day-to-day|game-time|dtd|gtd|ruled out)\b",
    re.IGNORECASE,
)
CLEAR_TEXT = re.compile(r"\b(active|cleared|available|expected to play|no designation)\b", re.IGNORECASE)


class Player:
    def __init__(self, raw: dict[str, Any], *, platform: str, forced_slot: str | None,
                 status_field: str, statuses_available: bool):
        self.player_id = str(raw.get("playerId", ""))
        self.name = raw.get("name") or "Unnamed player"
        self.position = raw.get("position")
        self.is_editable = raw.get("isEditable") if platform == "yahoo" else None
        slot = forced_slot if forced_slot is not None else (raw.get("lineupSlot") or raw.get("slot"))
        self.slot_raw = str(slot).strip() if slot is not None and str(slot).strip() else None
        self.active = classify_slot(self.slot_raw)
        present = status_field in raw
        raw_status = raw.get(status_field)
        self.provider_status_raw = raw_status
        self.status_state, self.status_label = normalize_status(
            raw_status, present=present, platform=platform,
            statuses_available=statuses_available,
        )


def classify_slot(slot: str | None) -> bool | None:
    """True for a recognized active slot, False for inactive, None if unreported/unknown."""
    if slot is None:
        return None
    norm = re.sub(r"\s+", "", str(slot).strip().lower())
    if not norm:
        return None
    if norm in INACTIVE_SLOTS:
        return False
    if norm in ACTIVE_SLOTS:
        return True
    return None


def normalize_status(raw: Any, *, present: bool, platform: str,
                     statuses_available: bool) -> tuple[str, str]:
    if not present:
        if not statuses_available:
            return "unknown", "injury status unavailable in this roster snapshot"
        if platform == "sleeper":
            return "none", "no provider designation"
        return "unknown", "provider availability field missing (unknown, not healthy)"
    if raw is None:
        if not statuses_available:
            return "unknown", "injury status unavailable in this roster snapshot"
        return "unknown", "status unknown (null, not healthy)"
    text = str(raw).strip()
    if not text:
        return "unknown", "status unknown (empty, not healthy)"
    key = text.lower()
    if key == "active":
        return "none", "Active"
    if key in RISK_TRANSLATIONS:
        return "risk", RISK_TRANSLATIONS[key]
    return "risk", f"{text} (provider code; meaning unverified)"


def select_league(session: dict[str, Any] | None, *, requested: Any = None,
                  sport: str | None = None) -> dict[str, Any]:
    if not isinstance(session, dict) or not session.get("success"):
        return {"error": "session_unavailable"}
    leagues = [x for x in session.get("allLeagues") or [] if isinstance(x, dict)]
    chosen = None
    if requested is not None:
        if isinstance(requested, dict):
            req_name = requested.get("leagueName")
            req_id = requested.get("leagueId")
            req_sport = requested.get("sport")
            matches = [
                x for x in leagues
                if (req_id is not None and x.get("leagueId") == req_id)
                or (req_name is not None and str(x.get("leagueName", "")).casefold() == str(req_name).casefold()
                    and (req_sport is None or x.get("sport") == req_sport))
            ]
        else:
            matches = [x for x in leagues if str(x.get("leagueName", "")).casefold() == str(requested).casefold()]
        unique = []
        for item in matches:
            if all(item.get("leagueId") != seen.get("leagueId") for seen in unique):
                unique.append(item)
        if not unique:
            return {"error": "league_not_found"}
        if len(unique) > 1:
            return {"error": "ambiguous_league"}
        chosen = unique[0]
    elif sport is not None:
        defaults = session.get("defaultLeagues") or {}
        if isinstance(defaults.get(sport), dict):
            chosen = defaults[sport]
        else:
            matches = [x for x in leagues if x.get("sport") == sport]
            if len(matches) > 1:
                return {"error": "ambiguous_league"}
            if not matches:
                return {"error": "league_not_found"}
            chosen = matches[0]
    elif isinstance(session.get("defaultLeague"), dict):
        chosen = session["defaultLeague"]
    else:
        matches = leagues
        if len(matches) > 1:
            return {"error": "ambiguous_league"}
        if not matches:
            return {"error": "league_not_found"}
        chosen = matches[0]

    platform = chosen.get("platform")
    chosen_sport = chosen.get("sport")
    if platform not in SUPPORTED or chosen_sport not in SUPPORTED[platform]:
        return {"error": "unsupported_provider_sport"}
    team_id = chosen.get("teamId")
    if team_id is None or str(team_id).strip() == "":
        return {"error": "team_identity_unavailable"}
    if chosen.get("leagueId") is None or chosen.get("seasonYear") is None:
        return {"error": "league_identity_unavailable"}
    return {
        "platform": platform,
        "sport": chosen_sport,
        "league_id": str(chosen["leagueId"]),
        "season_year": chosen["seasonYear"],
        "team_id": str(team_id),
        "league_name": chosen.get("leagueName") or "Selected league",
        "team_name": chosen.get("teamName") or "Your team",
    }


def roster_call_args(selection: dict[str, Any]) -> dict[str, Any]:
    return {
        "platform": selection["platform"],
        "sport": selection["sport"],
        "league_id": selection["league_id"],
        "season_year": selection["season_year"],
        "team_id": selection["team_id"],
    }


def _canonical_provider_id(value: Any, *, allow_number: bool, allow_string: bool = True) -> str | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        if not allow_string:
            return None
        text = value.strip()
        return text or None
    if allow_number and isinstance(value, (int, float)):
        if isinstance(value, float):
            if not value.is_integer():
                return None
            value = int(value)
        return str(value)
    return None


def roster_identity_verified(platform: str, data: dict[str, Any], team_id: str) -> bool:
    selected = str(team_id).strip()
    if not selected:
        return False
    if platform == "espn":
        candidate = _canonical_provider_id(data.get("teamId"), allow_number=True)
        return candidate is not None and candidate == selected
    if platform == "yahoo":
        candidates: list[str] = []
        if "teamId" in data:
            candidate = _canonical_provider_id(data.get("teamId"), allow_number=True)
            if candidate is None:
                return False
            candidates.append(candidate)
        if "teamKey" in data:
            candidate = _canonical_provider_id(data.get("teamKey"), allow_number=False)
            if candidate is None:
                return False
            candidates.append(candidate)
        return bool(candidates) and selected in candidates
    if platform == "sleeper":
        candidate = _canonical_provider_id(data.get("rosterId"), allow_number=True, allow_string=False)
        return candidate is not None and candidate == selected
    return False


def normalize_roster(response: Any, *, platform: str, team_id: str) -> dict[str, Any]:
    if not isinstance(response, dict) or not response.get("success") or not isinstance(response.get("data"), dict):
        return {"error": "roster_unavailable", "players": [], "statuses_available": True,
                "warnings": [], "limitations": [], "partial": False}
    data = response["data"]
    if not roster_identity_verified(platform, data, team_id):
        return {"error": "team_identity_mismatch", "players": [], "statuses_available": True,
                "warnings": [], "limitations": [], "partial": False}
    snapshot = data.get("snapshot")
    if not isinstance(snapshot, dict) or snapshot.get("type") != "current":
        return {"error": "roster_not_current", "players": [], "statuses_available": True,
                "warnings": [], "limitations": [], "partial": False}
    limitations = data.get("limitations") if isinstance(data.get("limitations"), dict) else {}
    statuses_available = limitations.get("playerStatusAvailable") is not False
    limitation_flags = sorted(str(key) for key, value in limitations.items() if value is False)
    warnings: list[str] = []
    if isinstance(data.get("warning"), str) and data["warning"].strip():
        warnings.append(data["warning"].strip())
    raw_warnings = data.get("warnings")
    if isinstance(raw_warnings, list):
        for item in raw_warnings:
            if isinstance(item, str) and item.strip():
                warnings.append(item.strip())
    elif isinstance(raw_warnings, str) and raw_warnings.strip():
        warnings.append(raw_warnings.strip())
    players: list[Player] = []
    if platform == "espn":
        for raw in data.get("roster") or []:
            if isinstance(raw, dict):
                players.append(Player(raw, platform=platform, forced_slot=None,
                                      status_field="injuryStatus", statuses_available=statuses_available))
    elif platform == "yahoo":
        for raw in data.get("players") or []:
            if isinstance(raw, dict):
                players.append(Player(raw, platform=platform, forced_slot=None,
                                      status_field="status", statuses_available=statuses_available))
    elif platform == "sleeper":
        for group in ("starters", "bench", "reserve", "taxi"):
            for raw in data.get(group) or []:
                if isinstance(raw, dict):
                    players.append(Player(raw, platform=platform, forced_slot=group,
                                          status_field="injuryStatus", statuses_available=statuses_available))
    else:
        return {"error": "unsupported_provider_sport", "players": [], "statuses_available": True,
                "warnings": [], "limitations": [], "partial": False}
    return {
        "error": None,
        "players": players,
        "statuses_available": statuses_available,
        "warnings": warnings,
        "limitations": limitation_flags,
        "partial": bool(warnings) or bool(limitation_flags) or not statuses_available,
    }


def current_evidence(records: list[dict[str, Any]], player_id: str, kind: str,
                     current_date: str, web_available: bool) -> dict[str, Any] | None:
    if not web_available:
        return None
    today = date.fromisoformat(current_date)
    qualifying = []
    for record in records:
        if record.get("playerId") != player_id or record.get("kind") != kind:
            continue
        if record.get("sourceType") not in ("team", "league"):
            continue
        published = record.get("published")
        if not published or not record.get("url") or not record.get("value"):
            continue
        try:
            pub_date = date.fromisoformat(str(published))
        except ValueError:
            continue
        age = (today - pub_date).days
        if age < 0 or age > MAX_EVIDENCE_AGE_DAYS:
            continue
        qualifying.append((pub_date, record))
    if not qualifying:
        return None
    qualifying.sort(key=lambda pair: pair[0], reverse=True)
    return qualifying[0][1]


def evidence_indicates_risk(value: str) -> bool:
    if CLEAR_TEXT.search(value) and not RISK_TEXT.search(value):
        return False
    return bool(RISK_TEXT.search(value))


def evidence_risk_state(value: str) -> bool:
    return evidence_indicates_risk(value)


def build_brief(session: dict[str, Any] | None, roster_response: Any, *, requested: Any = None,
                sport: str | None = None, evidence: list[dict[str, Any]] | None = None,
                web_available: bool = True) -> dict[str, Any]:
    evidence = list(evidence or [])
    selection = select_league(session, requested=requested, sport=sport)
    if "error" in selection:
        result = {"status": selection["error"], "selection": None, "tool_calls": [],
                  "items": [], "notes": [selection["error"]], "rendered": ""}
        result["rendered"] = render_error(result["status"])
        return result

    calls = [{"name": "get_roster", "arguments": roster_call_args(selection)}]
    normalized = normalize_roster(roster_response, platform=selection["platform"], team_id=selection["team_id"])
    if normalized["error"]:
        error = normalized["error"]
        result = {"status": error, "selection": selection, "tool_calls": calls,
                  "items": [], "notes": [error], "rendered": ""}
        result["rendered"] = render_error(error, selection)
        return result

    current_date = str(session.get("currentDate") or "")
    provider = PROVIDER_NAMES[selection["platform"]]
    notes: list[str] = []
    if normalized["warnings"] or normalized.get("limitations"):
        notes.append("partial_provider_coverage")
    if not web_available:
        notes.append("web_unavailable")
    if not normalized["statuses_available"]:
        notes.append("provider_statuses_unavailable")
    if not normalized["players"]:
        notes.append("empty_roster")
    items: list[dict[str, Any]] = []

    for player in normalized["players"]:
        if player.active is False:
            continue
        if not normalized["statuses_available"] and player.status_state == "unknown":
            continue  # Report withheld statuses once, not as per-player noise.
        ev_status = current_evidence(evidence, player.player_id, "status", current_date, web_available)
        ev_timeline = current_evidence(evidence, player.player_id, "timeline", current_date, web_available)
        ev_lock = current_evidence(evidence, player.player_id, "slot_lock", current_date, web_available)
        verified_risk = bool(ev_status and evidence_risk_state(str(ev_status["value"])))
        flagged = (
            player.status_state in ("risk", "unknown")
            or verified_risk
        )
        if not flagged:
            continue
        if player.slot_raw is None:
            slot_label = "assigned slot unconfirmed"
        elif player.active is None:
            slot_label = f"{player.slot_raw} (unrecognized slot label)"
        else:
            slot_label = player.slot_raw
        if player.status_state == "risk":
            provider_label = player.status_label
        elif player.status_state == "unknown":
            provider_label = player.status_label
        else:
            provider_label = "no provider designation"
        if ev_status:
            source = ev_status.get("source") or ("team report" if ev_status["sourceType"] == "team" else "league report")
            current_status = f"{ev_status['value']} ({source}, {ev_status['published']})"
            provider_is_risk = player.status_state == "risk"
            if ((provider_is_risk and str(ev_status["value"]).casefold() != player.status_label.casefold())
                    or (player.status_state == "none" and verified_risk)
                    or player.status_state == "unknown"):
                notes.append("provider_current_evidence_differ")
        else:
            current_status = None
        if ev_timeline:
            t_source = ev_timeline.get("source") or ("team report" if ev_timeline["sourceType"] == "team" else "league report")
            timeline = f"{ev_timeline['value']} ({t_source}, {ev_timeline['published']})"
            timeline_url = ev_timeline.get("url")
            timeline_date = ev_timeline.get("published")
        else:
            timeline = "No verified return timeline"
            timeline_url = None
            timeline_date = None
        lock_verified = bool(ev_lock)
        if ev_lock:
            lock_source = ev_lock.get("source") or "primary source"
            lock_value = f"{ev_lock['value']} ({lock_source}, {ev_lock['published']})"
        else:
            lock_value = "Slot lock status not verified"
        if ev_lock:
            action = f"Slot is locked per {lock_source} ({ev_lock['published']}); verify on {provider}."
        elif ev_status and verified_risk:
            action = (f"Use the dated {source} status ({ev_status['published']}) and set your lineup "
                      f"yourself on {provider}; no change is made automatically.")
        elif ev_status and not verified_risk:
            action = (f"Official source says {ev_status['value']}; confirm in {provider} yourself "
                      f"before lineup lock; no change is made automatically.")
        elif player.status_state == "unknown":
            action = (f"Check the official team/league report for availability, then set your "
                      f"lineup yourself on {provider}.")
        elif not web_available:
            action = (f"Current web verification is unavailable; confirm with the official team/league "
                      f"report before setting your lineup yourself on {provider}.")
        else:
            action = (f"Confirm with the official team/league report before setting your lineup "
                      f"yourself on {provider}; no change is made automatically.")
        items.append({
            "player": player.name,
            "slot": slot_label,
            "provider_status": provider_label,
            "current_status": current_status,
            "evidence_url": ev_status.get("url") if ev_status else None,
            "evidence_source": ev_status.get("source") if ev_status else None,
            "evidence_date": ev_status.get("published") if ev_status else None,
            "timeline": timeline,
            "timeline_url": timeline_url,
            "timeline_date": timeline_date,
            "slot_lock_verified": lock_verified,
            "slot_lock": lock_value,
            "slot_lock_source": ev_lock.get("source") if ev_lock else None,
            "slot_lock_date": ev_lock.get("published") if ev_lock else None,
            "slot_lock_url": ev_lock.get("url") if ev_lock else None,
            "action": action,
        })

    result = {
        "status": "ok",
        "selection": selection,
        "tool_calls": calls,
        "items": items,
        "notes": notes,
        "statuses_available": normalized["statuses_available"],
        "warnings": normalized["warnings"],
        "limitations": normalized.get("limitations", []),
        "web_available": web_available,
    }
    result["rendered"] = render_brief(result, session)
    return result


def render_error(status: str, selection: dict[str, Any] | None = None) -> str:
    messages = {
        "session_unavailable": "No usable Flaim session is available; could not select your league.",
        "league_not_found": "That league was not found in your connected leagues.",
        "ambiguous_league": "More than one league fits; ask which league by name.",
        "unsupported_provider_sport": (
            "Roster Health Check covers ESPN and Yahoo football, baseball, basketball, and hockey, "
            "plus Sleeper football and basketball; this provider/sport pair is not supported."
        ),
        "team_identity_unavailable": "Your team could not be identified in the selected league; select your team in Flaim and try again.",
        "league_identity_unavailable": "The selected league is missing a usable season or identity in your Flaim session.",
        "roster_unavailable": "Roster data is unavailable; no injury or lineup conclusions are given.",
        "team_identity_mismatch": "The returned roster team identity was missing or did not match your selected team; no brief is given.",
        "roster_not_current": "The roster response was not a current snapshot; no brief is given.",
    }
    text = messages.get(status, "The roster brief is unavailable.")
    if selection and status in ("roster_unavailable", "team_identity_mismatch", "roster_not_current"):
        provider = PROVIDER_NAMES.get(selection["platform"], selection["platform"])
        text = text.replace("Roster data", f"{provider} roster data")
    return text


def render_brief(result: dict[str, Any], session: dict[str, Any] | None) -> str:
    selection = result["selection"]
    provider = PROVIDER_NAMES[selection["platform"]]
    date_text = (session or {}).get("currentDate") or "date unknown"
    lines = [
        f"{selection['league_name']} — {selection['team_name']} ({provider} {selection['sport']}), "
        f"roster snapshot {date_text}; web verification "
        f"{'available' if result['web_available'] else 'unavailable'}."
    ]
    if "partial_provider_coverage" in result["notes"]:
        lines.append("Provider reported a warning or partial coverage; missing information is unknown.")
    if "empty_roster" in result["notes"] and not result["items"] and result["statuses_available"]:
        lines.append("No player entries were returned; roster coverage is unverified.")
        return "\n".join(lines)
    if result["items"]:
        for item in result["items"]:
            line = f"- {item['player']} ({item['slot']}): provider says {item['provider_status']}"
            if item["current_status"]:
                line += f"; current evidence: {item['current_status']}"
                if item["evidence_url"]:
                    line += f" [{item['evidence_url']}]"
            line += f". Return timeline: {item['timeline']}"
            if item["timeline_url"]:
                line += f" [{item['timeline_url']}]"
            if item["slot_lock_verified"]:
                line += f". Slot locked per {item['slot_lock_source']} ({item['slot_lock_date']})"
                if item["slot_lock_url"]:
                    line += f" [{item['slot_lock_url']}]"
            line += f". Action: {item['action']}"
            lines.append(line)
        if "provider_statuses_unavailable" in result["notes"]:
            lines.append(
                f"Provider withheld injury statuses for this roster; active-slot statuses are unknown, "
                f"not healthy. Action: check the official team/league report before setting your lineup "
                f"yourself on {provider}."
            )
    elif not result["statuses_available"]:
        lines.append(
            f"Provider withheld injury statuses for this roster; active-slot statuses are unknown, not healthy. "
            f"Action: check the official team/league report before setting your lineup yourself on {provider}."
        )
    else:
        lines.append(
            "No current injury designations on active slots in this roster snapshot; "
            "absence of a designation is not proof of health."
        )
    if "web_unavailable" in result["notes"]:
        lines.append("Current web verification is unavailable; this is the provider snapshot only.")
    lines.append(f"Read-only snapshot; Flaim cannot change lineups or make transactions. Make any change yourself on {provider}.")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Synthetic fixtures and tests
# ---------------------------------------------------------------------------


def default_team_id(platform: str) -> str:
    return "7" if platform == "sleeper" else "team-secret-id"


def make_session(platform="sleeper", sport="football", *, league_id="league-secret-id",
                 team_id=None, season_year=2026, league_name="Synthetic League",
                 team_name="Synthetic Team", extra_leagues=None, default=True):
    if team_id is None:
        team_id = default_team_id(platform)
    entry = {
        "platform": platform, "sport": sport, "leagueId": league_id, "teamId": team_id,
        "seasonYear": season_year, "leagueName": league_name, "teamName": team_name,
    }
    other = {
        "platform": "espn", "sport": "football", "leagueId": "other-league-secret",
        "teamId": "other-team-secret", "seasonYear": season_year,
        "leagueName": "Other League", "teamName": "Other Team",
    }
    all_leagues = [dict(entry), dict(other)] + [dict(x) for x in (extra_leagues or [])]
    return {
        "success": True,
        "currentDate": "2026-12-22",
        "timezone": "America/New_York",
        "defaultLeague": dict(entry) if default else None,
        "defaultLeagues": {sport: dict(entry)} if default else {},
        "allLeagues": all_leagues,
    }


def espn_player(pid, name, slot, status=None, *, include_status=True, extra=None):
    item = {"playerId": pid, "name": name, "position": "RB", "lineupSlot": slot}
    if include_status:
        item["injuryStatus"] = status
    if extra:
        item.update(extra)
    return item


def yahoo_player(pid, name, slot, status=None, *, include_status=True, editable=None, extra=None):
    item = {"playerId": pid, "name": name, "position": "WR", "lineupSlot": slot}
    if include_status:
        item["status"] = status
    if editable is not None:
        item["isEditable"] = editable
    if extra:
        item.update(extra)
    return item


def sleeper_player(pid, name, status=None, *, include_status=False, position="RB"):
    item = {"playerId": pid, "name": name, "position": position}
    if include_status:
        item["injuryStatus"] = status
    return item


def roster_response(platform, players, *, team_id=None, success=True, warning=None,
                    singular_warning=None, limitations=None, statuses_available=True,
                    snapshot_type="current", data_override="__default__"):
    if data_override != "__default__":
        return {"success": success, "data": data_override}
    if team_id is None:
        team_id = default_team_id(platform)
    data: dict[str, Any] = {"teamName": "Synthetic Team"}
    if snapshot_type is not None:
        data["snapshot"] = {"type": snapshot_type}
    if platform == "espn":
        data["teamId"] = team_id
        data["roster"] = players
    elif platform == "yahoo":
        data["teamId"] = team_id
        data["teamKey"] = f"449.l.12345.t.{team_id}"
        data["players"] = players
    elif platform == "sleeper":
        roster_id = int(team_id) if isinstance(team_id, str) and team_id.isdigit() else team_id
        data["rosterId"] = roster_id
        data["starters"] = players.get("starters", [])
        data["bench"] = players.get("bench", [])
        data["reserve"] = players.get("reserve", [])
        data["taxi"] = players.get("taxi", [])
    if limitations is not None:
        data["limitations"] = dict(limitations)
    elif not statuses_available:
        data["limitations"] = {"playerStatusAvailable": False}
    if warning:
        data["warnings"] = [warning]
    if singular_warning:
        data["warning"] = singular_warning
    return {"success": success, "data": data}


def evidence_record(player_id, kind, value, *, source_type="team", published="2026-12-22",
                    source="Team injury report", url="https://team.example/report"):
    return {
        "playerId": player_id, "kind": kind, "value": value,
        "sourceType": source_type, "published": published, "source": source, "url": url,
    }


class RosterHealthCheckTests(unittest.TestCase):
    def test_session_defaults_choose_user_team_and_one_roster_call(self):
        session = make_session("sleeper", "football")
        response = roster_response("sleeper", {"starters": [sleeper_player("p-secret-1", "Healthy Starter")]})
        result = build_brief(session, response)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["selection"]["team_id"], "7")
        self.assertEqual(len(result["tool_calls"]), 1)
        args = result["tool_calls"][0]["arguments"]
        self.assertEqual(args["team_id"], "7")
        self.assertNotIn("all_teams", args)
        self.assertEqual(args["platform"], "sleeper")
        self.assertNotIn("league-secret-id", result["rendered"])
        self.assertNotIn("team-secret-id", result["rendered"])
        self.assertNotIn("p-secret-1", result["rendered"])

    def test_ambiguous_and_named_league_selection(self):
        entry_a = {
            "platform": "espn", "sport": "football", "leagueId": "a-id", "teamId": "a-team",
            "seasonYear": 2026, "leagueName": "Alpha League", "teamName": "Alpha Team",
        }
        entry_b = {
            "platform": "yahoo", "sport": "football", "leagueId": "b-id", "teamId": "b-team",
            "seasonYear": 2026, "leagueName": "Beta League", "teamName": "Beta Team",
        }
        session = {
            "success": True, "currentDate": "2026-12-22",
            "defaultLeague": None, "defaultLeagues": {}, "allLeagues": [entry_a, entry_b],
        }
        response = roster_response("yahoo", [])
        ambiguous = build_brief(session, response)
        self.assertEqual(ambiguous["status"], "ambiguous_league")
        self.assertEqual(ambiguous["tool_calls"], [])
        named = build_brief(session, roster_response("espn", [], team_id="a-team"), requested="Alpha League")
        self.assertEqual(named["selection"]["team_id"], "a-team")
        self.assertEqual(named["selection"]["platform"], "espn")
        self.assertEqual(len(named["tool_calls"]), 1)

    def test_sport_default_selects_matching_league(self):
        football = {
            "platform": "espn", "sport": "football", "leagueId": "f-id", "teamId": "f-team",
            "seasonYear": 2026, "leagueName": "Football League", "teamName": "Football Team",
        }
        baseball = {
            "platform": "yahoo", "sport": "baseball", "leagueId": "b-id", "teamId": "b-team",
            "seasonYear": 2026, "leagueName": "Baseball League", "teamName": "Baseball Team",
        }
        session = {
            "success": True, "currentDate": "2026-12-22",
            "defaultLeague": None,
            "defaultLeagues": {"football": football, "baseball": baseball},
            "allLeagues": [football, baseball],
        }
        result = build_brief(session, roster_response("yahoo", [], team_id="b-team"), sport="baseball")
        self.assertEqual(result["selection"]["platform"], "yahoo")
        self.assertEqual(result["selection"]["sport"], "baseball")
        self.assertEqual(result["tool_calls"][0]["arguments"]["team_id"], "b-team")

    def test_missing_team_identity_does_not_fetch_roster(self):
        session = make_session()
        del session["defaultLeague"]["teamId"]
        del session["defaultLeagues"]["football"]["teamId"]
        session["allLeagues"][0] = dict(session["defaultLeague"])
        result = build_brief(session, roster_response("sleeper", {"starters": []}))
        self.assertEqual(result["status"], "team_identity_unavailable")
        self.assertEqual(result["tool_calls"], [])

    def test_unsupported_sleeper_baseball_stops_without_call(self):
        session = make_session("sleeper", "baseball")
        result = build_brief(session, roster_response("sleeper", {}))
        self.assertEqual(result["status"], "unsupported_provider_sport")
        self.assertEqual(result["tool_calls"], [])
        self.assertIn("not supported", result["rendered"])

    def test_espn_football_flags_active_risks_and_omits_bench(self):
        session = make_session("espn", "football")
        roster = [
            espn_player("p1", "Active Starter", "QB", "Active"),
            espn_player("p2", "Out Starter", "RB", "Out"),
            espn_player("p3", "Bench Questionable", "BN", "Questionable"),
        ]
        evidence = [
            evidence_record("p2", "timeline", "Expected back Week 16", source="Club injury report",
                            published="2026-12-22", url="https://club.example/injury-report"),
        ]
        result = build_brief(session, roster_response("espn", roster), evidence=evidence)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["player"], "Out Starter")
        self.assertEqual(item["slot"], "RB")
        self.assertEqual(item["provider_status"], "Out")
        self.assertIn("Expected back Week 16", item["timeline"])
        self.assertIn("https://club.example/injury-report", result["rendered"])
        self.assertNotIn("Bench Questionable", result["rendered"])
        self.assertIn("2026-12-22", result["rendered"])

    def test_yahoo_football_uses_status_and_does_not_treat_editability_as_lock(self):
        session = make_session("yahoo", "football")
        roster = [
            yahoo_player("p1", "Questionable Starter", "WR", "Questionable", editable=False),
            yahoo_player("p2", "Healthy Starter", "QB", "Active", editable=True),
        ]
        result = build_brief(session, roster_response("yahoo", roster))
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["provider_status"], "Questionable")
        self.assertEqual(item["timeline"], "No verified return timeline")
        self.assertFalse(item["slot_lock_verified"])
        self.assertNotIn("Slot locked", result["rendered"])
        self.assertIn("lock status not verified", item["slot_lock"].lower())

    def test_sleeper_football_groups_and_code_translation(self):
        session = make_session("sleeper", "football")
        roster = {
            "starters": [sleeper_player("p1", "GTD Starter", "GTD", include_status=True)],
            "bench": [
                sleeper_player("p2", "Bench Out", "Out", include_status=True),
                sleeper_player("p3", "Reserve DTD", "DTD", include_status=True),
            ],
            "reserve": [sleeper_player("p4", "IR Player", "IR", include_status=True)],
            "taxi": [],
        }
        result = build_brief(session, roster_response("sleeper", roster))
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["player"], "GTD Starter")
        self.assertEqual(item["slot"], "starters")
        self.assertEqual(item["provider_status"], "game-time decision")
        self.assertNotIn("Bench Out", result["rendered"])
        self.assertNotIn("Reserve DTD", result["rendered"])
        self.assertNotIn("IR Player", result["rendered"])

    def test_supported_non_nfl_sports_normalize_all_provider_formats(self):
        cases = [
            ("espn", "baseball"), ("espn", "basketball"), ("espn", "hockey"),
            ("yahoo", "baseball"), ("yahoo", "basketball"), ("yahoo", "hockey"),
            ("sleeper", "basketball"),
        ]
        for platform, sport in cases:
            with self.subTest(platform=platform, sport=sport):
                session = make_session(platform, sport)
                if platform == "espn":
                    roster = [espn_player("p1", "Flagged Starter", "G", "Questionable")]
                elif platform == "yahoo":
                    roster = [yahoo_player("p1", "Flagged Starter", "G", "Doubtful")]
                else:
                    roster = {"starters": [sleeper_player("p1", "Hoops Starter", "Questionable", include_status=True)]}
                result = build_brief(session, roster_response(platform, roster))
                self.assertEqual(result["status"], "ok")
                self.assertEqual(result["tool_calls"][0]["arguments"]["sport"], sport)
                self.assertEqual(len(result["items"]), 1)
                self.assertEqual(result["items"][0]["player"], "Flagged Starter" if platform != "sleeper" else "Hoops Starter")

    def test_complete_healthy_rosters_produce_clean_sentence_without_healthy_claim(self):
        sess_espn = make_session("espn", "football")
        espn_roster = [
            espn_player("p1", "QB One", "QB", "Active"),
            espn_player("p2", "RB One", "RB", "Active"),
            espn_player("p3", "Bench One", "BN", "Out"),
        ]
        res_espn = build_brief(sess_espn, roster_response("espn", espn_roster))
        self.assertEqual(res_espn["items"], [])
        self.assertIn("No current injury designations on active slots", res_espn["rendered"])
        self.assertNotIn("all healthy", res_espn["rendered"].lower())
        self.assertIn("absence of a designation is not proof of health", res_espn["rendered"].lower())

        sess_sleeper = make_session("sleeper", "basketball")
        sleeper_roster = {
            "starters": [sleeper_player("p1", "PG One"), sleeper_player("p2", "C One")],
            "bench": [sleeper_player("p3", "Bench Out", "Out", include_status=True)],
            "reserve": [], "taxi": [],
        }
        res_sleeper = build_brief(sess_sleeper, roster_response("sleeper", sleeper_roster))
        self.assertEqual(res_sleeper["items"], [])
        self.assertIn("No current injury designations", res_sleeper["rendered"])

        sess_yahoo = make_session("yahoo", "baseball")
        yahoo_roster = [
            yahoo_player("p1", "OF One", "OF", "Active"),
            yahoo_player("p2", "P One", "P", "Active"),
        ]
        res_yahoo = build_brief(sess_yahoo, roster_response("yahoo", yahoo_roster))
        self.assertEqual(res_yahoo["items"], [])
        self.assertIn("No current injury designations", res_yahoo["rendered"])

    def test_null_status_and_unknown_provider_code_are_unknown_not_healthy(self):
        session = make_session("espn", "football")
        roster = [
            espn_player("p1", "Null Status Starter", "WR", None),
            espn_player("p2", "Unknown Code Starter", "TE", "MysteryCode"),
        ]
        result = build_brief(session, roster_response("espn", roster))
        self.assertEqual(len(result["items"]), 2)
        statuses = {item["player"]: item for item in result["items"]}
        self.assertIn("status unknown", statuses["Null Status Starter"]["provider_status"])
        self.assertIn("meaning unverified", statuses["Unknown Code Starter"]["provider_status"])
        self.assertNotIn("all healthy", result["rendered"].lower())

    def test_outdated_provider_status_with_fresh_primary_source_shows_both(self):
        session = make_session("yahoo", "football")
        roster = [yahoo_player("p1", "Provider Active", "RB", "Active")]
        evidence = [
            evidence_record("p1", "status", "Ruled out", source_type="league", published="2026-12-22",
                            source="League injury report", url="https://league.example/report"),
            evidence_record("p1", "timeline", "No timetable announced", source_type="league",
                            published="2026-12-22", source="League injury report",
                            url="https://league.example/report"),
        ]
        result = build_brief(session, roster_response("yahoo", roster), evidence=evidence)
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["provider_status"], "no provider designation")
        self.assertIn("Ruled out", item["current_status"])
        self.assertIn("No timetable announced", item["timeline"])
        self.assertIn("provider_current_evidence_differ", result["notes"])
        self.assertIn("https://league.example/report", result["rendered"])

    def test_outdated_provider_risk_corrected_by_fresh_primary_source(self):
        session = make_session("espn", "football")
        roster = [espn_player("p1", "Old Questionable", "WR", "Questionable")]
        evidence = [
            evidence_record("p1", "status", "Active", published="2026-12-22",
                            source="Club report", url="https://club.example/active"),
        ]
        result = build_brief(session, roster_response("espn", roster), evidence=evidence)
        self.assertEqual(len(result["items"]), 1)
        item = result["items"][0]
        self.assertEqual(item["provider_status"], "Questionable")
        self.assertIn("Active", item["current_status"])
        self.assertIn("Official source says Active", item["action"])

    def test_no_status_override_from_secondary_stale_or_undated_source(self):
        session = make_session("espn", "football")
        roster = [espn_player("p1", "Provider Active", "RB", "Active")]
        evidence = [
            evidence_record("p1", "status", "Ruled out", source_type="other", published="2026-12-22",
                            source="Aggregator", url="https://other.example/a"),
            evidence_record("p1", "status", "Ruled out", source_type="team", published="2026-12-10",
                            source="Old team page", url="https://team.example/old"),
            evidence_record("p1", "status", "Ruled out", source_type="team", published=None,
                            source="Undated team page", url="https://team.example/undated"),
        ]
        result = build_brief(session, roster_response("espn", roster), evidence=evidence)
        self.assertEqual(result["items"], [])
        self.assertNotIn("Ruled out", result["rendered"])
        self.assertNotIn("team.example", result["rendered"])

    def test_null_or_failed_roster_return_is_explicitly_unavailable(self):
        session = make_session("sleeper", "football")
        for response in (
            roster_response("sleeper", {}, data_override=None),
            roster_response("sleeper", {}, success=False, data_override=None),
        ):
            with self.subTest(response=response):
                result = build_brief(session, response)
                self.assertEqual(result["status"], "roster_unavailable")
                self.assertEqual(result["items"], [])
                self.assertIn("roster data is unavailable", result["rendered"].lower())
                self.assertNotIn("all healthy", result["rendered"].lower())

    def test_web_unavailable_marks_provider_only_and_no_invented_timeline(self):
        session = make_session("sleeper", "football")
        roster = {"starters": [sleeper_player("p1", "Out Starter", "Out", include_status=True)]}
        evidence = [
            evidence_record("p1", "timeline", "Expected back Week 16", published="2026-12-22"),
        ]
        result = build_brief(session, roster_response("sleeper", roster), evidence=evidence, web_available=False)
        self.assertIn("web_unavailable", result["notes"])
        self.assertEqual(result["items"][0]["timeline"], "No verified return timeline")
        self.assertIn("Current web verification is unavailable", result["rendered"])
        self.assertNotIn("Expected back Week 16", result["rendered"])

    def test_withheld_statuses_are_unknown_and_grouped_with_action(self):
        session = make_session("sleeper", "football")
        roster = {"starters": [sleeper_player("p1", "Starter One"), sleeper_player("p2", "Starter Two")]}
        result = build_brief(session, roster_response("sleeper", roster, statuses_available=False))
        self.assertIn("provider_statuses_unavailable", result["notes"])
        self.assertEqual(result["items"], [])
        self.assertIn("statuses are unknown, not healthy", result["rendered"])
        self.assertIn("Action:", result["rendered"])

    def test_verified_lock_requires_dated_primary_source(self):
        session = make_session("yahoo", "football")
        roster = [yahoo_player("p1", "Questionable Starter", "WR", "Questionable", editable=False)]
        evidence = [
            evidence_record("p1", "slot_lock", "Game started; slot locked", source_type="team",
                            published="2026-12-22", source="Club game status",
                            url="https://team.example/locked"),
        ]
        result = build_brief(session, roster_response("yahoo", roster), evidence=evidence)
        item = result["items"][0]
        self.assertTrue(item["slot_lock_verified"])
        self.assertIn("Slot locked per Club game status", result["rendered"])
        self.assertIn("https://team.example/locked", result["rendered"])
        self.assertIn("locked per", item["action"].lower())

    def test_user_identity_mismatch_blocks_roster_brief(self):
        session = make_session("espn", "football")
        roster = [espn_player("p1", "Out Starter", "RB", "Out")]
        wrong_team = roster_response("espn", roster, team_id="other-team-secret")
        result = build_brief(session, wrong_team)
        self.assertEqual(result["status"], "team_identity_mismatch")
        self.assertEqual(result["items"], [])
        self.assertNotIn("Out Starter", result["rendered"])
        self.assertNotIn("other-team-secret", result["rendered"])

    def test_partial_provider_error_reports_warning_and_only_returned_fact(self):
        session = make_session("sleeper", "football")
        roster = {
            "starters": [sleeper_player("p1", "Known Out", "Out", include_status=True)],
            # Remaining roster coverage is unknown; no inference is made about missing players.
            "bench": [], "reserve": [], "taxi": [],
        }
        response = roster_response("sleeper", roster, warning="partial roster coverage")
        result = build_brief(session, response)
        self.assertEqual(len(result["items"]), 1)
        self.assertIn("partial_provider_coverage", result["notes"])
        self.assertIn("partial coverage", result["rendered"])
        self.assertIn("Known Out", result["rendered"])

    def test_empty_roster_entries_do_not_claim_clean_health(self):
        session = make_session("yahoo", "basketball")
        result = build_brief(session, roster_response("yahoo", []))
        self.assertIn("empty_roster", result["notes"])
        self.assertIn("coverage is unverified", result["rendered"])
        self.assertNotIn("No current injury designations", result["rendered"])

    def test_unreported_slot_is_unconfirmed_not_invented(self):
        session = make_session("espn", "baseball")
        roster = [{"playerId": "p1", "name": "No Slot", "position": "OF", "injuryStatus": "Out"}]
        result = build_brief(session, roster_response("espn", roster))
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["slot"], "assigned slot unconfirmed")

    def test_provider_return_shapes_and_documented_identity_fields(self):
        for returned in ("team-secret-id", 123):
            with self.subTest(espn_team_id=returned):
                selected = returned if isinstance(returned, str) else "123"
                response = {
                    "success": True,
                    "data": {
                        "leagueId": "league-secret-id",
                        "teamId": returned,
                        "teamName": "Synthetic Team",
                        "snapshot": {"type": "current"},
                        "roster": [],
                    },
                }
                result = normalize_roster(response, platform="espn", team_id=selected)
                self.assertIsNone(result["error"])

        yahoo_data = {
            "leagueId": "449.l.12345",
            "teamId": "3",
            "teamKey": "449.l.12345.t.3",
            "teamName": "Synthetic Team",
            "snapshot": {"type": "current"},
            "players": [],
        }
        yahoo_response = {"success": True, "data": yahoo_data}
        self.assertIsNone(normalize_roster(yahoo_response, platform="yahoo", team_id="3")["error"])
        self.assertIsNone(
            normalize_roster(yahoo_response, platform="yahoo", team_id="449.l.12345.t.3")["error"]
        )
        yahoo_key_only = {
            "success": True,
            "data": {key: value for key, value in yahoo_data.items() if key != "teamId"},
        }
        self.assertIsNone(
            normalize_roster(yahoo_key_only, platform="yahoo", team_id="449.l.12345.t.3")["error"]
        )

        sleeper_response = {
            "success": True,
            "data": {
                "rosterId": 7,
                "teamName": "Synthetic Team",
                "snapshot": {"type": "current"},
                "starters": [], "bench": [], "reserve": [], "taxi": [],
            },
        }
        self.assertIsNone(normalize_roster(sleeper_response, platform="sleeper", team_id="7")["error"])

    def test_absent_or_mismatched_provider_identity_blocks_brief(self):
        session_cases = [
            ("espn", "team-secret-id", {
                "snapshot": {"type": "current"}, "roster": [espn_player("p1", "Out Starter", "RB", "Out")],
            }),
            ("espn", "team-secret-id", {
                "teamId": "other-team-secret", "snapshot": {"type": "current"},
                "roster": [espn_player("p1", "Out Starter", "RB", "Out")],
            }),
            ("yahoo", "team-secret-id", {
                "teamKey": "449.l.12345.t.other",
                "snapshot": {"type": "current"},
                "players": [yahoo_player("p1", "Out Starter", "RB", "Out")],
            }),
            ("yahoo", "team-secret-id", {
                "teamId": "other-team-secret", "teamKey": "449.l.12345.t.other",
                "snapshot": {"type": "current"},
                "players": [yahoo_player("p1", "Out Starter", "RB", "Out")],
            }),
            ("sleeper", "7", {
                "teamId": "7", "snapshot": {"type": "current"},
                "starters": [sleeper_player("p1", "Out Starter", "Out", include_status=True)],
                "bench": [], "reserve": [], "taxi": [],
            }),
            ("sleeper", "7", {
                "rosterId": 8, "snapshot": {"type": "current"},
                "starters": [sleeper_player("p1", "Out Starter", "Out", include_status=True)],
                "bench": [], "reserve": [], "taxi": [],
            }),
            ("sleeper", "7", {
                "rosterId": "7", "snapshot": {"type": "current"},
                "starters": [sleeper_player("p1", "Out Starter", "Out", include_status=True)],
                "bench": [], "reserve": [], "taxi": [],
            }),
        ]
        for platform, team_id, data in session_cases:
            with self.subTest(platform=platform, data=data):
                session = make_session(platform, "football", team_id=team_id)
                result = build_brief(session, {"success": True, "data": data})
                self.assertEqual(result["status"], "team_identity_mismatch")
                self.assertEqual(result["items"], [])
                self.assertNotIn("Out Starter", result["rendered"])

    def test_missing_and_noncurrent_snapshot_are_rejected(self):
        session = make_session("espn", "football")
        roster = [espn_player("p1", "Out Starter", "RB", "Out")]
        missing = roster_response("espn", roster, snapshot_type=None)
        no_type = roster_response("espn", roster)
        del no_type["data"]["snapshot"]["type"]
        noncurrent = roster_response("espn", roster, snapshot_type="week")
        for response in (missing, no_type, noncurrent):
            with self.subTest(response=response):
                result = build_brief(session, response)
                self.assertEqual(result["status"], "roster_not_current")
                self.assertEqual(result["items"], [])
                self.assertNotIn("Out Starter", result["rendered"])

    def test_yahoo_singular_warning_and_limitations_mark_partial(self):
        session = make_session("yahoo", "football")
        roster = [yahoo_player("p1", "Healthy Starter", "QB", "Active")]
        warned = build_brief(
            session,
            roster_response("yahoo", roster, singular_warning="Yahoo stats were partial"),
        )
        self.assertEqual(warned["status"], "ok")
        self.assertIn("Yahoo stats were partial", warned["warnings"])
        self.assertIn("partial_provider_coverage", warned["notes"])
        self.assertIn("partial coverage", warned["rendered"])

        limited = build_brief(
            session,
            roster_response("yahoo", roster, limitations={"playerStatsAvailable": False}),
        )
        self.assertEqual(limited["status"], "ok")
        self.assertIn("playerStatsAvailable", limited["limitations"])
        self.assertIn("partial_provider_coverage", limited["notes"])
        self.assertIn("partial coverage", limited["rendered"])

    def test_recognized_active_inactive_and_unknown_slot_labels(self):
        for slot in ("QB", "RB", "W/R/T", "starters", "OF", "G", "D"):
            self.assertIs(classify_slot(slot), True)
        for slot in ("BN", "bench", "IR", "IL+", "reserve", "taxi", "NA"):
            self.assertIs(classify_slot(slot), False)
        for slot in (None, "", "MysterySlot"):
            self.assertIsNone(classify_slot(slot))

        session = make_session("espn", "football")
        roster = [
            espn_player("p1", "Known Active", "QB", "Out"),
            espn_player("p2", "Unknown Slot", "MysterySlot", "Out"),
            espn_player("p3", "Bench Player", "BN", "Out"),
        ]
        result = build_brief(session, roster_response("espn", roster))
        items = {item["player"]: item for item in result["items"]}
        self.assertEqual(items["Known Active"]["slot"], "QB")
        self.assertIn("unrecognized slot label", items["Unknown Slot"]["slot"])
        self.assertNotIn("Bench Player", items)

    def test_missing_non_sleeper_status_is_unknown_not_healthy(self):
        cases = [
            ("espn", [espn_player("p1", "No Status Starter", "RB", include_status=False)]),
            ("yahoo", [yahoo_player("p1", "No Status Starter", "RB", include_status=False)]),
        ]
        for platform, roster in cases:
            with self.subTest(platform=platform):
                session = make_session(platform, "football")
                result = build_brief(session, roster_response(platform, roster))
                self.assertEqual(len(result["items"]), 1)
                item = result["items"][0]
                self.assertIn("unknown", item["provider_status"].lower())
                self.assertNotIn("no provider designation", item["provider_status"].lower())
                self.assertNotIn("No current injury designations", result["rendered"])

    def test_documented_tool_schema_accepts_our_call_and_is_read_only(self):
        repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
        with open(os.path.join(repo_root, "tools", "tools.json"), encoding="utf-8") as handle:
            tools = {tool["name"]: tool for tool in json.load(handle)}
        for name in ("get_user_session", "get_roster", "get_league_info"):
            self.assertIn(name, tools)
            self.assertTrue(tools[name]["annotations"]["readOnlyHint"])
        schema = tools["get_roster"]["inputSchema"]
        props = set(schema["properties"])
        selection = select_league(make_session("espn", "hockey"))
        args = roster_call_args(selection)
        self.assertTrue(set(args).issubset(props))
        self.assertTrue(set(schema["required"]).issubset(args))
        self.assertEqual(args["sport"], "hockey")
        self.assertNotIn("all_teams", args)
        self.assertNotIn("week", args)
        self.assertNotIn("as_of_date", args)

    def test_rendered_output_never_suggests_automatic_changes(self):
        session = make_session("espn", "football")
        roster = [espn_player("p1", "Out Starter", "RB", "Out")]
        result = build_brief(session, roster_response("espn", roster))
        rendered = result["rendered"].lower()
        self.assertIn("flaim cannot change lineups", rendered)
        for forbidden in ("auto-set", "automatically set", "we will set", "add a player for you", "notify you"):
            self.assertNotIn(forbidden, rendered)


if __name__ == "__main__":
    unittest.main(verbosity=2)
