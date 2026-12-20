# CollectHolo MCP - limits and costs

Discovered 2026-12-20 against the live server (`https://www.collectholo.com/api/mcp`) with a 40-minute
test run in a throwaway portfolio. "Schema" = enforced by the tool's input schema (rejected before the call runs).
"Observed" = measured. "Documented" = stated in the server's own instructions, not re-measured.

## Rate limits

| Scope | Limit | Source |
|---|---|---|
| Every MCP call, per user | 50 / minute, 500 / hour, 2000 / day | Given by the account owner |
| Portfolio tools: `list_holdings`, `portfolio_summary`, `portfolio_breakdown`, `portfolio_analytics`, `list_wishlist`, `list_wishlists`, `resolve_order_lines` | 20 / minute (shared bucket) | Documented; **observed**: 22 parallel `list_holdings` -> 7 rejected |
| Single-price lookups: `get_card_price`, `card_lookup` (detail and price_history), `graded_lookup price`, `sealed_lookup detail/contents` | 20 / minute (shared) and **1000 / day** | Documented |
| Rejection shape | `{"error":"Rate limit exceeded. Try again in 4s. Wait for the reset instead of retrying...","retryAfterSeconds":4,"scope":"mcp_valuation_user_1m"}` | Observed |

Observed: the minute window is rolling (earlier calls in the same minute counted). Write tools
(`manage_order`, `manage_holding`, `manage_transaction`, `manage_diy_masterset`) never hit a limit in
~80 write calls; they presumably count towards the global 50/min only.

## Item caps per tool

| Tool | Input cap | Output cap | Notes |
|---|---|---|---|
| `search_cards` | `pageSize` <= **250** (251 rejected), `page` <= 1000, `query` <= 200 chars | up to 250 cards/page | `totalCount` tells if more pages exist. 1 query for a popular Pokemon returned all ~**120** prints (EN/JA/ZH...). ~85 tokens per card. Results have **no variants and no prices**. |
| `resolve_order_lines` | `lines` <= **25** (26 rejected), each <= 300 chars; `limit` (candidates per line) <= **10** | 1..10 candidates per line | Fuzzy. Pass `game` for non-Pokemon. Takes `lang` for en/de/it/ja/zh. |
| `list_holdings` | `limit` <= **100**, `offset` <= 50 000 | 100 holdings/page | Header gives `totalCount`, `totalQuantity`, `totalValueEur` for the **whole filter** even with `limit=1`. Filters: `query`, `setId`, `game`, `bucket`, `languageCode`, `minUnitPriceEur`, `maxUnitPriceEur`, `collectionId`; sort: value_desc/asc, unit_price_desc, name_asc, added_desc. ~190 tokens per holding. |
| `portfolio_breakdown` | `limit` <= **50** | <= 50 rows | `groupBy` set or top_holdings; optional `collectionId`. |
| `portfolio_analytics` | `days` <= 3650 | per_set: **all sets**, no cap (~60 sets = 4k tokens); value_history: ~130 tokens/day | **Account-wide**; no `collectionId`. |
| `portfolio_summary` | - | 1 object | Account-wide. |
| `list_transactions` | `limit` <= 100, `offset` <= 999 (1 000 rows deep) | | Narrow with `dateFrom/dateTo`, `itemId`, `externalProductId` to reach old rows. |
| `list_orders` | `limit` <= 100 | all lines of each order | ~250 tokens per line. Use `status=open` + `limit=1` right after creating. |
| `manage_order create / add_line` | `lines` <= **100** | `{orderId, lines}` only | `quantityOrdered` <= 9999 per line. Dry run (no `confirm`) echoes id/qty/price but not variant/condition. 49 lines in one call: fine. |
| `manage_order confirm` | `confirmLines` <= **100** | `{confirmed, lines}` | `receiveQuantity` <= 99 999. |
| `manage_holding` | **1 card per call**; `quantity` <= 999 on add, `newQuantity` <= 99 999, `note` <= 500 | | Merges into an existing identical holding. |
| `manage_transaction` | 1 record per call; `quantity` <= 99 999; `notes` <= 1000 | | Costs need PRO. |
| `add_to_wishlist` | **1 product per call**, `quantity` <= 999 | | No remove tool -> irreversible via MCP. |
| `get_card_price` | 1 product; `history_days` <= 365 | 30-day history = **~7k tokens** | |
| `card_lookup` | 1 card; `days` <= 365 (default 90) | detail ~1.5k tokens | `detail.cardmarket.prints[].variantKindCode` = valid variants. |
| `graded_lookup definitions` | no filter | **469 rows, 86 KB** (~25k tokens) | Cache ids (see mapping reference). |
| `sealed_lookup search` | `pageSize` <= 100, `page` <= 100 | | |
| `catalog_lists sets` | no paging | English Pokemon: ~240 sets, ~6k tokens | `includeChinese/includeJapanese=false` to shrink. Some sets have `id: null` (cannot be addressed by derivation). |
| `list_events` | `limit` <= 100 | | Europe only, default window today..+90d. |
| `diy_masterset_lookup kind=cards` | `query` >= 2 chars | all matching cards (~30 cards per popular Pokemon, ~250 tokens each) | Authoritative `variants` + `variantLanguages` per card. The best variant/language validator. `kind=options` returns nothing for the `pokemon` dex field. |
| `manage_transaction add_cost` (PRO) | 1 cost per call | | General cost (`collectionId`) or per-holding (`itemId`); identical cost within 10 min needs `confirm:true`. |
| `sealed_lookup kind=contents` | 1 product | ~7k tokens | Components + break-up value vs sealed price. Counts toward the 20/min single-price bucket. |
| `graded_lookup kind=psa_pop` | 1 card | ~1.5k tokens | Per language and print, counts per grade. |
| `list_diy_mastersets` | max **20 mastersets** per account | | `includeDefinitions` adds full definitions. |
| `manage_diy_masterset` | `cards` <= **200** per add/remove/exclude call; definition <= 5 nesting levels, <= 100 conditions | `firstSlots` shows only **20 slots** | Saves wait up to ~25 s; call again with the same args if not ready. Fake card ids count in `changes.added` but not in `totalCards`. |
| `diy_masterset_progress` | `pageSize` in {10, 20, 50, 100} | | `filter` missing/collected/all, `search`. |

## Token cost cheat-sheet (observed)

| Call | ~tokens |
|---|---|
| `search_cards` 118 cards | 10 000 |
| `list_orders` 49 lines | 12 000 |
| `list_holdings` 100 rows | 19 000 |
| `resolve_order_lines` 25 lines, limit 2 | 5 000 |
| `catalog_lists sets` (EN) | 6 000 |
| `portfolio_analytics per_set` | 4 000 |
| `get_card_price` + 30 d history | 7 000 |
| `card_lookup detail` | 1 500 |
| `graded_lookup definitions` | 25 000 |
| `manage_*` writes | < 300 |

## Planning formulas

- Import N order lines (<=100/batch): `3 * ceil(N/100)` calls (create, list_orders, confirm) + `ceil(distinct_ids/200)` validation calls.
- Same N via `manage_holding add`: **N calls** -> capped at 500 lines/hour by the hourly limit.
- Wishlist of N cards: `add_to_wishlist` = N calls; Masterset `add_cards` = `ceil(N/200)` calls.
- Full-collection read of H holdings: `ceil(H/100)` calls on a 20/min bucket -> `ceil(H/100)/20` minutes minimum.
- Safe pacing: <= 15 calls/min on any 20/min tool; <= 40/min overall; on `retryAfterSeconds` sleep that long once.
