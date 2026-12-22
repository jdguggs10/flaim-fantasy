---
name: roster-health-check
description: Give one concise, read-only brief of the selected user's own Flaim-connected fantasy roster, covering meaningful injury risks, verified return timelines, and lineup slots that need attention for ESPN, Yahoo, or Sleeper. Use when asked for a roster health check, injury check, or who on my team needs attention; not for live alerts, automatic lineup changes, or generic sports news.
argument-hint: "[league or sport]"
license: MIT
---

# Roster Health Check

Answer with one short, read-only snapshot of the user's own roster. Flaim reads league data; it cannot set lineups, add or drop players, make trades, or change league settings. This is a check on request, not a monitor, scheduler, alert service, or live-data feed. Never offer or imply automated transactions, notifications, or lineup changes.

## Get one league and the user's team

1. Reuse a successful `get_user_session` result already visible in the chat; call it only if needed. Treat its `currentDate` and `timezone` as today's date, not training memory.
2. Pick one league and the user's own team:
   - Honor an explicitly requested league. Otherwise, for a vague request, use `defaultLeague` when present; if a sport is named and no explicit league applies, use that sport's `defaultLeagues` entry. If more than one league still fits, ask which league by name and do not expose internal IDs.
   - Take `platform`, `sport`, `leagueId`, `seasonYear`, and the user's `teamId` from that session entry. If the selected entry has no `teamId`, ask the user to select their team in Flaim; do not guess, use another team, or call `all_teams`.
   - Supported provider/sport pairs are ESPN and Yahoo for football, baseball, basketball, and hockey, and Sleeper for football and basketball. If the selected pair is unsupported, say this skill does not cover it and stop.
3. Call `get_roster` once with only those session values (`platform`, `sport`, `league_id`, `season_year`, `team_id`). Do not request `all_teams`, another team, a historical `week` or `as_of_date`, or a second roster lookup. Call `get_league_info` only if a verified roster slot requirement cannot be understood from the roster and session alone; usually it is not needed. Do not call standings, matchups, transactions, or free-agent tools for this brief.
4. Check the response before saying anything about health. If `success` is false, `data` is null/missing, `snapshot` is missing or `snapshot.type` is not `current`, or the provider's documented identity field does not verifiably match the session's `teamId` (ESPN `teamId`; Yahoo `teamId`/`teamKey`; Sleeper numeric `rosterId`) using that provider's documented field type, stop and say the roster or team identity could not be verified. If `warning`, `warnings`, or limitations mark partial coverage, report only the returned facts and say the rest is unknown. Never infer missing players, empty slots, or healthy statuses from absent data.

## Read only documented roster fields

- **Assigned lineup slot:** Use the provider's assigned slot on the current roster entry. ESPN and Yahoo expose an assigned lineup slot; Sleeper groups players under `starters`, `bench`, `reserve`, and `taxi`. Treat only recognized active slot labels as active; a missing or unrecognized slot label is unknown, not active or inactive. Do not infer a slot from eligible positions, `isEditable`, roster order, or another tool.
- **Provider designation:** Use the roster entry's provider injury/availability field (`injuryStatus`, or `status` on Yahoo). Translate the documented provider codes into plain language (for example GTD to game-time decision, DTD to day-to-day, IR to injured reserve, PUP to physically unable to perform, Sus to suspended). Never give an unknown code a guessed meaning; quote it and call it unverified. On Sleeper, omitted `injuryStatus` means no designation only when statuses are available; when `limitations.playerStatusAvailable` is false, missing statuses are unknown, not healthy. On ESPN/Yahoo, a missing, empty, or null status is unknown, not healthy: the documented output schema does not type per-player status fields or promise `limitations.playerStatusAvailable` for non-Sleeper platforms. Never diagnose an injury, body part, severity, or recovery, and never infer role or missed time from a designation.
- **Editability is not a lock:** Yahoo's `isEditable` is not a lock time or a guarantee that a move is legal. Do not call a slot locked, unlocked, or changeable from it or from an absent field.

## Verify current status and return timelines

Start from the roster snapshot, then verify only the players who matter: active-slot players with a non-healthy provider designation or an unknown/unavailable status. Skip bench, reserve, taxi, and IR-slot players unless a fresh primary source makes them relevant to an active lineup slot.

- Use date-stamped **primary league or team sources**: the official club site, official league injury report, official game-day inactives, or an official team transaction/announcement. Forums, aggregators, undated posts, and old reports are not sufficient to override the provider.
- Treat a source as current only when its date is on the session's `currentDate` or the current official game report (in the replay reference, within two days). Older material is background only.
- **Distinguish** the provider snapshot designation (which can lag) from current verified evidence. Add the source name, date, and link for every external claim. Show both when they differ. Replace or override the provider label only with fresh, date-stamped primary evidence; otherwise keep the provider label and mark current verification unverified.
- State a **return timeline** only when a fresh primary source explicitly gives a date, week, or range. Never estimate, calculate, or infer a date from an injury designation or from memory. If the source explicitly says there is no timetable, report that. If no qualifying source exists, write “No verified return timeline.” If web access is unavailable, say so plainly and give the provider snapshot only, with no invented update or timeline.

## Decide what needs attention

Include only meaningful items on the user's own active slots:

- a non-healthy provider designation,
- an unknown or withheld status on an active slot, or
- a fresh primary source that reports a current risk or availability change.

For each item, give the player name, assigned slot (or “assigned slot unconfirmed”), provider status, current verified evidence with its date/source, return timeline only if verified, and one concrete action for the user to take on ESPN, Yahoo, or Sleeper themselves. If current evidence and provider status conflict, say both and which one is verified. If official evidence confirms a slot is locked (for example, the game has started), you may call it locked and cite the source; otherwise say lock status is unverified rather than guessing.

Do not list bench bodies to fill space, do not give blanket generic advice, and do not tell the user to make automatic changes. Never expose internal league, team, or player IDs, opponent rosters, or account details.

## Output

Keep it to one compact brief:

1. One header line: league and team names, provider/sport, snapshot date/time, and whether current web verification was available.
2. Zero to a few flagged lines (or a short table) with player, slot, provider status, current dated evidence, verified timeline or absence, and action. Link each external claim.
3. One short unknowns line only when it matters: withheld statuses, partial provider coverage, identity unverified, or web unavailable.

If there are no meaningful risks, say so in one sentence about the provider snapshot (“No current injury designations on active slots in this roster snapshot; absence of a designation is not proof of health”) and state the web check status. Do not pad a clean roster with guesses or offers to monitor it.
