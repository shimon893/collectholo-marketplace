# CollectHolo plugin marketplace

Plugins that make AI assistants good at [CollectHolo](https://www.collectholo.com) (a trading-card collection tracker) through its MCP server
`https://www.collectholo.com/api/mcp` - without burning the MCP rate limits.

> Unofficial community project. Not affiliated with CollectHolo or TCG Collector.

## Plugins and skills

| Plugin | Skill | Purpose |
|---|---|---|
| **CollectHoloImports** | `MPCoptimization` | How to use the CollectHolo MCP efficiently: rate limits, per-tool item caps, cheapest call plans, bulk write pipeline, card recognition, collection analysis, safety. App-agnostic. |
| | `TCGCollectorImport` | Import a [TCG Collector](https://www.tcgcollector.com) CSV export (collection or notes) - any Pokémon, any language CollectHolo can write - offline conversion to validated order batches, then hands over to `MPCoptimization`. |
| | *(more importers later)* | One skill per source app, each with its own file format, naming and quirks. |

The plugin also registers the MCP server `collectholo` (HTTP).

### How the skills are separated
- **`MPCoptimization` = the MCP.** Everything that is true no matter where the data comes from: limits, batching, id/variant rules on the CollectHolo side, validation, order flow, analysis, gotchas.
- **`<App>Import` = one source app.** Its file format, its naming of sets/variants/conditions, its converter script and its "unmapped" playbook. It produces generic order lines and then follows the `MPCoptimization` pipeline.
- Shared CollectHolo data (the set list) lives in `MPCoptimization/data`, so every importer uses the same source.

## Install (Claude Code)

```text
/plugin marketplace add shimon893/collectholo-marketplace
/plugin install CollectHoloImports@collectholo-marketplace
```

The plugin does **not** bundle an MCP server. Connect the CollectHolo MCP as a connector in claude.ai (Settings > Connectors); the plugin's skills use that connection (tools named `mcp__claude_ai_Collectholo_MCP__*`). Some tools are PRO features.
If you installed an older version that showed a `plugin:CollectHoloImports:collectholo` MCP, update/reinstall the plugin to remove it.
Local checkout: `/plugin marketplace add C:\path\to\collectholo-marketplace`. Validate manifests: `claude plugin validate .`
Skills trigger automatically; explicit names are `CollectHoloImports:MPCoptimization` and `CollectHoloImports:TCGCollectorImport`.

## Using it
- "Import my TCG Collector export `tcgcollector-collection-....csv` into my portfolio *X*" -> `TCGCollectorImport` (+ `MPCoptimization`).
- "What is my collection worth by set? What am I missing from set Y?" -> `MPCoptimization` (analysis playbook).
- Start with a sandbox portfolio when trying imports; every skill dry-runs first and asks before large writes.

## Repository layout

```text
.claude-plugin/marketplace.json                        marketplace catalog
plugins/CollectHoloImports/
  .claude-plugin/plugin.json                           plugin manifest
  README.md                                            plugin documentation: limits, item caps, surprises
  skills/
    MPCoptimization/                                   --- MCP usage ---
      SKILL.md                                         decision rules, bulk write pipeline, gotchas, safety
      references/limits.md                             every limit and token cost, tool by tool
      references/collectholo-ids-and-variants.md       CollectHolo ids, variants, conditions, graded ids
      references/analysis-playbook.md                  "how to ask" for collection analysis
      scripts/build_confirm.py                         list_orders result -> confirmLines
      data/sets.csv                                    set id <-> name <-> language (from catalog_lists)
    TCGCollectorImport/                                --- TCG Collector CSV ---
      SKILL.md                                         workflow, language support
      scripts/prepare_import.py                        offline CSV -> order batches + validation chunks (0 MCP calls)
      references/tcgcollector-mapping.md               columns, set aliases, variants, conditions
      references/unmapped-playbook.md                  what to do with every unmapped reason
```

## Adding an importer for another app
1. `plugins/CollectHoloImports/skills/<App>Import/SKILL.md` with a description naming the app and the file types it handles.
2. A converter (script or documented rules) that outputs **generic order lines** (`externalProductId, languageCode, variantKindCode, condition, quantityOrdered, unitPrice`) plus an `unmapped` list with reasons. Keep the app's naming tables in its own `references/`.
3. Defer all MCP mechanics to `MPCoptimization` instead of copying them; reuse `../MPCoptimization/data/sets.csv`.
4. Update this README table and bump the plugin version.

## Development
- Test only in a sandbox portfolio. Never run destructive actions against real portfolios.
- Scripts need only Python 3.8+ (standard library, any OS) and never contact CollectHolo.
- Refresh `MPCoptimization/data/sets.csv` when new sets appear (`catalog_lists kind=sets`; the output is large and is saved to a file by the client - parse it with a script).
- Personal exports (`sample_data/`, `out/`, any CSV except the bundled set list) and local working notes (`docs/`) are git-ignored: never commit collection data.
- Publish: `claude plugin validate .`, bump `version` in `plugin.json` and `marketplace.json`, `git commit`, `git push`.

License: MIT
