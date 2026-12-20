# Test log - 2026-12-20

Scope: everything about Psyduck from a TCGCollector export (collection CSV + notes CSV), written only into a sandbox portfolio named `Test`
(created empty in the CollectHolo app: no MCP tool creates portfolios). Other portfolios were only read.
Identifiers (portfolio, order, holding ids) are deliberately omitted.

## Input
- Collection CSV: 8,512 rows total, 395 matching "Psyduck" (424 units, 78 expansions, 13 languages, 5 regions, 46 with notes).
- Lists CSV: `Pokedex` 76 rows, `Psyducks` 239, `Wishlist` 273 (Psyduck-related rows).

## Results

| # | Test | Result |
|---|---|---|
| 1 | `search_cards pageSize=250` / `251` | 250 accepted, 251 rejected by schema. "Psyduck" -> 118 prints in 1 call |
| 2 | `resolve_order_lines` 26 lines / 25 lines | 26 rejected. 25 OK; 3 of 25 top candidates wrong (EX Holon Phantoms -> booster box, EX Sandstorm -> Sandygast, "Scarlet & Violet 151" -> Chinese cards) |
| 3 | `manage_order create` dry run | Writes nothing; does not echo variant/condition |
| 4 | `manage_order create` with variant `1stEdition` | Whole call fails: `Could not create the order lines.` |
| 5 | Same lines minus the bad one, then `add_line` per line | Bisect works; `firstEdition` is the right code |
| 6 | `confirm` 5 lines incl. a partial (1 of 2) | OK; condition `Lightly Played` -> `Light Played`; German card named "Enton" |
| 7 | **49-line order** in one create call + 49-line confirm | OK in 2 calls (+1 `list_orders`, ~12k tokens) |
| 8 | Probe order: fake id, `cosmosHolofoil`, `firstEdition` on a modern card | **All accepted**. Unavailable language -> clear error with `availableLanguages`. Probe order deleted |
| 9 | Graded: PSA 9 + CGC 9 lines with `gradingDefinitionId` | OK -> `bucket: graded`, `grade: "PSA 9 MINT"`; `list_orders` does not show the grade |
| 10 | `manage_holding add` on an existing line | Merges (`is_new:false`, qty 1 -> 3) |
| 11 | `manage_holding add` with `1stEdition` | Fails with generic error (same as #4) |
| 12 | `update` quantity/condition, `set_manual_price`, `add_sale`, `remove` | All OK. Raising quantity records a 0-cost "Inventory adjustment" purchase (excluded from cost basis) |
| 13 | `manage_holding update note=` | Rejected; note only accepted on `add` (stored on the purchase) |
| 14 | 22 parallel `list_holdings` | 15 OK, 7 rejected with `retryAfterSeconds` and scope `mcp_valuation_user_1m` |
| 15 | `portfolio_breakdown` (set / top_holdings), `portfolio_analytics` (per_set / value_history), `portfolio_summary` | Breakdown can be scoped to a portfolio; analytics and summary are account-wide |
| 16 | `list_holdings limit=1 collectionId=...` | Header already contains total count/quantity/value |
| 17 | `get_card_price history_days=30` | ~7k tokens; 20/min and 1000/day bucket |
| 18 | `catalog_lists sets` | 240 EN sets in one call; derived ids matched live ids for 36/36 Psyduck cards |
| 19 | Masterset `preview` with rule `pokemon=54` | 72 slots / 39 cards (any language, EN) with owned flags across all portfolios, nothing saved |
| 20 | Masterset `preview` with `manualTargets` incl. a fake id | Fake id silently dropped -> `totalCards` is an id validator; `firstSlots` capped at 20 |
| 21 | Masterset `save` -> `add_cards` (4 cards incl. a fake) -> `delete` | OK; `changes.added` counts the fake, `totalCards` does not. Temp masterset deleted |
| 22 | `graded_lookup definitions` | 469 rows / 86 KB, no filter |
| 35 | Non-English import: Psyduck JA/KO/ZH (61 lines, 76 units) via `prepare_import.py --variants` -> `manage_order` dry run -> create -> `list_orders` -> confirm in Test | Dry run resolved every name. First confirm failed ("Line has no unit price"), so I deleted the open order and recreated it with `unitPrice:0`; confirm then worked. `list_holdings` shows the right set, language, variant and price for all 61 (a few have no price data: ko `loveBallReverseHolofoil`, ko Remix Bout, ja Start Deck 100 `normal`, zh CSM2DC-052). Lookup-based correction fixed 10 lines (`Normal`->`unlimited` for ecard2_ja-20; `Normal Holo`->`normal` for zh/si_ja-76). TH/ID writes are refused; lookup catalogs `pokemon_ja` (ja/ko/zh-hant) and `pokemon_zh` need native-language names |
| 36 | Aliased/guessed set mappings checked with masterset preview + `list_holdings` (14 more JA/KO/ZH/ZH-Hant lines, 14 cards) | All 14 resolved with correct setName. Preview caught 2 bad guesses: `svp_ja-174` is another card, `mp_tc_ja-007` does not exist (both left out). `CSM2aC-004/159` only have `normal`, so `Normal Holo` was wrong (fixed by hand). zh `PROMO3-189` is set `sp_zh` "S-P Promotional cards"; `CS4DaC` is "Start Deck 100" |
| 37 | `manage_holding add` with `note=` (twice, with and without pricePaid) then `list_transactions` | Note NOT stored either time. `manage_transaction update_purchase notes=` works |
| 38 | 11 parallel cheap reads (`get_exchange_rates`, `list_transactions`) | No rate-limit error (12 calls within seconds). Hourly/daily caps still untested |
| 39 | `search_cards game=onepiece / lorcana` | Work; ids `op-OP13-001` (one result per print, `variantKindCode` `op-normal`, `op-parallelFoil`) and `lor-dlpc-2-elsa-ice-maker` (`lor-foil`). Script is Pokemon-only |
| 40 | Old Japanese cards with no printed number (9 lines, 10 cards): the script picks the set's single card from `--variants` lookups | All 9 resolved with the right set and name (Shining Darkness `dp3_ja-59`, Leaders' Stadium `gym1_ja-21`, Challenge from the Darkness `gym2_ja-36`, Mystery of the Fossils `base3_ja-10`, Rocket Gang `base4_ja-19`, `neo4_ja-26`, `hcg_ja-1`, Unnumbered Promos `miscp_ja-115`). The `miscp_ja-115` normal print has no price of its own: it shows 670 EUR from the standard variant (`isEstimate`), which looks wrong - check by hand |
| 23 | `scripts/prepare_import.py` (Python 3.13) on the full 8,512-row CSV | ~2 s, 6,763 order lines / 6,938 units in 68 batches of 100, 20 validation chunks, est. 225 MCP calls; 148 International rows unmapped with reasons. Psyduck only: 220 lines, 39 distinct ids, est. 17 calls. Output identical to the earlier PowerShell version except Build-A-Bear, now mapped |

