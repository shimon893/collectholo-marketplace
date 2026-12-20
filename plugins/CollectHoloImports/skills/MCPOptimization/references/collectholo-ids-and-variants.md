# CollectHolo ids, variants, conditions, grades (source-independent)

How a card is identified on the CollectHolo side. Importer skills translate their app's data into these values.

## externalProductId

| Catalog | Pattern | Examples |
|---|---|---|
| English/Western (en, de, fr, it, es, pt) | `<setId>-<number>`; number without leading zeros, non-numeric kept | `sv3pt5-54`, `base5-65`, `smp-SM199`, `mep-7` |
| Japanese | `<setId>_ja-<n>-JA` | `sv2a_ja-54-JA`, `m2a_ja-199-JA` |
| Korean | JA set id + `-KO` | `sv2a_ja-54-KO` |
| Traditional Chinese | `<xx>_tc_ja-<nnn>-ZHT`; recent sets reuse JA ids | `ac1b_tc_ja-007-ZHT`, `sv2a_ja-175-ZHT` |
| Simplified Chinese | `<CODE>-<number as printed>-ZH` (padding kept, Gem Pack `CBB7C-03-01-ZH`) | `CSV10C-043-ZH`, `CS3aC-024-ZH` |
| Thai / Indonesian | `<xx>_th-n`, `<xx>_id-n` | readable; **not writable** |

- The server **rewrites the suffix from `languageCode`**, so a wrong suffix is harmless; a wrong *base* id is not (fake ids create ghost holdings).
- Western translations of an English card keep the same id; only `languageCode` changes. An unavailable language returns `{"code":"language_unavailable","availableLanguages":[...]}`.
- Masterset / `diy_masterset_lookup` `cardId`s have **no suffix** (`sv2a_ja-54`, `CSV10C-043`). Catalogs: `pokemon` (en,de,it,fr,es,pt), `pokemon_ja` (ja, ko, zh-hant), `pokemon_zh` (zh), `pokemon_th`, `pokemon_id`, plus other games.
- Old Japanese sets: the id number can differ from the printed number (`base3_ja-10` = no. 54, `gym1_ja-21` = Misty's Psyduck no. 54).
- Set ids come from `catalog_lists kind=sets` (bundled copy: `data/sets.csv`, columns id,name,lang). Sets with `id: null` cannot be derived.
- Other games use their own id styles (`op-OP13-001`, `lor-dlpc-2-elsa-ice-maker`); `search_cards game=` returns them.

## Variants (`variantKindCode`)
The server stores any string you send. Valid codes per card come from `diy_masterset_lookup kind=cards` (`variants`, `variantLanguages`) or `card_lookup detail` -> `cardmarket.prints[].variantKindCode`.

| Code | Where |
|---|---|
| `normal`, `reverseHolofoil`, `holofoil` | modern sets |
| `energyReverseHolofoil`, `loveBallReverseHolofoil`, `masterBallReverseHolofoil`, `pokeBallReverseHolofoil` | named reverse holos (Poke Ball by pattern; others unverified) |
| `unlimited`, `firstEdition`, `wStamp` | WOTC / Neo / Gym / old JA: there is no `normal` |
| `playPokemonStamp`, `playPokemonStampHolofoil`, `buildABearStamp` | stamp prints |
| `guideNumber1`, `guideNumber1Holofoil` | some Chinese sets |
| `finishUnverified` | Traditional Chinese prints without verified finish |
| Promos | usually one print only (`basep-20` `normal`, `mep-7` `holofoil`) |
| One Piece `op-normal`, `op-parallelFoil`; Lorcana `lor-foil`, `lor-holofoil` | other games |

A malformed code (`1stEdition`) fails a whole order create; a well-formed but wrong code is accepted silently. Prices fall back to the standard print when a variant has no price (`priceNote`, `isEstimate`).

## Condition
Portfolio scale: `Mint, Near Mint, Excellent, Good, Light Played, Played, Poor` (aliases NM, EX, LP accepted; `Lightly Played` -> `Light Played`). Omit the field when unknown.

## Graded slabs (`gradingDefinitionId`)
Pass on an order line (or `grading_definition_id` on `manage_holding add`); the holding goes to bucket `graded`, `grade` e.g. "PSA 9 MINT".
Do not call `graded_lookup definitions` (86 KB). Ids captured 2026-12-20:

| Company | 9 | 9.5 | 10 |
|---|---|---|---|
| PSA | `5ce97d6c-a881-4c31-9f57-944fbd8c6210` | `398e4556-559e-4853-8c5c-155435fede9a` | `30fea0fb-58d5-45fd-ae98-79a647f34b58` |
| CGC | `1652bbad-b5ad-4de0-95b2-75964989e940` | `98e0af88-62d8-4f1a-9458-1d9e9f8afcf4` | `f292c178-08f6-49a0-bdc5-60fe3cb97448` (Gem Mint) / `fdb5031e-c5a0-4336-90cf-496c292b6998` (Pristine) |
| BGS | `14344112-0aa8-4c8d-b94f-0e13268e5cc2` | `25b3478a-fc7e-4fa4-bacb-b6dff69a6c3c` | `d9850f1f-db82-4b6c-a0d5-5c7edc65a359` (Pristine) / `da6e4eb4-5102-487a-bbc5-1dc0e1d1fa21` (Black Label) |
| TAG | `798c0512-fc2e-4eca-9ce8-fe8d87ab84b8` | `4bedbb70-894a-49d3-ad8c-dbb2d3626e34` | `68e5e8e8-819d-4e97-8189-e24daedd8f77` (Gem Mint) / `280ba792-beb5-49ab-9450-d8e65b3c949f` (Pristine) |

PSA 9 and CGC 9 verified end to end; the rest were read from the definitions list. `list_orders` does not echo the grade of a line: verify with `list_holdings bucket=graded`.
