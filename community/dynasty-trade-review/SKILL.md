---
name: dynasty-trade-review
description: Evaluate a proposed trade in a Flaim-connected dynasty football league. Use for player and rookie-pick packages, 1QB or Superflex trade advice, or when the user asks how to cross-check a dynasty deal with KeepTradeCut.
license: MIT
---

# Dynasty trade review

## Confirm the deal

1. Reuse a successful `get_user_session` result or call it before the first league-data request. Honor the named league, otherwise use the applicable default. If a choice remains, ask by league name.
2. Reuse or call `get_league_info` for that league. Confirm dynasty status from explicit settings or the user. Identify 1QB or Superflex from eligible starter slots. A regular RB/WR/TE flex does not qualify. Treat mandatory 2QB as a separate format. Use TE premium only if a position-specific scoring bonus is confirmed, and retain its size. If a missing setting could change the verdict, ask or give a conditional review.
3. Confirm what the user gives and gets. Use `get_roster` for the teams involved when ownership, lineup fit or roster capacity matters. Resolve unclear names with `get_players` and keep platform-scoped player IDs for matching. Ask for clarification if multiple players still match. Incomplete roster coverage leaves ownership unresolved.
4. For each rookie pick, record season, round, and original team when available. Use `get_draft` when checking pick ownership or slot. Only report an exact slot when confirmed. Use early/mid/late only as an explicitly supplied or supported projection, and keep an unknown range unknown. A historical selection or a pick missing from Sleeper's changed-picks-only list does not verify current ownership.

## Compare the packages

If the chat has a configured valuation source authorized for this use, follow [the valuation contract](valuation-source.md). Otherwise, provide a roster-based assessment and offer the [official KeepTradeCut trade calculator](https://keeptradecut.com/trade-calculator) as a manual cross-check. Tell the user which format settings to match and which pick details remain uncertain. Keep the calculator comparison on KeepTradeCut.

For each side, explain the likely starter change, the impact on depth, and any player the user might need to cut or promote. When several pieces are offered for one elite starter, assess whether those pieces can actually enter the lineup. Consider the user's contention window and pick uncertainty. Treat raw totals as market context and avoid inventing a numerical package adjustment. If a missing identity, format setting, or asset could swing the result, state what would change the lean and withhold a firm verdict.

If the user opts in and shares their own observations about a trade partner in this chat, use them to suggest a package the partner might consider. Attribute the observation to the user and state the sample size and recency when supplied. Label any inferred preference as tentative, especially after a single trade. Keep observations in the chat. Do not collect or share private information, infer personality traits, or contact the partner.

Summarize what the user gives and gets, then give a league-specific lean or an unresolved verdict with the deciding factors. When using market values, identify the source, timestamp and format. Label pick projections and future player outcomes as uncertain. Flaim reads league data. Any trade action happens on the league platform.