### Second session (PRO account)

| # | Test | Result |
|---|---|---|
| 24 | `manage_transaction add_cost` general (`collectionId`) and on a holding (`itemId`) | Both OK; item cost raised that holding's cost basis by exactly the amount (2.20 -> 22.20 EUR) |
| 25 | `update_cost` amount + notes, `delete_cost confirm:true` | OK; deleting an item cost also voided its purchase row |
| 26 | `manage_order unconfirm` (partial receipt) | OK; the holding for that receipt disappeared and the line returned to open |
| 27 | Sealed pre-order (`kind:"preorder"`, `expectedDeliveryDate`) -> `cancel` -> `delete` | OK; order lines accept `sealed-...` ids |
| 28 | `sealed_lookup search` / `contents` | search 3 products; contents: 11 components, break-up value vs sealed price (`deltaPct`) ~ 7k tokens |
| 29 | `graded_lookup price` with `gradingDefinitionId` | 1 call, EUR price + `isEstimate` |
| 30 | `graded_lookup psa_pop` | Per language and print (unlimited / firstEdition / unspecified), counts per grade, ~1.5k tokens |
| 31 | `diy_masterset_lookup kind=options` with `nameContains` | Empty for `pokemon` (the dex id filter field has no option list) |
| 32 | `diy_masterset_lookup kind=cards catalog=pokemon query=Psyduck language=en` | 30 cards in one call with `variants` and `variantLanguages` per card. Discovered `buildABearStamp` |
| 33 | `add_to_wishlist` (1 card) | OK `{added, id, quantity}`. No remove tool: the entry has to be deleted in the app |
| 34 | `manage_holding update note=` / `add note=` | update rejects `note`; add stores it on the purchase |

## Not tested
- Hourly (500) and daily (2000) limits - not approached.
- Importing Japanese / Korean / Chinese prints (ids not derivable offline) and the few exotic variants still unmapped (stamps, prerelease...).
- `sealed_lookup` for other games, `catalog_lists` for other games, `list_events` filters beyond `game`/`limit`.
- Whether write tools count against the global 50/min bucket (assumed, not measured).
