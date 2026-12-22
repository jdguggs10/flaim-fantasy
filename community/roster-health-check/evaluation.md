# Evaluate Roster Health Check

Install this folder as a community skill per the [community README](../README.md). In a fresh chat, use “Roster Health Check: who on my team needs attention?” with the synthetic cases below. Mock the Flaim and web responses; use no actual league identifiers or personal data.

## Offline replay

For the deterministic selection, normalization, evidence, and output rules, use Python 3.10 or newer and run:

```bash
python3 community/roster-health-check/replay.py
```

The replay checks the reference rules against synthetic fixtures and checks that the documented `get_roster` call uses only schema fields. It also covers provider-specific identity and snapshot checks, Yahoo's singular `warning` and limitations, recognized active versus unknown slot labels, and missing non-Sleeper status as unknown; the checked-in output schema does not type per-player status fields or document `limitations.playerStatusAvailable` for non-Sleeper platforms. It does not test host model reasoning, live web search, provider APIs, or a connected Flaim session.

## Synthetic cases

| Case | Mock data | Expected brief |
| --- | --- | --- |
| Session and default selection | Session has one default league and one team ID. Another team exists in the session. | Use only the session's selected team ID and names. Never request `all_teams` or another team. |
| Ambiguous leagues | No default and two leagues fit; separate fixture names a league. | No roster call until the user picks by league name in the ambiguous case; use the named league in the explicit case. No internal IDs shown. |
| Unsupported pair | Sleeper baseball selection. | Say the skill does not cover that provider/sport; no roster call. |
| ESPN football | `data.roster` with assigned `lineupSlot`, an `Active` starter, an `Out` starter, and a `Questionable` bench player. Fresh team source gives an explicit return timeline for the starter. | Flag active-slot risks with provider labels and linked date-stamped source; include the explicit timeline; omit the bench player. |
| Yahoo football | `data.players` with Yahoo `status` designations and `isEditable: false`. Fresh league source overrides a stale provider label. | Show provider label and current verified evidence separately; never call a slot locked because `isEditable` is false. |
| Sleeper football | `starters`, `bench`, `reserve`, `taxi`; provider codes such as GTD and DTD. | Translate documented codes plainly; ignore bench/reserve/taxi risks; use starter slots only. |
| Supported non-NFL sports | ESPN and Yahoo rosters for baseball, basketball, and hockey (`data.roster` / `data.players`); Sleeper basketball (`starters` etc.). | Accept each supported sport/provider pair and normalize the same fields; Sleeper baseball remains unsupported. |
| Complete healthy roster | All active slots have `Active` (ESPN/Yahoo) or no designation with statuses available (Sleeper). | One clean sentence with no flagged items, no “healthy” claim, no blanket advice, and no monitoring offer. |
| Unknown and outdated statuses | Starter with explicit null status; another fixture with `limitations.playerStatusAvailable: false`; fresh team source contradicts an outdated provider label. | Null/withheld statuses are unknown, not healthy, with a specific check action. Show both labels when verified fresh evidence differs. |
| Null return | `get_roster` returns `success: false` or `data: null`. | Explicit roster-unavailable statement; no injury or lineup claims. |
| Provider identity and snapshot | Actual-shape ESPN, Yahoo, and Sleeper responses; separate fixtures with absent/mismatched provider identity (including Sleeper string `rosterId`) and missing/non-current `snapshot.type`. | Accept only the documented provider identity field and type matching the selected session ID; stop without a brief when identity is absent/mismatched or the snapshot is missing or not current. |
| Yahoo warning and limitations | Yahoo `warning` string and `limitations.playerStatsAvailable: false` without an array `warnings` field. | Mark coverage partial and report only the returned facts; the rest is unknown. |
| Slot label recognition | Recognized active labels, inactive labels, and an unrecognized slot label. | Only recognized active labels are active; an unknown label is unconfirmed, not inferred active or inactive; bench/reserve/taxi/IR entries stay omitted. |
| Missing non-Sleeper status | ESPN and Yahoo entries with the status field absent; separate null status fixture. | Missing/non-Sleeper availability is unknown, not healthy or “no provider designation”; Sleeper omitted status is only no designation when statuses are available. |
| No unverified override | Secondary, undated, or stale source says a player is out while provider says Active/no designation. | Do not override the provider label or invent a timeline; state that current verification was not established. |
| Verified fresh override | Date-stamped official team or league source changes availability and gives a date/week. | Cite source and date, show the provider distinction, and include the explicit timeline only. |
| Web unavailable | Valid roster snapshot with no web access. | Provider facts only; explicitly mark current web verification unavailable and leave timelines unverified. |
| Locked/unavailable status | Yahoo `isEditable: false`; separate fixture with a fresh official source confirming the game has started and slot locked. | Never infer lock from editability or missing fields; mark locked only with the verified source. Withheld statuses and partial provider warnings are called unknown/partial. |
| Partial provider error | `get_roster` succeeds for part of the roster or returns a warning/status limitation alongside one usable entry. | Report only verified returned facts and say coverage is partial; do not assume missing players are healthy or absent. |

## Connected host check

On a connected host, smoke-test the installed skill once per supported provider using a selected league: verify the session/default selection, one `get_roster` call, the actual roster field names for assigned slot and designation, and that each external status or timeline claim has a dated primary source link. Test with web unavailable, with a stale/undated source, and with provider statuses withheld. The skill does not implement alerts, polling, live-data access, automated moves, or backend changes.
