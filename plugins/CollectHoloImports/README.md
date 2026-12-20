# CollectHoloImports

Claude Code plugin for working with the CollectHolo MCP (`https://www.collectholo.com/api/mcp`) without burning its rate limits.
It does not register its own MCP server; it uses the CollectHolo connector added in claude.ai. It ships:

| Skill | Role |
|---|---|
| **MCPOptimization** | MCP know-how: limits, batching, validation, bulk write pipeline, recognition, analysis, safety (app-agnostic) |
| **TCGCollectorImport** | Import TCG Collector CSV exports (collection, notes) offline-first, then via the MCPOptimization pipeline |
| **PortfolioReportExport** | Build a single-file HTML report (insights + breakdowns) of one portfolio; output folder chosen by the user |

More importer skills (one per source app) are planned; each keeps its own file format and naming rules and reuses `MCPOptimization`.

Setup: add the CollectHolo connector in claude.ai (Settings > Connectors), then install this plugin from the marketplace.
Privacy: the plugin only talks to `www.collectholo.com` through the MCP you sign in to; the bundled scripts run locally and send nothing anywhere.

---

## MCP limits (measured 2026-12-20; may change)

### Rate limits
| Scope | Limit |
|---|---|
| All MCP calls per user | **50 / minute, 500 / hour, 2000 / day** |
| Portfolio tools (`list_holdings`, `portfolio_summary`, `portfolio_breakdown`, `portfolio_analytics`, `list_wishlist(s)`, `resolve_order_lines`) | **20 / minute** |
| Single-price lookups (`get_card_price`, `card_lookup`, `graded_lookup price`, `sealed_lookup detail/contents`) | **20 / minute and 1000 / day** |

Hitting a limit returns `{"error":"Rate limit exceeded. Try again in 4s...","retryAfterSeconds":4,"scope":"mcp_valuation_user_1m"}`; nothing is lost, wait and continue.
Test: 22 parallel `list_holdings` -> 15 accepted, 7 rejected. The hourly and daily caps were not exhausted in testing.

### Items per call
| Tool | Items in | Items out |
|---|---|---|
| `search_cards` | page size **250**, 1000 pages | 250 cards (one call returned all ~120 prints of a Pokémon) |
| `resolve_order_lines` | **25** text lines, up to 10 candidates each | |
| `list_holdings` | - | **100** per page, offset up to 50 000 |
| `portfolio_breakdown` | - | **50** rows |
| `manage_order create / add_line` | **100** lines per call | |
| `manage_order confirm` | **100** lines per call | |
| `manage_holding add` | **1** card per call (qty up to 999) | |
| `manage_transaction` | 1 record per call | |
| `add_to_wishlist` | **1** card per call (no remove tool) | |
| `manage_diy_masterset add_cards` | **200** cards per call | `firstSlots` = 20 |
| `diy_masterset_progress` | - | page size 10 / 20 / 50 / 100 |
| `list_transactions`, `list_orders`, `list_events` | - | 100 per call (transactions: 1000 rows deep) |
| `get_card_price` / `card_lookup` | 1 product per call | history up to 365 days |
| `graded_lookup definitions` | - | 469 rows, 86 KB, no filter |
| `catalog_lists sets` | - | large (hundreds of sets, saved to a file) |
| DIY Mastersets per account | 20 | |

Full table, token costs and planning formulas: [`skills/MCPOptimization/references/limits.md`](skills/MCPOptimization/references/limits.md).

### What this means
- **Best bulk-add path** = `manage_order` (create 100 lines) -> `list_orders` (get line ids) -> `manage_order confirm` (100 lines): **3 calls per 100 cards** versus 100 calls with `manage_holding`. A 6,900-unit collection is ~220 calls; single adds would exceed the 500/hour cap after 500 cards.
- **Best bulk-recognition path** = derive ids offline from the bundled set list, validate up to 200 ids per call with a masterset preview, search only what cannot be derived.
- **Best "wishlist" path** for many cards = DIY Masterset `add_cards` (200/call), not `add_to_wishlist` (1/call).
- **Per-portfolio totals are free**: `list_holdings collectionId=... limit=1` returns count, quantity and value in its header.

### Surprises worth knowing
1. The server **validates only the language**. It accepts **fake product ids and invalid variants silently**, creating ghost holdings; a malformed variant (`1stEdition`) fails the entire batch with a generic error. The skills validate before writing.
2. Old WOTC/Neo/Gym cards use `unlimited` / `firstEdition` / `wStamp`, never `normal`.
3. `resolve_order_lines` is fuzzy and often wrong on set names. Verify every candidate.
4. `portfolio_summary`, `portfolio_analytics` and Masterset progress are account-wide, not per portfolio.
5. Several outputs are token bombs (`list_orders` ~250 tokens/line, `get_card_price` + 30-day history ~7k, `graded_lookup definitions` ~25k).
6. An order line needs `unitPrice` (0 is fine) or the confirm fails; an open order cannot be edited line by line.
7. `manage_holding add note=` is ignored; notes go through `manage_transaction update_purchase`.
8. Thai and Indonesian cards can be read but not written; Japanese, Korean and Chinese can.
9. No tool creates a portfolio, removes a wishlist entry, or erases a holding's history; `remove` zeroes the holding.

License: MIT (see repository root).
