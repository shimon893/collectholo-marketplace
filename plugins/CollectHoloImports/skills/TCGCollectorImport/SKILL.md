---
name: TCGCollectorImport
description: Use when the user wants to import a TCG Collector (tcgcollector.com) export - the collection CSV ("tcgcollector-collection-*.csv", columns Card name, Card number, Expansion, Card variant, Card language, Card condition, Quantity, TCG region, Price) or the card-notes CSV - into CollectHolo. Converts the CSV offline (0 MCP calls) into validated order batches for any Pokemon card, any language CollectHolo can write (EN/DE/FR/IT/ES/PT/JA/KO/ZH/ZH-Hant), then hands them to the MPCoptimization pipeline. Load MPCoptimization first for the MCP rules.
---

# TCGCollectorImport - TCG Collector CSV -> CollectHolo

Importer skill #1 of the `CollectHoloImports` plugin. It knows the **TCG Collector file format and naming**; everything
about *talking to the MCP* (limits, batching, validation, confirm flow, safety) is in the `MPCoptimization` skill and is not repeated here.
Other apps get their own importer skill with the same shape (offline script -> `batches/*.json` + `validate/*.json` -> MPCoptimization pipeline).

## When to use / not use
- Use: any TCG Collector CSV, whole collection or a filtered part (a card name, a set).
- Not for: other apps' exports (use their importer skill), single cards (`manage_holding add`), photos/free text (MPCoptimization section 3).
- Only Pokemon is covered (TCG Collector is Pokemon-only).

## Workflow

**0. Ask once:** target portfolio (a sandbox first if the user is unsure), currency for the order, whether CSV `Price` should become cost (default **no**: it is a market price, not what the user paid), and confirm the condition mapping (`references/tcgcollector-mapping.md`: HP/Damaged -> Poor, MP -> Played).

**1. Offline prep (0 calls)** - Python 3.8+, standard library only, never contacts CollectHolo:
```text
python scripts/prepare_import.py --csv <file> [--name-regex <card name regex>] [--region All] --out out --batch-size 50
```
Outputs in `out/`: `batches/batch-NNN.json` (ready `lines` for `manage_order create`), `validate/validate-NNN-<catalog>.json`
(<=200 `manualTargets` per masterset preview, one set of files per catalog), `distinct-ids.txt`, `graded.json`, `unmapped.csv` (with reasons),
`summary.json` (lines, units, batches, estimated MCP calls). Show `summary.json` and the unmapped reasons to the user now.
No Python? Apply `references/tcgcollector-mapping.md` yourself.

**2. Validate (1 call per 200 ids + 1 per Pokemon)** - exactly the MPCoptimization Step 3. Then re-run the script with the lookups so it can fix and flag lines:
```text
diy_masterset_lookup kind=cards catalog=pokemon_ja query=<native name> language=ja   (save each JSON result to a file)
python scripts/prepare_import.py ... --variants ja.json zh.json
```
With `--variants` the script (a) switches `normal`<->`unlimited` when the catalog says so, (b) maps CSV `Normal Holo` to the card's single `normal` print and `Reverse Holo` to the card's single named reverse variant, (c) moves print/language combinations the catalog lacks into `unmapped.csv`, (d) resolves sets that print **no card number** (old Japanese) when the lookup has exactly one card in that set, and (e) writes `corrections.csv` listing every change. Review it.
Use the preview's `name`/`setName` to confirm every alias-mapped id is the card you expect.

**3. Import** - MPCoptimization Steps 4-7 for each batch (dry run, create, `list_orders`, confirm, verify). Give every line `unitPrice` (script output has none unless `--use-price-as-cost`: add `0`).

**4. Unmapped rows** - read `references/unmapped-playbook.md`; resolve by lookup/search, or hand the list to the user. Do not guess ids or variants.

**5. Notes CSV** (`tcgcollector-card-notes-*.csv`, column `Note`): one note = one MCP call (`manage_transaction update_purchase notes=`; `manage_holding add note=` is silently ignored). Import only notes the user wants; match them to holdings by card + set + number first.

## Language support
| CSV language | Ids derived | Catalog | Write |
|---|---|---|---|
| English, German, French, Italian, Spanish, Portuguese | `<setId>-<n>` (same id, `languageCode` differs) | `pokemon` | yes |
| Japanese | `<xx_ja>-<n>-JA` | `pokemon_ja` | yes |
| Korean | same JA set id, `-KO` | `pokemon_ja` | yes (ko prints exist only for some cards: use `--variants`) |
| Chinese (T) | `<xx_tc_ja>-<nnn>-ZHT`, or JA set id + `-ZHT` for recent sets | `pokemon_ja` | yes |
| Chinese (S) | `<ZHSET>-<number as printed>-ZH` | `pokemon_zh` | yes |
| Thai, Indonesian | - | `pokemon_th`, `pokemon_id` | **no**: MCP refuses writes; rows go to `unmapped.csv` as `not-writable-via-mcp` |
| Dutch, Polish | - | - | not derived; `unmapped.csv` |

## Files
- `scripts/prepare_import.py` - the converter. `ALIAS` (expansion names) and `ALIAS_LANG` (per-language names, `id:<SETID>` forces a set that `catalog_lists` lacks) are the places to extend.
- `references/tcgcollector-mapping.md` - CSV columns, expansion-name aliases, variant labels, conditions, graded slabs.
- `references/unmapped-playbook.md` - every `unmapped.csv` reason and what to do.
- `../MPCoptimization/data/sets.csv` - CollectHolo set ids (shared by all importers); refresh with `catalog_lists kind=sets` when sets are missing.
- `../MPCoptimization/references/collectholo-ids-and-variants.md` - CollectHolo-side id/variant/grade rules.
