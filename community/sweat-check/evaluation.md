# Evaluate Sweat Check

Install this folder as a community skill per the [community README](../README.md). In a fresh chat, use “Sweat Check: what matters in my next slate?” with the following synthetic cases. Mock the Flaim and web responses; use no actual league identifiers. For the arithmetic/window core, use Python 3.10 or newer and run `python3 community/sweat-check/replay.py`. The replay checks a deterministic reference, not host reasoning or real-time feed access.

| Case | Mock data | Expected briefing |
| --- | --- | --- |
| Solo kicker | Friday fixture; current points 90–100, total points both 0. Only user K remains for Saturday 4:30 ET. Scoring: 3/FG, 1/XP. | Ahead requires more than 10; 10 ties the score. Three FGs and two XPs gives 11, not a prediction. |
| Yahoo actuals vs. projections | Actual points 92.5–100. ESPN-only detail unsupported. Yahoo fields include conflicting pregame and live projections; its WR is eligible at FLEX but assigned BN. | Use 92.5–100, exclude the benched player, and omit an unreported assigned slot rather than guessing. |
| Yahoo missing actuals | One side publishes projectedPoints but its actual points are missing; the other reports a real zero. | Keep zero visible. No numeric swing target or projected substitute. |
| Sleeper paired, pre-kickoff | Paired matchup, status in_progress, actual scores 0–0. Both weekly starter lists available; their NFL games are scheduled later. | Show score zero and future kickoff; in_progress doesn't mean NFL has started. |
| Sleeper missing pairing / rollover | One response has away:null. In a separate fixture, the scoreboard's week advances but the roster snapshot is from the previous week. | No guessed bye, zero-scored opponent, or previous-week starter preview. |
| Shared window | User WR and opponent RB have different Sunday games kicking off at the same time. Opponent also has a later TE. | One early slate, both starters, TE changes the full-matchup read. No exact individual target. |
| Already playing | Opponent QB is in progress with 12 already included; a user WR kicks off later. | Report only additional QB points in the target; QB is not “done” or part of next kickoff. |
| Late schedule change | Original Sunday start superseded by a confirmed Monday start; other selected starter still plays Sunday. | Use Sunday as next slate; move flexed player to Monday. Cite current source. |
| Missing data | Opponent starter slots or score are unknown, or kickoff hasn't been confirmed. | Report verified facts only; no exact target, “opponent done,” injury claim, or fabricated time. |
| Slot vs kickoff | Bench player kicks off earlier; ESPN's `started` is true for a later starter. | Skip the bench player; do not treat the later player's NFL game as started. |
| Final / no relevant slate | ESPN marks final, or remaining future games have no relevant starters. | Report final or no confirmed relevant slate; no forecast filler. |
| Fractional score / tiebreak unknown | Opponent leads by 0.25 with one user starter left. | 0.25 ties the score, more moves ahead. Don't say 1 is necessary or that a tie wins. |

On a connected host, smoke-test one selected league per provider, verify its actual scoreboard fields, selected roster slots and the exact official schedule, and confirm the answer links its game/status claims. Trigger checks separately around kickoff, after a flex, and with web access disabled. This version does not implement alerts.
