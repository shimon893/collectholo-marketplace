# CollectHolo plugin marketplace

Plugins that make AI assistants good at [CollectHolo](https://www.collectholo.com) (trading card collection tracker) through its MCP server
`https://www.collectholo.com/api/mcp`.

| Plugin | What it gives you |
|---|---|
| **CollectHoloImports** | Skill **MPCoptimization**: plans every CollectHolo MCP job (bulk import, card recognition, price checks, collection analysis) so it needs the fewest calls and stays inside the rate limits. Also wires up the MCP server. |

## Install (Claude Code)

```text
/plugin marketplace add shimon893/collectholo-marketplace
/plugin install CollectHoloImports@collectholo-marketplace
```

The plugin registers the MCP server `collectholo` (HTTP). Sign in to CollectHolo the first time via `/mcp`.
Local checkout: `/plugin marketplace add C:\path\to\collectholo-marketplace`.
Validate manifests: `claude plugin validate .`

The skill is invoked automatically for any CollectHolo MCP task; you can also call it explicitly as `CollectHoloImports:MPCoptimization`.

## Repository layout

```text
.claude-plugin/marketplace.json            marketplace catalog
plugins/CollectHoloImports/
  .claude-plugin/plugin.json               plugin manifest
  .mcp.json                                collectholo MCP server (http)
  skills/MPCoptimization/
    SKILL.md                               decision rules + import pipeline + gotchas
    references/limits.md                   every limit and token cost, tool by tool
    references/id-and-variant-mapping.md   TCGCollector -> CollectHolo ids, variants, conditions, grades
    references/analysis-playbook.md        "how to ask" for collection analysis
    scripts/prepare_import.py              offline CSV -> order batches + id-validation chunks (0 MCP calls)
    data/sets.csv                          Pokemon set id <-> name <-> lang (en, ja, zh, zh-hant; from catalog_lists)
docs/test-log.md                           what was tested in the sandbox portfolio and the results
```

---

## MCP limits (measured 2026-12-20)

### Rate limits
| Scope | Limit |
|---|---|
| All MCP calls per user | **50 / minute, 500 / hour, 2000 / day** |
| Portfolio tools (`list_holdings`, `portfolio_summary`, `portfolio_breakdown`, `portfolio_analytics`, `list_wishlist(s)`, `resolve_order_lines`) | **20 / minute** |
| Single-price lookups (`get_card_price`, `card_lookup`, `graded_lookup price`, `sealed_lookup detail/contents`) | **20 / minute and 1000 / day** |

Hitting a limit returns `{"error":"Rate limit exceeded. Try again in 4s...","retryAfterSeconds":4,"scope":"mcp_valuation_user_1m"}`; nothing is lost, wait and continue.
Test: 22 parallel `list_holdings` -> 15 accepted, 7 rejected.

### Items per call
| Tool | Items in | Items out |
|---|---|---|
| `search_cards` | page size **250**, 1000 pages | 250 cards (118 Psyduck prints in one call) |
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
| `catalog_lists sets` | - | ~240 EN Pokemon sets in one call |
| DIY Mastersets per account | 20 | |

Full table, token costs and planning formulas: [`references/limits.md`](plugins/CollectHoloImports/skills/MPCoptimization/references/limits.md).

### What this means
- **Best bulk-add path** = `manage_order` (create 100 lines) -> `list_orders` (get line ids) -> `manage_order confirm` (100 lines): **3 calls per 100 cards** versus 100 calls with `manage_holding`.
  A full 6,900-unit TCGCollector export = ~220 calls; single adds would exceed the 500/hour cap after 500 cards.
- **Best bulk-recognition path** = derive the id offline (`<setId>-<number>`) from one `catalog_lists` call (or the bundled `sets.csv`), validate up to 200 ids per call with a masterset preview, search only what cannot be derived.
- **Best "wishlist" path** for many cards = DIY Masterset `add_cards` (200/call), not `add_to_wishlist` (1/call).
- **Per-portfolio totals are free**: `list_holdings collectionId=... limit=1` returns count, quantity and value in its header.

### Surprises worth knowing
1. The server **validates only the language** (clear error with `availableLanguages`). It accepts **fake product ids and invalid variants silently**, creating ghost holdings. An invalid-format variant (`1stEdition`) fails the entire batch with a generic error. The skill validates before writing.
2. Old WOTC/Neo/Gym cards use `unlimited` / `firstEdition` / `wStamp`, never `normal`.
3. `resolve_order_lines` is fuzzy and often wrong on set names ("EX Sandstorm" -> Sandygast, "Scarlet & Violet 151" -> Chinese cards). Verify every candidate.
4. `portfolio_summary`, `portfolio_analytics` and Masterset progress are account-wide, not per portfolio.
5. Several outputs are token bombs (`list_orders` 250 tokens/line, `get_card_price` + 30-day history 7k, `graded_lookup definitions` 25k).
6. No tool creates a portfolio, deletes a wishlist entry, or deletes a holding's history; `remove` zeroes the holding.

---

## Development
- Test only in a sandbox portfolio (this repo's tests used a portfolio named `Test`). Never run destructive actions against real portfolios.
- `scripts/prepare_import.py` needs only Python 3.8+ (standard library, any OS); it never contacts CollectHolo.
  `python prepare_import.py --csv collection.csv --name-regex Psyduck --out out --batch-size 50`
  (`--use-price-as-cost` imports the CSV price as unit cost - it is a market price, off by default).
- Refresh `data/sets.csv` when new sets appear: `catalog_lists kind=sets` (JA + ZH included; the output is large and is saved to a file - parse it with a script).
- **Languages:** EN/DE/FR/IT/ES/PT share the English ids. JA/KO/ZH/ZH-Hant are derived too (`<jaSetId>-<n>-JA`, Korean = JA set id + `-KO`, ZH-Hant = `<..._tc_ja>-<n>-ZHT`, ZH = `<ZHSET>-<n>-ZH`; the server rewrites the suffix from `languageCode`). **Thai and Indonesian cannot be written** through the MCP ("This game is not available through this interface right now"). Old Japanese sets can use ids that do not equal the printed number, so pass saved `diy_masterset_lookup kind=cards` results via `--variants` to check them.
- `.gitignore` excludes `sample_data/`, `out/` and all CSVs except the bundled set list, so personal collection exports are never committed.

## Publishing changes
```powershell
git add -A
git commit -m "<message>"
git push
```
Run `claude plugin validate .` before pushing. Bump `version` in `plugin.json` and `marketplace.json` when behaviour changes so installed copies update.

## Known gaps / next
- Japanese / Korean / Chinese ids are not derived offline (search by name once per Pokemon, match in memory).
- Variant codes for some exotic prints (expansion stamps, prerelease, Holiday Calendar...) are unknown; the script reports them as unmapped. Look them up per card with `diy_masterset_lookup kind=cards`.
- Other TCGs (One Piece, Lorcana...) share the tools (`game=`) but have no id-derivation data yet.
- Wishlist-via-masterset was verified only for create / add / delete on a temporary masterset.

License: MIT
