# Collection analysis - how to ask, what to call

Goal: answer each question with the **fewest, smallest** calls. All money is EUR unless a tool says otherwise.
Everything here was exercised against the live server on 2026-12-20.

## Decision table

| Question | Call(s) | Why this one |
|---|---|---|
| "How much is everything worth? P/L?" | `portfolio_summary` | 1 call: value, cost basis, unrealised P/L, counts by type. **Account-wide.** |
| "What is portfolio X worth / how many cards?" | `list_collections` once, then `list_holdings collectionId=X limit=1` | Header holds `totalCount`, `totalQuantity`, `totalValueEur` of the filter. 100 tokens instead of 19k. |
| "Top 10 most valuable cards" | `portfolio_breakdown groupBy=top_holdings limit=10 [collectionId]` | <=50 rows, includes cost basis + P/L. |
| "Which sets hold my value?" | `portfolio_breakdown groupBy=set [collectionId]` (<=50 rows) **or** `portfolio_analytics per_set` (all sets, account-wide, cards only) | Breakdown includes sealed/graded and returns a `setId` for follow-up filters. |
| "Show me all <Pokemon> / all <set> / all graded / over EUR 50" | `list_holdings query=... / setId=... / bucket=graded / minUnitPriceEur=50` | Filters are server-side; the header totals answer "how many/how much" immediately. |
| "Biggest winners / losers" | `list_holdings sort=value_desc` pages -> sort by `unrealizedPlEur` client-side | No P/L sort exists. Only pages with `costBasisEur` count. Prefer `top_holdings` when the set of interest is the top 50. |
| "How did my portfolio move?" | `portfolio_analytics value_history days=N` | Daily snapshot of value + cost basis (~130 tokens/day). Account-wide. Today's imports appear after the next daily snapshot. |
| "What do I still need for X?" | DIY Masterset: `manage_diy_masterset preview` (rule) -> `save` -> `diy_masterset_progress filter=missing` | Server computes owned vs missing per (card, variant, language) **across all portfolios** and attaches NM price per slot. |
| "How complete is my Pokemon/set/artist collection?" | Same, one rule per goal | `progress.percentComplete` is in the save/preview response itself - no second call. |
| "What would the missing ones cost?" | `diy_masterset_progress filter=missing pageSize=100` and sum `priceNmCardmarketEur` | ~200 tokens/slot; 100 slots/call. |
| "Price of a card I don't own" | `get_card_price` (add `history_days<=30` only when asked) | 20/min, 1000/day. |
| "Price trend of one card" | `get_card_price history_days=N history_condition="Near Mint"` | Do not also call `card_lookup price_history` - same data. |
| "Is a slab worth grading / PSA pop?" | `graded_lookup kind=price` (needs `externalProductId` + `company`+`grade` or definition id), `kind=psa_pop` | Owned slabs: `list_holdings bucket=graded` already prices them. |
| "Sealed vs singles" | `sealed_lookup kind=search`, then `kind=contents` | contents = components priced individually (`breakUpTotalEur`) vs `sealedPriceEur` and `deltaPct` (an Ascended Heroes ETB broke up ~16% below its sealed price). |
| "How rare is my slab?" | `graded_lookup kind=psa_pop externalProductId=... language_code=en` | One snapshot per print (e.g. unlimited / firstEdition): counts per grade 1..10 and `total`. |
| "Total spend incl. grading, shipping, accessories" | `list_transactions type=cost` + `portfolio_summary` (`generalCostsEur`, cost basis) | Item costs (`manage_transaction add_cost itemId=`) raise that holding's cost basis; general costs stay in `generalCostsEur`. |
| "Cost per card / what did I pay / sales" | `list_transactions` (filters: `itemId`, `externalProductId`, dates, type) | <=100 rows/call, 1000 deep. |
| "Open orders / pre-orders" | `list_orders status=open [kind=preorder]` | ~250 tokens per line. |
| "Where can I trade/buy in person?" | `list_events country=DE game=pokemon` | Europe only; default next 90 days; 252 events in window -> always pass filters. |
| Currency conversion | `get_exchange_rates` (USD -> EUR/GBP...) | 1 call, cache it. |

