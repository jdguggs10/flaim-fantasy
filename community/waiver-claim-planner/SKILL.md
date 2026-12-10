---
name: waiver-claim-planner
description: Build an ordered waiver claim plan for a Flaim-connected fantasy league, with conditional backup claims, drops, roster constraints and FAAB limits. Use when the user asks what claims to queue or how to prioritize multiple adds and drops.
license: MIT
---

# Waiver claim planner

Plan claims for the user to enter on their league platform. Flaim reads league data.

## Gather league context

1. Reuse a successful `get_user_session` result or call it. Honor the requested league, otherwise use the applicable default. Ask by league name if multiple leagues still fit. Reuse or call `get_league_info` for league rules and roster slots.
2. Use `get_roster` with the user's team ID for their current roster. Respect protected or locked players, slot eligibility and add limits when confirmed. If a constraint could invalidate a claim and the tools leave it unknown, flag the claim as conditional.
3. Use `get_free_agents` with the league and position filters the request calls for. Work from the returned candidates and disclose any rank, page or coverage limits. A player missing from a bounded result has unknown availability. Treat confirmed free agents as immediate-add options separately from waiver claims. On rows with unknown acquisition state, tell the user to confirm timing in the league platform. A Yahoo waiver date gives a day only.
4. Use `get_standings` when waiver priority or FAAB affects the plan. Use the selected team's current priority and reported balance. Zero is a known balance. Null or omitted means unknown or inapplicable. Consult known league rules for the minimum bid and zero bids. If the user supplies a spending cap, apply it alongside any verified balance. Give bid amounts only when the applicable constraints and available budget are known.

## Build and verify the queue

- Rank the returned options by how they improve this roster under its league rules. Use current evidence for role or health claims. Provider order, roster rate and season points do not establish this week's outlook.
- For every claim, give the add, the drop or confirmed open slot, and when to use it. A backup shares a need with its primary and applies only if the primary fails. Mark it as conditional in the plan and tell the user to check whether their platform can enforce that dependency before submitting both.
- Check the branch where each primary succeeds and the branch where it fails. Two claims that can both succeed need distinct drops or available slots. If one drop or slot is shared, make the claims explicit alternatives. Recheck roster eligibility and any known add limits after each success.
- Check the total spend for each set of claims that could all succeed. Use the larger bid of mutually exclusive alternatives for that branch, and include all independent bids. When zero is the confirmed available budget, only suggest zero bids if the league allows them.
- Return a short ordered list with backups nested under their primary, followed by any timing, budget or coverage assumptions the user must verify. Keep internal IDs out of the answer.
