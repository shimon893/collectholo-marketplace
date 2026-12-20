# TCG Collector CSV -> CollectHolo

## Collection CSV columns used
`Card name`, `Card number` (`054/165`, `SM199`, `03 01`, may be empty for old Japanese cards), `Expansion`, `Card variant`,
`Card language`, `Card condition`, `Quantity`, `TCG region` (International, Japan, China, Korea, ...), `Price` (market price, USD).
Unknown columns are ignored. The card-notes CSV has `Note` plus the same card-identifying columns.

## Expansion name -> CollectHolo set
TCG Collector and CollectHolo name sets differently. The script looks a name up (a) in `ALIAS_LANG` for the target language, (b) exactly in the language's set list (`MPCoptimization/data/sets.csv`), (c) through the English `ALIAS` table:

| TCG Collector | CollectHolo |
|---|---|
| Scarlet & Violet 151 | 151 (EN), Pokémon Card 151 (JA/KO) |
| EX <name> (EX Sandstorm, EX Holon Phantoms...) | strip `EX ` |
| Triumphant / Undaunted / Unleashed | HS—Triumphant / HS—Undaunted / HS—Unleashed (em dash) |
| Wizards of the Coast Promos | Wizards Black Star Promos |
| Sun & Moon / Sword & Shield / Black & White / XY / Scarlet & Violet / Mega Evolution Promos | SM / SWSH / BW / XY / Scarlet & Violet / Mega Evolution **Black Star Promos** (EN) |
| Chasing Glory (China) | Chasing Glory Together |
| Shining Synergy (Shower) (China) | Shining Synergy (Bath) |
| Primordial Arts (Overgrow) (China) | Primordial Arts (Flourish) |
| Sun Collection (JA/KO) | Collection Sun |
| Trainer Battle Decks (JA) | Brock & Misty Trainer Battle Decks |
| Team Rocket (JA) | Rocket Gang |
| Miscellaneous Promos (JA) | Unnumbered Promos |
| Start Deck 100 / Sword & Shield Promos (China) | forced ids `CS4DaC` / `PROMO3` (set id missing from `catalog_lists`) |
| McDonald's Collection 2018 (French), Topps Series 1, TCG Classic, McDonald's Dragon Discovery 2024 | not in the set list -> unmapped |

Sets with `id: null` in `catalog_lists` (Battle Academy, trainer kits, "Miscellaneous Cards & Products") cannot be derived.
Treat every *alias* as a guess until the masterset preview shows the right `name`/`setName`.

## Card number -> id
`<setId>-<number before "/">`: leading zeros stripped for EN/JA/KO (`054/165` -> `sv3pt5-54`), kept as printed for Chinese (`043` -> `CSV10C-043-ZH`), Gem Pack `0301/07` -> `CBB7C-03-01-ZH`, non-numeric kept (`SM199` -> `smp-SM199`). Empty number: needs a lookup (see unmapped playbook).
Suffix per language: see the language table in `SKILL.md`.

## Variants ("Card variant" -> `variantKindCode`)
| TCG Collector | CollectHolo | Notes |
|---|---|---|
| Normal (modern, EX, DP, Platinum, HGSS, BW, XY, SM, SWSH, SV, e-Card) | `normal` | |
| Normal in Base/Jungle/Fossil/Base 2/Team Rocket/Gym/Neo (EN) and in any set where the CSV also has 1st Edition rows (JA) | **`unlimited`** | the script checks the whole CSV; `--variants` confirms |
| 1st Edition | `firstEdition` | |
| WOTC Stamp | `wStamp` | |
| Reverse Holo | `reverseHolofoil` | China/Japan may only have a named reverse (`energy…`): `--variants` fixes it |
| Normal Holo | `holofoil` | if the card's only print is `normal`, `--variants` switches to it |
| Energy / Love Ball / Master Ball / Poké Ball Reverse Holo | `energyReverseHolofoil`, `loveBallReverseHolofoil`, `masterBallReverseHolofoil`, `pokeBallReverseHolofoil` | Quick/Dusk/Friend Ball by pattern: verify |
| Promo, Non-holo (single-print promos) | `normal` | |
| Cosmos Holo (promos) | `holofoil` | |
| Play! Pokémon Prize Pack Non-holo / Cosmos Holo | `playPokemonStamp` / `playPokemonStampHolofoil` | |
| Build-A-Bear Workshop | `buildABearStamp` | |
| Expansion Stamp Holo, Detective Pikachu Stamp, Jumbo Size, Prerelease, Holiday Calendar, Tinsel/Cracked Ice Holo, Rocket Reverse Holo, 30th Anniversary, `Normal (<name> N)` | **no known code** -> unmapped | look the card up with `diy_masterset_lookup kind=cards`; do not invent |

## Condition
Portfolio scale: Mint, Near Mint, Excellent, Good, Light Played, Played, Poor.
| TCG Collector | CollectHolo |
|---|---|
| Near Mint | Near Mint |
| Lightly Played | Light Played |
| Moderately Played | Played |
| Heavily Played / Damaged | Poor |
| Unspecified | field omitted |
| `PSA 9 MINT`, `CGC 9 Mint`, ... | graded slab: no condition, goes to `graded.json` |
The Played/Poor split is a judgement call: confirm it with the user.

## Languages
English en, German de, French fr, Italian it, Spanish es, Portuguese pt, Dutch nl, Polish pl, Japanese ja, Korean ko, Chinese (S) zh, Chinese (T) zh-hant, Thai th, Indonesian id.

## Graded slabs
`graded.json` lists company, grade, card id, quantity. Create them with `gradingDefinitionId` (ids in
`../../MPCoptimization/references/collectholo-ids-and-variants.md`) on an order line or `manage_holding add grading_definition_id`.
The cost of a slab is not in the CSV.
