# CollectHoloImports

Claude Code plugin for working with the CollectHolo MCP (`https://www.collectholo.com/api/mcp`) without burning its rate limits.

It registers the `collectholo` MCP server and ships one skill, **MPCoptimization**, which tells the assistant how to:

- import a TCGCollector CSV (or any card list) with ~3 MCP calls per 100 cards instead of 1 call per card,
- recognise and validate card ids before writing (the server accepts invalid ids and variants silently),
- stay under 50 calls/min, 500/hour, 2000/day and the 20/min portfolio and price buckets,
- answer collection-analysis questions (value, P/L, missing cards, trends) with the cheapest tool,
- avoid expensive outputs (token-heavy tools) and unsafe writes.

Setup: install from the marketplace and sign in to CollectHolo through `/mcp`. Full documentation, limits and test results are in the repository root README.
Privacy: the plugin only talks to `www.collectholo.com` through the MCP you sign in to; the bundled script runs locally and sends nothing anywhere.
