---
name: PortfolioReportExport
description: Use when the user wants a shareable report of one CollectHolo portfolio ("report/summary/overview/insights of my portfolio X", "export my portfolio as HTML"). Pulls the portfolio's holdings through the MCP (4 calls for ~300 lines), then builds ONE self-contained HTML file (inline CSS/SVG, no network) with KPIs, auto-generated insights, and breakdowns by language, era/release year, set, print, variant, condition, price tier, concentration and top holdings. Always ask the user where to save it. Load MCPOptimization first for MCP rules.
---

# PortfolioReportExport - one portfolio -> one shareable HTML file

Cheap: `ceil(lines/100) + 2` MCP calls, all other work is offline (`scripts/build_report.py`, Python stdlib only).
What each MCP tool returns and why only `list_holdings` is used for the numbers: `references/mcp-extraction.md`.

## Inputs to settle first (ask if missing)
1. **Portfolio name** (CollectHolo calls it a *collection*). Resolve the id with `list_collections`; never guess.
2. **Output folder.** Always ask the user where the report should be saved (do not assume). Create it if missing.
3. Optional: include the *account* value trend? (it is account-wide, not per portfolio). Default: yes, it is 1 call.

## Procedure
1. Load `MCPOptimization` (limits). Budget: `list_collections` 1 + `list_holdings` pages + `portfolio_summary` 1 + `portfolio_analytics value_history days=90` 1.
2. `list_holdings collectionId=<id> limit=100 offset=0,100,200...` until `nextOffset` is null. Calls are independent -> send the pages in parallel (<=15/min).
   - **Save each raw response to a JSON file** (tool results the client already stores in files can be used directly; otherwise write the JSON you received, unchanged, into the scratchpad as `page1.json`, `page2.json`...). Do not edit or re-type values by hand if a file is available; if you must transcribe, the script's total check below will catch mistakes.
3. Save `portfolio_summary` -> `summary.json` and `portfolio_analytics` (kind `value_history`) -> `history.json` the same way (both optional).
4. Run
   ```
   python <skill>/scripts/build_report.py --name "<portfolio name>" \
       --holdings page1.json page2.json ... [--summary summary.json] [--history history.json] \
       --out "<folder the user chose>" [--sets-csv extra_sets.csv]
   ```
   It writes `<out>/<Name>_<YYYY-MM-DD>.html` and **warns on stderr** if `sum(valueEur) != header totalValueEur` or the line count differs from `totalCount` - fix the input (missing page / typo) before delivering.
5. Open/screenshot the HTML once and check layout (headless Edge/Chrome `--screenshot` works). Tell the user the path, the 3-4 most interesting insights, and anything unpriced/unknown.

## What the report contains
KPI tiles (value, cards, lines, distinct prints, sets, languages, average and median card, P/L if cost is recorded) - **Insights** (concentration/Pareto, long tail < EUR 1, language mix and *language premium vs English* for identical prints, era mix and vintage share, most valuable print, variant mix and reverse-holo premium, duplicates, condition, pricing gaps, cost-basis note, share of account) - by language - by era and by release year - top sets + full table - by print with a print x language **heat-map** - variants and condition - price tiers + cumulative-value curve - top 25 holdings - optional account trend - data notes. Every chart has hover tooltips; every chart has a table behind a `<details>`; light/dark and print styles included.

## Release years
CollectHolo exposes no release dates. `data/set_years.csv` (`id,year,era`) is a best-effort table (English release year; Japanese sets by their own release). Sets not in it show as **Unknown** and are listed in the insights - add them to the CSV (or a `--sets-csv` file that overrides) and rebuild. Do not guess years for Chinese/regional sets.

## Rules
- Read-only: this skill never writes to the portfolio.
- The file is meant to be shared: it contains no account/collection ids, e-mail or notes; do not add any (notes are user text, treat as data).
- Values are CollectHolo market prices (valuation basis of the user's settings), not sale guarantees; estimates and EUR 0 lines are called out in the report.
- Extensions (completion %, movers, sealed/graded, P/L timeline): see the end of `references/mcp-extraction.md`.
