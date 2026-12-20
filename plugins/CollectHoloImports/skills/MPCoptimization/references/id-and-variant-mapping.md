# Mapping TCGCollector (and similar) data to CollectHolo ids

## externalProductId

| Catalog | Pattern | Examples | Status |
|---|---|---|---|
| English/Western (en, de, fr, it, es, pt) | `<setId>-<number>`; number = part before `/`, leading zeros stripped, non-numeric kept (`SM199`) | `sv3pt5-54` (151 #054/165), `base5-65`, `smp-SM199`, `mep-7` | Verified on 36 Psyduck ids |
| Japanese | `<setId>_ja-<number>-JA` | `sv2a_ja-54-JA`, `m2a_ja-199-JA`, `smp_ja-286-JA` | Seen in search results; not used for derivation |
| Chinese (simplified) | `<code>-<number zero-padded>-ZH` | `CS3aC-024-ZH`, `CBB7C-03-07-ZH` | Seen; padding kept |
| Traditional Chinese | `<set>_tc_ja-<number>-JA` and `lang=zh-hant` | `ac1b_tc_ja-007-JA` | Seen |

Non-English ids are derivable too: JA `<jaSetId>-<n>-JA`, KO `<jaSetId>-<n>-KO` (Korean reuses JA set ids), ZH-Hant `<xx_tc_ja>-<nnn>-ZHT`, ZH `<ZHSET>-<number as printed>-ZH` (Gem Pack `CBB7C-03-01-ZH`). The server rewrites the suffix from `languageCode`, so a wrong suffix is harmless but the base id is not (fake ids create ghost holdings). Masterset/lookup `cardId`s have no suffix. TH/ID are not writable. Caveat: old JA sets can have ids whose number differs from the printed one (`base3_ja-10` = no. 54): verify via lookup.
Western translations of an English card keep the same id; only `languageCode` changes. Check `card_lookup detail` -> `availableLanguages`
(or just try: an unavailable language returns `{"code":"language_unavailable","availableLanguages":[...]}`).

### TCGCollector expansion name -> CollectHolo set name
TCGCollector and CollectHolo name sets differently. Alias table used by `prepare_import.py`:

| TCGCollector | CollectHolo (`data/sets.csv`) |
|---|---|
| Scarlet & Violet 151 | 151 |
| EX <name> (EX Sandstorm, EX Holon Phantoms...) | strip `EX ` |
| Triumphant / Undaunted / Unleashed | HS—Triumphant / HS—Undaunted / HS—Unleashed (em dash) |
| Wizards of the Coast Promos | Wizards Black Star Promos |
| Sun & Moon / Sword & Shield / Black & White / XY / Scarlet & Violet / Mega Evolution Promos | SM / SWSH / BW / XY / Scarlet & Violet / Mega Evolution **Black Star Promos** |
| McDonald's Collection 2018 (French), Topps Series 1, TCG Classic (...), McDonald's Dragon Discovery 2024 | not in the set list -> unmapped, resolve by search |

Sets with `id: null` in `catalog_lists` (e.g. Battle Academy, trainer kits, "Miscellaneous Cards & Products") cannot be derived.

## Variants (`variantKindCode`)

The server stores whatever string you send and **does not check it against the card**. Valid codes per card =
`card_lookup detail` -> `cardmarket.prints[].variantKindCode`, or the slots of a masterset preview.

| TCGCollector "Card variant" | CollectHolo code | Verified on |
|---|---|---|
| Normal (modern, EX, DP, Platinum, HGSS, BW, XY, SM, SWSH, SV, Legendary Collection, e-Card) | `normal` | many |
| Normal (Base, Jungle, Fossil, Base Set 2, Team Rocket, Gym Heroes/Challenge, Neo*) | **`unlimited`** | base3-53, base5-65, gym1-54, gym2-90, neo4-79 |
| 1st Edition | `firstEdition` | base5-65, neo4-79, gym1-54 |
| WOTC Stamp | `wStamp` | gym1-54 |
| Reverse Holo | `reverseHolofoil` | many |
| Normal Holo (holo rare / illustration rare / GX) | `holofoil` | me2pt5-226, sv10-193, sm11-35, det1-7, mcd18-2 |
| Energy / Love Ball / Master Ball / Poke Ball Reverse Holo | `energyReverseHolofoil`, `loveBallReverseHolofoil`, `masterBallReverseHolofoil`, `pokeBallReverseHolofoil` | first three verified; Poke Ball by pattern |
| Quick / Dusk / Friend Ball Reverse Holo | `<x>BallReverseHolofoil` | **pattern only - verify** |
| Promo, Non-holo (single-print promos) | `normal` | basep-20 |
| Cosmos Holo (promos) | `holofoil` | mep-7 |
| Play! Pokemon Prize Pack, Non-holo / Cosmos Holo | `playPokemonStamp` / `playPokemonStampHolofoil` | me2pt5-39 prints |
| Build-A-Bear Workshop | `buildABearStamp` | sm1-28 (`diy_masterset_lookup kind=cards`) |
| Expansion Stamp Holo, Detective Pikachu Stamp, Jumbo Size, Prerelease, Holiday Calendar, Tinsel/Cracked Ice Holo, Rocket Reverse Holo, 30th Anniversary | **no known code** | ex7-70 only has normal + reverseHolofoil; others unchecked - look the card up with `diy_masterset_lookup kind=cards` |

**Source of truth for variants and languages:** `diy_masterset_lookup kind=cards catalog=pokemon query=<name>` returns every matching card with
`variants` and `variantLanguages` (e.g. `me2pt5-39`: normal, energyReverseHolofoil, loveBallReverseHolofoil, playPokemonStamp, playPokemonStampHolofoil;
`normal` also exists in `pt`, the stamps do not). Prefer it over guessing; one call per Pokemon.

For exotic prints: report them as unmapped, offer the base print or a skip. Do not invent a code.
Prices fall back to the standard print when a variant has no price (`priceNote: "No price for this variant yet"`).

## Condition

Portfolio scale: `Mint, Near Mint, Excellent, Good, Light Played, Played, Poor` (aliases NM, EX, LP accepted;
`Lightly Played` is normalised to `Light Played`).

Default mapping used by the script (confirm once with the user, it is a judgement call):

| TCGCollector | CollectHolo |
|---|---|
| Near Mint | Near Mint |
| Lightly Played | Light Played |
| Moderately Played | Played |
| Heavily Played / Damaged | Poor |
| Unspecified | omit the field |
| PSA 9 MINT, CGC 9 Mint ... | graded -> `gradingDefinitionId`, no condition |

## Languages

TCGCollector -> code: English en, German de, French fr, Italian it, Spanish es, Portuguese pt, Dutch nl, Polish pl,
Japanese ja, Korean ko, Chinese (S) zh, Chinese (T) zh-hant, Thai th, Indonesian id.

## Graded slabs (`gradingDefinitionId`)

Pass `gradingDefinitionId` on an order line (or `grading_definition_id` on `manage_holding add`). Result bucket = `graded`, `grade` e.g. "PSA 9 MINT".
Do not call `graded_lookup definitions` (86 KB). Ids captured 2026-12-20:

| Company | 9 | 9.5 | 10 |
|---|---|---|---|
| PSA | `5ce97d6c-a881-4c31-9f57-944fbd8c6210` | `398e4556-559e-4853-8c5c-155435fede9a` | `30fea0fb-58d5-45fd-ae98-79a647f34b58` |
| CGC | `1652bbad-b5ad-4de0-95b2-75964989e940` | `98e0af88-62d8-4f1a-9458-1d9e9f8afcf4` | `f292c178-08f6-49a0-bdc5-60fe3cb97448` (Gem Mint) / `fdb5031e-c5a0-4336-90cf-496c292b6998` (Pristine) |
| BGS | `14344112-0aa8-4c8d-b94f-0e13268e5cc2` | `25b3478a-fc7e-4fa4-bacb-b6dff69a6c3c` | `d9850f1f-db82-4b6c-a0d5-5c7edc65a359` (Pristine) / `da6e4eb4-5102-487a-bbc5-1dc0e1d1fa21` (Black Label) |
| TAG | `798c0512-fc2e-4eca-9ce8-fe8d87ab84b8` | `4bedbb70-894a-49d3-ad8c-dbb2d3626e34` | `68e5e8e8-819d-4e97-8189-e24daedd8f77` (Gem Mint) / `280ba792-beb5-49ab-9450-d8e65b3c949f` (Pristine) |

PSA 9 and CGC 9 verified end to end. Other grades/companies: if not in this table, call `graded_lookup definitions` once and save only the needed rows here.
`list_orders` does not echo the grade of a line - verify with `list_holdings bucket=graded`.
