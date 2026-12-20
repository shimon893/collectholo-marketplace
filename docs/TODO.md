# To do, changes and notes

Working list for the CollectHoloImports plugin. Newest information first. Everything here was learned
while testing against the sandbox portfolio **Test** with the Psyduck sample data.

## Changes so far

| Commit | What |
|---|---|
| `e7a2563` | Marketplace + plugin + skill `MPCoptimization`, limits documented, PowerShell importer |
| `8dce9e0` | Importer ported to Python, PRO features tested (costs, unconfirm, cancel/delete, sealed, graded, wishlist, mastersets), docs updated |
| `92c94e5` | JA / KO / ZH / ZH-Hant import (`data/sets.csv`, per-catalog validation files, `--variants` catalog check, `corrections.csv`); live import of 61 lines / 76 cards into Test |
| `25da751` | Per-language set aliases, alias-order fix, this file |
| `297f36d` | Verified aliases live, id overrides, zh-Hant fallback, build_confirm, notes finding |
| next | Numberless old JA cards resolved from lookups (+10 cards in Test); docs | Verified aliases live (+14 cards), `ALIAS_LANG` `id:` overrides, zh-Hant fallback to JA ids, reverse-holo fix, `build_confirm.py`, notes finding |

## Open items (priority order)

Done in this round (2026-12-20): items 1-6 of the previous list.
1. Alias mappings verified live (14 lines, one preview + one import). Two guesses were wrong and dropped.
2. Resolved by card number via `diy_masterset_lookup`: Sun Collection (`sm1s_ja-12`), Trainer Battle Decks (`smk_ja-1`),
   Primordial Arts Overgrow (`CS3aC-024`), Start Deck 100 zh (`CS4DaC-076`), S&S promos zh (`PROMO3-189`), SV151 zh-Hant (`sv2a_ja-175-ZHT`), BW promos (`bwp_ja-167`).
3. Variants: `Normal Holo` on a card with one print -> 
ormal`; `Reverse Holo` -> the single named reverse variant. Stamps etc. still open (below).
4. The five held-back lines were verified by lookup and imported earlier in the round.
5. Notes tested (see notes). Rate limits: 12 rapid reads fine. Other games: search works, script not ported.
6. `scripts/build_confirm.py` added.

Still open:
- **Unmapped Psyduck rows (about 30; the old numberless ja cards are now imported)**: Collect 151 zh (4 sets 151C1-C4 all have `054`: ask the user which box), SV151 zh (`151C-054`?), Ascended Heroes / Destined Rivals /
  Astral Radiance / Evolving Skies ko and Unified Minds zh/zh-Hant (no such catalog set: try `search_cards lang=ko`), Detective Pikachu Movie Special Pack ko
  (maybe `smp2_ja-9/10` but variants differ), Golduck deck ko (not available in ko), Team Rocket ja and 6 old ja cards without a number
  (
eo4_ja-26`, `base3_ja-10`, `gym1_ja-21`, `hcg_ja-1`...: need a name+set lookup), McDonald's 2018 FR, Topps Series 1, zh SV promo 479 (Mirror Reverse Holo).
- **Variant codes still unknown**: `Expansion Stamp Holo`, `Detective Pikachu Stamp`, `Jumbo Size`, `1999-2000 Copyright`, `Normal (Mewtwo 16)`, zh `Normal (Gyarados [1])` (guideNumber1?).
- `list_orders` still returns every line (about 250 tokens each); only the confirm payload got shorter. Ask for a server-side filter if CollectHolo adds one.
- Hourly (500) and daily (2000) limits never exhausted; whether writes count towards 50/min unknown.
- Port the importer to other games (ids `op-OP13-001`, `lor-...`, variants `op-parallelFoil`, `lor-foil`).
- Ask the user once to confirm the condition mapping (HP/Damaged -> Poor, MP -> Played).
- Plugin hygiene: CamelCase name warning, icon / privacy URL.
## Manual clean-up for the user

- Delete the test wishlist entry (Psyduck sv3pt5-54, reverse holo, wishlist "Main"): the MCP has no remove tool.
- The Test portfolio holds sandbox Psyduck data (about 120 holdings). Delete it in the app when no longer needed.

## Notes and surprises (new since the first README)

- The server validates only the language. Fake or malformed product ids create ghost holdings, so validate ids first
  (masterset preview with up to 200 `manualTargets`; compare `totalCards`).
- A confirm fails with `Line has no unit price` unless every order line carries `unitPrice` (use `0` for no cost basis).
  An open order cannot be edited by line; delete it (`action=delete`) and create it again.
- Id suffix per language is rewritten by the server from `languageCode`: ja `-JA`, ko `-KO` (Korean uses the Japanese set id),
  zh-Hant `-ZHT` (sets `*_tc_ja`), zh `-ZH`. Masterset/lookup `cardId`s have no suffix.
- Thai and Indonesian: lookup works (`pokemon_th`, `pokemon_id`) but writes are refused with "game not available through this interface".
- `diy_masterset_lookup` for `pokemon_ja` / `pokemon_zh` needs native names (コダック, 可达鸭); English returns nothing.
- Old Japanese sets may use ids that do not equal the printed number (`base3_ja-10` is card 54).
- Several prints have no price yet (shown with `priceNote`); they still import correctly.
- Never commit personal exports: `sample_data/`, `out/` and CSVs are in `.gitignore`. Commits use the GitHub no-reply address.

