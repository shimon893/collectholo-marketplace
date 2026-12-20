# What the portfolio tools return (tested on a 294-line portfolio)

| Tool | Scope | Gives | Use in report | Cost |
|---|---|---|---|---|
| `list_collections` | account | id + name of each portfolio | resolve the user's portfolio name -> `collectionId` | 1 |
| `list_holdings collectionId=` | **one portfolio** | itemId, externalProductId, name, setName/setId, number, language, variant, condition, qty, unitPriceEur, valueEur, costBasisEur, unrealizedPlEur, `isEstimate`, `priceNote`. Header on every page: `totalCount`, `totalQuantity`, `totalValueEur`, `lane` | **The data source of the report.** Every breakdown is computed offline from it | `ceil(totalCount/100)` (portfolio class, 20/min) |
| `portfolio_breakdown groupBy=set collectionId=` | one portfolio | value + item count per set, **max 50 rows** (it silently truncates; a 63-set portfolio lost 13 sets) | Only a cross-check; do not rely on it | 1 |
| `portfolio_breakdown groupBy=top_holdings` | one portfolio | top N (<=50) holdings | cross-check | 1 |
| `portfolio_summary` | **whole account** (no filter) | total value, counts, value by type, cost basis, P/L | "share of account" only | 1 |
| `portfolio_analytics value_history` | **whole account** | daily value + cost basis + item count | optional "account trend" chart (label it account-wide) | 1 |
| `portfolio_analytics per_set` | whole account, **English cards only**, no sealed/graded | value + count per set id | not useful per portfolio | 1 |
| `catalog_lists kind=sets` | catalog | set id + name only (**no release dates**) | not needed; release years come from `data/set_years.csv` | 1 (big) |

Findings that shape the design
- Only `list_holdings` can be scoped to a portfolio *and* has full detail -> the report is built from its pages; a plan of `ceil(n/100)+1` calls is enough (4 calls for 294 lines).
- Per-portfolio history does not exist; the report shows account history only if asked, clearly labelled.
- Rows are priced per holding (language, variant, condition, estimates): `valueEur` is exactly what the website shows.
- Always verify `sum(valueEur) == totalValueEur` of the header and `len(rows) == totalCount` (the script warns).
- `costBasisEur` is 0 for imported holdings -> P/L is meaningless; the report says so instead of showing +100 %.
- Not available through MCP: release dates, rarity, artist per holding, price history per card (use `get_card_price history_days` sparingly: ~7k tokens each).

# Ideas not yet in the report (extensions)
- **Completion / missing prints** per Pokémon: `search_cards query=<name> pageSize=250` (1 call = all prints) vs. holdings -> "owned 86 of 241 Psyduck prints".
- **Masterset progress** (`manage_diy_masterset` + `diy_masterset_progress`) as a completion bar.
- **Wishlist value** (`list_wishlist`) and "cheapest missing languages".
- **Top movers**: `get_card_price` with 30-day history for the top 10 holdings (10 calls, ~70k tokens - ask first).
- **Sealed / graded sections** when the portfolio has them (`bucket` field; the script treats everything as cards today).
- **Cost & P/L section** when `costBasisEur` is populated; **purchase timeline** from `list_transactions`.
- **Insurance sheet**: top-N list with set/number/condition for sharing with an insurer.