## Recipes

### A. Portfolio dashboard in 4 calls
1. `portfolio_summary` (account totals).
2. `list_collections`.
3. `portfolio_breakdown groupBy=set limit=15 collectionId=<main>`.
4. `portfolio_breakdown groupBy=top_holdings limit=10 collectionId=<main>`.
Add `portfolio_analytics value_history days=30` for the chart (5 calls, ~7k tokens).

### B. "Give me everything about Pokemon X" (3-4 calls)
1. `search_cards query=X pageSize=250` -> every print (id, set, number, rarity, language).
2. `list_holdings query=X limit=100` -> what is owned (header = totals).
3. Join in memory on `externalProductId`; owned variant/language/condition come from the holding rows.
4. Optional: masterset rule `pokemon=<dex number>` for the missing-slot view (see C).

### C. Completion / missing list (Masterset)
Definition skeleton (`version:2`):
```json
{"version":2,"progressMode":"any_language","rules":{"kind":"group","op":"and","children":[
  {"kind":"condition","field":"catalog","values":["pokemon"]},
  {"kind":"condition","field":"pokemon","values":["54"]},
  {"kind":"condition","field":"language","values":["en"]}]},
 "manualTargets":[],"exclusions":[],"alternativeGroups":[]}
```
- Fields: game, catalog, language, set, series, release_year (`2023` or `2020:2026`), rarity, artist, pokemon (dex id as string), variant, supertype, subtype, type. Option values: `diy_masterset_lookup kind=options catalog=pokemon nameContains=...`.
- `progressMode`: `each_language` (every language is its own goal; slot counts multiply, e.g. 431 slots / 108 cards) vs `any_language` (one language per card is enough; e.g. 72 slots / 39 cards for the English prints of one Pokemon).
- **`preview` writes nothing** and returns totals + the first 20 slots; use it to size a goal before `save`. Max 20 mastersets/account; `delete` needs `confirm:true`.
- Progress counts holdings in **all** portfolios.
- Use `manualTargets` / `add_cards` (<=200 cards/call) as a bulk "wanted list" instead of `add_to_wishlist`.
- `diy_masterset_progress`: `filter` missing|collected|all, `search` by name/number, `pageSize` 10/20/50/100.

### D. Validate a big list of ids (the only server-side existence check)
`manage_diy_masterset preview` with up to 200 `manualTargets`, `progressMode:"any_language"`:
`progress.totalCards` < submitted means some ids do not exist (they are silently dropped). Halve the list to find them.
`firstSlots` (20) also reveals the real variant codes of the first cards.

### E. Post-import audit
1. `list_holdings collectionId=<target> limit=1` -> `totalCount`, `totalQuantity`, `totalValueEur`.
2. `list_holdings ... sort=unit_price_desc limit=20` -> spot-check the most expensive lines (a wrong variant moves price by 10-100x: e.g. reverse holo vs normal).
3. Look for `priceNote`/`isEstimate` on rows = exotic variant or old graded sale; review those first.
4. `list_transactions collectionId=<target> limit=20` -> purchase prices/currency recorded.

### F. Price a shopping list without 1 call per card
- Cards in a masterset: missing slots already carry NM prices (C).
- Cards on a wishlist: `list_wishlist` prices every item + cheapest Buy-It-Now in 1 call (no per-card quota).
- Only cards in neither -> `get_card_price`, <=15 per minute.

## What each analysis tool does NOT do
- `portfolio_summary`, `portfolio_analytics` (both kinds), masterset progress: cannot be scoped to a single portfolio.
- `portfolio_breakdown` caps at 50 rows; `list_holdings` is the paging tool.
- No tool lists cards by rarity/artist/era across the whole catalog except `search_cards` (name + optional rarity) and masterset rules.
- No tool deletes a wishlist entry or a portfolio, or creates a portfolio (create it in the app).
- `value_history` changes with valuation settings (`laneChanges`) - compare across such days with care.
