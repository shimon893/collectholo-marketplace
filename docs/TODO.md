# To do, changes and notes

Working list for the CollectHoloImports plugin. Newest information first. Everything here was learned
while testing against the sandbox portfolio **Test** with the Psyduck sample data.

## Changes so far

| Commit | What |
|---|---|
| `e7a2563` | Marketplace + plugin + skill `MPCoptimization`, limits documented, PowerShell importer |
| `8dce9e0` | Importer ported to Python, PRO features tested (costs, unconfirm, cancel/delete, sealed, graded, wishlist, mastersets), docs updated |
| `92c94e5` | JA / KO / ZH / ZH-Hant import (`data/sets.csv`, per-catalog validation files, `--variants` catalog check, `corrections.csv`); live import of 61 lines / 76 cards into Test |
| next | Per-language set aliases (`ALIAS_LANG`), fix: an exact name in another language no longer blocks the English alias; this file |

## Open items (priority order)

1. **Verify the newest alias mappings live.** `ALIAS_LANG` and the alias-order fix mapped 10 more Psyduck lines
   (296 lines now, was 286). They are guesses until checked: Shining Synergy (Shower) = (Bath), Trainer's Pokemon Happy Set,
   zh-Hant promo sets, Scarlet & Violet 151 for Japanese. Run `diy_masterset_lookup kind=cards` for those cards, pass the
   result with `--variants`, then import into Test.
2. **Still unmapped (24 groups, about 35 rows for Psyduck).** Need a manual or `search_cards` lookup:
   - Korean/zh-Hant prints of English-only sets (Ascended Heroes, Destined Rivals, Astral Radiance, Evolving Skies, Unified Minds):
     probably no such catalog set. Check `search_cards lang=ko`.
   - `Scarlet & Violet 151` (zh, zh-Hant) and `Collect 151` (151C1-C4 are four different sets: pick by card number).
   - `Primordial Arts (Overgrow)`, `Detective Pikachu Movie Special Pack`, `Sun Collection`, `Trainer Battle Decks`,
     `Miscellaneous Decks/Promos`, `Team Rocket` (ja), `Start Deck 100` (zh), `Sword & Shield Promos` (zh),
     `Golduck BREAK + Palkia-EX Battle Deck` (ko), McDonald's 2018 (French), Topps Series 1.
3. **Variant-unmapped rows**: `Expansion Stamp Holo`, `Detective Pikachu Stamp`, `Jumbo Size`, `1999-2000 Copyright`,
   `Normal (Mewtwo 16)`. Add codes once the real `variantKindCode` is known from `diy_masterset_lookup`.
4. **Five lines held back from the live non-English import** because no catalog data was fetched:
   `xyf_ja-1`, and Korean `sv9a_ja-22`, `sv9a_ja-71`, `swsh10p_ja-16`, `swsh6k_ja-9`.
5. **Notes import**: the notes CSV is only attachable through `manage_holding add note=` (one card per call) or
   `manage_transaction update_purchase notes`. Not tested at scale; consider only importing notes for high-value cards.
6. **Rate limits not exhausted**: the hourly (500) and daily (2000) limits were never approached, and it is unknown whether
   write calls count toward the 50/min cap. Test with a controlled loop of cheap reads.
7. **Other games** (One Piece, Lorcana, ...) share the tools but the script is Pokemon-only.
8. **Condition mapping** (NM, LP, MP -> Played, HP and Damaged -> Poor) is a judgement call. Ask the user once.
9. **Large-collection run**: the full 8,512-row CSV gives 8,136 lines in about 517 MCP calls (about 12 minutes at 50/min,
   but `list_orders` costs about 250 tokens per line). Consider a streaming helper that writes `confirmLines` for the
   `list_orders` output so the model does not retype 100 ids.
10. **Plugin hygiene**: `claude plugin validate` warns about the CamelCase plugin name and a missing icon / privacy URL.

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
