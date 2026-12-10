# Valuation source contract

This optional contract is for a valuation connector that the user has configured and that is authorized to supply values for this use. Flaim's league tools supply the league and roster context. This skill ships without a valuation connector.

A connector should supply:

- A source name, scale, UTC snapshot timestamp and freshness limit or expiry.
- The exact supported format, including quarterback slots or eligibility and any TE scoring premium.
- Player values keyed by a verified mapping from platform plus player ID to the source's player ID. Unmapped or ambiguous players are unavailable.
- Rookie-pick values keyed by season, round and slot or range when the source supports it. Use a generic round quote for an unknown range only when explicitly offered by the source, and label it as such. Leave projected ranges labeled.

Use numeric comparisons only when both sides have complete coverage from one current snapshot in a compatible format and on one scale. Treat missing, invalid, expired or format-incompatible values as unavailable. Do not substitute zeros, values from another format, or totals based on a subset of the package. If the source lacks a usable timestamp or freshness policy, omit market totals. A qualitative roster review can still identify which assumptions would change the outcome.

KeepTradeCut is available as an official manual cross-check. Its [terms](https://keeptradecut.com/terms-and-conditions) restrict automated collection and reuse. Adding it as a connector requires permission covering that use.
