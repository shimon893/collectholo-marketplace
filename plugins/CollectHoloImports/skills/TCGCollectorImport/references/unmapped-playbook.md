# What to do with `unmapped.csv`

Each row has `reason`, card name, number, expansion, variant, language, condition, quantity. Never guess; resolve or hand to the user.

| Reason | Meaning | Resolve with |
|---|---|---|
| `needs-search (set name not in sets.csv)` | expansion has no CollectHolo set of that name | `search_cards query=<card name> lang=<lang> pageSize=250` once per distinct Pokemon, match set name + number; or add an `ALIAS`/`ALIAS_LANG` entry (`id:<SETID>` if the set id is missing from `catalog_lists`) |
| `needs-search (set exists only in another language catalog)` | e.g. Korean print of an English-only set | usually no such print in CollectHolo: check `search_cards lang=ko`; otherwise leave out |
| `ambiguous-set` | several sets share the name (e.g. Chinese "Collect 151": 4 boxes `151C1`-`151C4`, same number) | ask the user which box |
| `no-card-number` | old Japanese sets print no number | run `diy_masterset_lookup kind=cards catalog=pokemon_ja query=<native name> language=ja`, save, re-run with `--variants`: a set with exactly one card is resolved automatically |
| `no-card-number (lookup has N cards in <set>)` | lookup shows 0 or several cards in the set | pick by name (`Misty's`, `Sabrina's`) from the lookup, or ask |
| `variant-unmapped: <label>` | no known code (stamps, Jumbo, prerelease...) | `diy_masterset_lookup kind=cards` for that card; offer the base print or skip |
| `variant-not-in-catalog (has: ...)` | the card exists but not in that print | offer one of the listed variants or skip |
| `language-not-available (has: ...)` | print exists only in other languages | skip or import in the listed language if the user confirms |
| `not-writable-via-mcp (th/id)` | Thai/Indonesian cannot be written | tell the user; no workaround |
| `not-writable-via-mcp (nl/pl)` / `unknown-language` | not derived | search manually |
| `condition-unmapped: <x>` | condition text not in the map | ask, then add to `COND` |

After resolving, add the new ids to a small second CSV or batch, validate them (masterset preview) and import with the usual pipeline.
Verify that a number match is really the same card: an id with the right number can be a different Pokémon.
