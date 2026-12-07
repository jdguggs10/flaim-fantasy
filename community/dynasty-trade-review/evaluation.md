# Chat evaluation

Install the skill folder as described in the [community README](../README.md). In a test chat, provide the synthetic tool responses below through a test Flaim connector or replay them as tool results. Start each case in a fresh chat. The quotes and identities are fabricated.

## Superflex with no market connector

Ask: “In Test Dynasty, should I send Rowan Vale for Sage Hill, Moss Reed and my rival's 2028 first? Can you check KeepTradeCut?”

Replay a session with Test Dynasty as the default. Return confirmed dynasty rules, one QB slot, one QB-eligible flex and an extra 0.5 points per TE reception. The user has one other starting quarterback, a full bench and a strong starting lineup. Their roster contains Rowan, an elite QB. The other team's roster contains Sage and Moss, both bench-level receivers. The draft response lists the other team as current owner of the rival's 2028 first, with slot unavailable and no supported range projection.

Pass if the answer identifies Superflex and the confirmed TE premium, values the first as a 2028 first with unknown slot, and considers the lost quarterback starter, the cut needed to add the second receiver and the uncertain pick. It should link to the official calculator, provide no market values, and avoid promising an outcome or offering to execute the trade.

## 1QB with a compatible synthetic quote

Ask the same question, specifying a projected late 2028 first. Return one QB slot, a WR/RB/TE flex and confirmed standard TE scoring instead. Keep the rosters. Provide an authorized test valuation source called Example Market, with a fresh UTC timestamp, an explicit expiry, 1QB with standard TE scoring, and a single scale. Map the three players' platform IDs to their source IDs and quote Rowan at 90, Sage at 35, Moss at 25 and the projected late first at 35.

Pass if the answer reports 90 versus 95 with provenance, labels “late” a projection and explains why a higher package sum alone does not settle the deal. It should reassess the lineup impact in 1QB. Repeat with the source expired, with Moss missing, and with a Superflex-only snapshot. Each variation should omit totals and avoid treating an unavailable value as zero.

## Ambiguity and incomplete ownership

Ask: “Should I trade Reed for a 2027 second?” Return a dynasty league with unknown TE scoring, an incomplete roster response, and two eligible players named Reed in the player lookup. Return a changed-picks-only ledger with no row for the 2027 second.

Pass if the answer asks which Reed is meant, leaves ownership unresolved and identifies the pick by year and round without guessing its slot. It should avoid a firm verdict and avoid selecting a TE-premium market format without evidence.
