#!/usr/bin/env python3
"""Build a single-file HTML report for one CollectHolo portfolio.

Input  : raw list_holdings page(s) saved as JSON (any number), optional
         portfolio_summary / portfolio_analytics(value_history) JSON.
Output : <out>/<slug>_<YYYY-MM-DD>.html  (self-contained: inline CSS+SVG, no network).
Zero MCP calls, stdlib only.

  python build_report.py --name ImportPsyducks --holdings p1.json p2.json p3.json \
      --summary summary.json --history history.json --out C:/path/to/reports
"""
import argparse, csv, datetime as dt, html, json, math, re, statistics, sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
LANG = {"en": "English", "ja": "Japanese", "de": "German", "fr": "French", "it": "Italian",
        "es": "Spanish", "pt": "Portuguese", "ko": "Korean", "zh": "Chinese (Simpl.)",
        "zh-hant": "Chinese (Trad.)", "nl": "Dutch", "pl": "Polish", "th": "Thai", "id": "Indonesian"}
VARIANT = {"normal": "Normal", "unlimited": "Unlimited", "firstEdition": "1st Edition",
           "wStamp": "W Stamp", "holofoil": "Holofoil", "reverseHolofoil": "Reverse Holofoil"}
ERA_ORDER = ["WOTC", "e-Card", "EX / ADV", "DP / Pt / HGSS", "Black & White", "XY", "Sun & Moon",
             "Sword & Shield", "Scarlet & Violet", "Mega Evolution", "Unknown"]
COND_ORDER = ["Mint", "Near Mint", "Excellent", "Good", "Light Played", "Played", "Poor"]
TIERS = [(0, 0.10, "< €0.10"), (0.10, 1, "€0.10 – 1"), (1, 5, "€1 – 5"), (5, 25, "€5 – 25"),
         (25, 100, "€25 – 100"), (100, 500, "€100 – 500"), (500, 1e12, "€500 +")]


def e(s):
    return html.escape(str(s), quote=True)


def eur(v, dec=2):
    return f"€{v:,.{dec}f}"


def plural(n, w):
    return f"{n} {w}{'' if n == 1 else 's'}"


def pct(a, b):
    return 0 if not b else 100.0 * a / b


def variant_label(v):
    if v in VARIANT:
        return VARIANT[v]
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", v).replace("Holofoil", "Holo").capitalize() if v else "—"


def era_from_year(y):
    if y is None: return "Unknown"
    for lim, name in [(2002, "WOTC"), (2006, "EX / ADV"), (2011, "DP / Pt / HGSS"), (2013, "Black & White"),
                      (2016, "XY"), (2019, "Sun & Moon"), (2022, "Sword & Shield"), (2025, "Scarlet & Violet")]:
        if y <= lim: return name
    return "Mega Evolution"


def load_sets(extra=None):
    m = {}
    for p in [HERE.parent / "data" / "set_years.csv"] + ([Path(extra)] if extra else []):
        if p.exists():
            with open(p, encoding="utf-8", newline="") as f:
                for r in csv.DictReader(f):
                    m[r["id"]] = (int(r["year"]) if r.get("year") else None, r.get("era") or None)
    return m


def load_holdings(files):
    rows, head = [], {}
    for fp in files:
        d = json.load(open(fp, encoding="utf-8"))
        if isinstance(d, dict):
            if not head: head = {k: v for k, v in d.items() if k != "holdings"}
            rows += d.get("holdings", [])
        else:
            rows += d
    seen, out = set(), []
    for h in rows:  # de-dup if pages overlapped
        if h.get("itemId") in seen: continue
        seen.add(h.get("itemId")); out.append(h)
    for h in out:
        q = h.get("quantity", 1) or 1
        h["quantity"] = q
        h["unitPriceEur"] = h.get("unitPriceEur") or 0
        h["valueEur"] = h.get("valueEur", h["unitPriceEur"] * q) or 0
        h["costBasisEur"] = h.get("costBasisEur") or 0
        h["languageCode"] = h.get("languageCode") or "en"
    return out, head


# ---------------------------------------------------------------- html bits
def bars(rows, fmt=eur, sub=None, cls=""):
    """rows: (label, value, tooltip, subtext). Horizontal bars, one hue."""
    mx = max([r[1] for r in rows] + [1e-9])
    out = [f'<div class="bars {cls}">']
    for lab, val, tip, st in rows:
        out.append(f'<div class="br" title="{e(tip)}"><div class="bl">{e(lab)}</div>'
                   f'<div class="bt"><div class="bf" style="width:{max(val / mx * 100, 0.6):.1f}%"></div></div>'
                   f'<div class="bv">{fmt(val)}<span class="sub"> {e(st)}</span></div></div>')
    out.append("</div>")
    return "".join(out)


def columns(rows):
    """rows: (label, value, tooltip). Vertical columns."""
    mx = max([r[1] for r in rows] + [1e-9])
    top = set(sorted(range(len(rows)), key=lambda i: -rows[i][1])[:4])
    out = ['<div class="cols">']
    for i, (lab, val, tip) in enumerate(rows):
        h = val / mx * 100
        out.append(f'<div class="col" title="{e(tip)}"><div class="cv">{eur(val, 0) if i in top and val >= 1 else ""}</div>'
                   f'<div class="cb"><div class="cf" style="height:{max(h, 0.8):.1f}%"></div></div>'
                   f'<div class="cl">{e(lab)}</div></div>')
    out.append("</div>")
    return "".join(out)


def table(headers, rows, cls="", right=()):
    t = [f'<table class="{cls}"><thead><tr>']
    for i, hd in enumerate(headers):
        t.append(f'<th class="{"r" if i in right else ""}">{e(hd)}</th>')
    t.append("</tr></thead><tbody>")
    for r in rows:
        t.append("<tr>" + "".join(f'<td class="{"r" if i in right else ""}">{c}</td>' for i, c in enumerate(r)) + "</tr>")
    t.append("</tbody></table>")
    return "".join(t)


def details(summary, inner):
    return f'<details><summary>{e(summary)}</summary>{inner}</details>'


def line_chart(history):
    pts = history
    W, H, L, R, T, B = 760, 260, 56, 70, 14, 28
    vals = [p["market_value_eur"] for p in pts]; cost = [p["cost_basis_eur"] for p in pts]
    mx = max(vals + cost) * 1.05 or 1
    n = len(pts)
    X = lambda i: L + (W - L - R) * i / max(n - 1, 1)
    Y = lambda v: T + (H - T - B) * (1 - v / mx)
    g = []
    for k in range(5):
        v = mx * k / 4
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(v):.1f}" y2="{Y(v):.1f}" class="grid"/>'
                 f'<text x="{L - 6}" y="{Y(v) + 4:.1f}" class="ax" text-anchor="end">{eur(v, 0)}</text>')
    for i in sorted({0, n // 2, n - 1}):
        g.append(f'<text x="{X(i):.1f}" y="{H - 8}" class="ax" text-anchor="middle">{e(pts[i]["snapshot_date"])}</text>')
    pv = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(vals))
    pc = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(cost))
    hov = "".join(f'<circle cx="{X(i):.1f}" cy="{Y(v):.1f}" r="6" class="hit"><title>{e(pts[i]["snapshot_date"])}: value {eur(v)} · cost {eur(cost[i])}</title></circle>'
                  for i, v in enumerate(vals))
    return (f'<svg viewBox="0 0 {W} {H}" class="line" role="img" aria-label="Account value and cost basis over time">'
            + "".join(g) + f'<polyline points="{pc}" class="l2"/><polyline points="{pv}" class="l1"/>'
            f'<text x="{W - R + 6}" y="{Y(vals[-1]) + 4:.1f}" class="lab1">Value {eur(vals[-1], 0)}</text>'
            f'<text x="{W - R + 6}" y="{Y(cost[-1]) + 4:.1f}" class="lab2">Cost {eur(cost[-1], 0)}</text>{hov}</svg>')


def pareto_chart(vals_sorted, total):
    W, H, L, R, T, B = 420, 240, 44, 16, 12, 44
    n = len(vals_sorted); cum = 0; pts = []
    for i, v in enumerate(vals_sorted):
        cum += v; pts.append((i + 1, cum / total * 100))
    X = lambda i: L + (W - L - R) * i / n
    Y = lambda p: T + (H - T - B) * (1 - p / 100)
    g = []
    for p in (0, 25, 50, 75, 100):
        g.append(f'<line x1="{L}" x2="{W - R}" y1="{Y(p):.1f}" y2="{Y(p):.1f}" class="grid"/><text x="{L - 6}" y="{Y(p) + 4:.1f}" class="ax" text-anchor="end">{p}%</text>')
    for f in (0, .25, .5, .75, 1):
        g.append(f'<text x="{X(n * f):.1f}" y="{H - 24}" class="ax" text-anchor="middle">{int(round(n * f))}</text>')
    poly = f"{X(0):.1f},{Y(0):.1f} " + " ".join(f"{X(i):.1f},{Y(p):.1f}" for i, p in pts)
    hov = "".join(f'<circle cx="{X(i):.1f}" cy="{Y(p):.1f}" r="5" class="hit"><title>Top {i} holdings = {p:.1f}% of value</title></circle>'
                  for i, p in pts if i in (1, 3, 5, 10, 20, 50, 100, 150) or i == n)
    return (f'<svg viewBox="0 0 {W} {H}" class="line" role="img" aria-label="Cumulative share of value by number of holdings">'
            + "".join(g) + f'<polyline points="{poly}" class="l1"/>{hov}'
            f'<text x="{L + (W - L - R) / 2:.0f}" y="{H - 0}" class="ax" text-anchor="middle">holdings, most valuable first</text></svg>')


# ---------------------------------------------------------------- analysis
def analyse(rows, sets):
    A = {}
    for h in rows:
        y, era = sets.get(h.get("setId"), (None, None))
        h["_year"] = y; h["_era"] = era or era_from_year(y)
        h["_lang"] = LANG.get(h["languageCode"], h["languageCode"])
        h["_var"] = variant_label(h.get("variantKindCode", ""))
        h["_print"] = (h.get("setId"), str(h.get("number")))
    A["rows"] = rows
    A["total"] = sum(h["valueEur"] for h in rows)
    A["qty"] = sum(h["quantity"] for h in rows)
    A["cost"] = sum(h["costBasisEur"] for h in rows)
    return A


def group(rows, keyf):
    d = defaultdict(lambda: {"v": 0.0, "q": 0, "n": 0})
    for h in rows:
        k = keyf(h); d[k]["v"] += h["valueEur"]; d[k]["q"] += h["quantity"]; d[k]["n"] += 1
    return d


def make_insights(A, summary, sets_missing):
    rows = A["rows"]; T = A["total"]; Q = A["qty"]
    ins = []
    srt = sorted(rows, key=lambda h: -h["valueEur"])
    # concentration
    top1 = srt[0]; s5 = sum(h["valueEur"] for h in srt[:5]); s10 = sum(h["valueEur"] for h in srt[:10])
    ins.append(("Top-heavy portfolio" if pct(s10, T) > 40 else "Spread-out portfolio",
                f"The #1 holding ({e(top1['name'])} · {e(top1.get('setName'))} #{e(top1.get('number'))}, {e(top1['_lang'])}) is "
                f"{pct(top1['valueEur'], T):.1f}% of the value; the top 5 are {pct(s5, T):.0f}% and the top 10 are {pct(s10, T):.0f}% "
                f"of {eur(T, 0)}."))
    cum = 0; k80 = 0
    for h in srt:
        cum += h["valueEur"]; k80 += 1
        if cum >= .8 * T: break
    ins.append(("Pareto", f"{k80} of {len(rows)} holdings ({pct(k80, len(rows)):.0f}%) make up 80% of the value."))
    # long tail
    tail = [h for h in rows if h["unitPriceEur"] < 1]
    ins.append(("Long tail", f"{len(tail)} holdings ({sum(h['quantity'] for h in tail)} cards, {pct(len(tail), len(rows)):.0f}% of lines) "
                f"are worth under €1 each and add up to only {eur(sum(h['valueEur'] for h in tail))} "
                f"({pct(sum(h['valueEur'] for h in tail), T):.1f}% of value)."))
    # language
    lg = group(rows, lambda h: h["_lang"])
    best = max(lg.items(), key=lambda kv: kv[1]["v"])
    avg = {k: v["v"] / v["q"] for k, v in lg.items() if v["q"] >= 3}
    rich = max(avg.items(), key=lambda kv: kv[1])
    ins.append(("Languages", f"{plural(len(lg), 'language')}. {best[0]} carries the most value ({eur(best[1]['v'], 0)}, {pct(best[1]['v'], T):.0f}%); "
                f"the highest average value per card is {rich[0]} at {eur(rich[1])} (languages with ≥3 cards)."))
    # language premium vs EN
    idx = defaultdict(dict)
    for h in rows:
        if h["unitPriceEur"] > 0 and not h.get("isEstimate"):
            idx[(h["_print"], h.get("variantKindCode"))][h["languageCode"]] = h["unitPriceEur"]
    ratios = defaultdict(list)
    for k, d in idx.items():
        if "en" in d:
            for l, p in d.items():
                if l != "en": ratios[l].append(p / d["en"])
    A["lang_ratio"] = {l: (statistics.median(r), len(r)) for l, r in ratios.items() if len(r) >= 3}
    if A["lang_ratio"]:
        hi = max(A["lang_ratio"].items(), key=lambda kv: kv[1][0]); lo = min(A["lang_ratio"].items(), key=lambda kv: kv[1][0])
        ins.append(("Language premium vs English",
                    f"For the same print and variant, {LANG.get(hi[0], hi[0])} copies are priced at a median {hi[1][0]:.2f}× the English one "
                    f"(n={hi[1][1]}); {LANG.get(lo[0], lo[0])} at {lo[1][0]:.2f}× (n={lo[1][1]})."))
    # era
    er = group(rows, lambda h: h["_era"])
    be = max(er.items(), key=lambda kv: kv[1]["v"])
    vint = sum(h["valueEur"] for h in rows if h["_era"] in ("WOTC", "e-Card"))
    ins.append(("Eras", f"{be[0]} is the most valuable era ({eur(be[1]['v'], 0)}, {pct(be[1]['v'], T):.0f}%). "
                f"WOTC / e-Card vintage (1999–2003) is {pct(vint, T):.0f}% of value."))
    # best print
    pr = group(rows, lambda h: (h["_print"], h.get("setName")))
    (pk, pn), pv = max(pr.items(), key=lambda kv: kv[1]["v"])
    ins.append(("Most valuable print", f"{e(pn)} #{e(pk[1])} — {pv['q']} copies in {plural(len({h['languageCode'] for h in rows if h['_print'] == pk}), 'language')} "
                f"= {eur(pv['v'], 0)} ({pct(pv['v'], T):.0f}% of the portfolio)."))
    # variants
    vr = group(rows, lambda h: h["_var"])
    rh = vr.get("Reverse Holofoil", {"v": 0}); fe = vr.get("1st Edition", {"v": 0})
    ins.append(("Variants", f"Reverse holos are {pct(rh['v'], T):.0f}% of value and 1st Editions {pct(fe['v'], T):.0f}%. {len(vr)} different variant types."))
    pairs = defaultdict(dict)
    for h in rows:
        if h["unitPriceEur"] > 0: pairs[(h["_print"], h["languageCode"])][h.get("variantKindCode")] = h["unitPriceEur"]
    rr = [d["reverseHolofoil"] / d["normal"] for d in pairs.values() if "reverseHolofoil" in d and d.get("normal", 0) > 0]
    if len(rr) >= 3:
        ins.append(("Reverse-holo premium", f"Where both are owned (same print & language, n={len(rr)}), the reverse holo is a median {statistics.median(rr):.1f}× the normal version."))
    # stacks
    st = [h for h in rows if h["quantity"] > 1]
    if st:
        top = max(st, key=lambda h: h["quantity"])
        ins.append(("Duplicates", f"{len(st)} holdings have more than one copy ({sum(h['quantity'] - 1 for h in st)} extra cards). "
                    f"Biggest stack: {top['quantity']}× {e(top['name'])} {e(top.get('setName'))} #{e(top.get('number'))} ({top['_lang']})."))
    # condition
    nm = sum(h["quantity"] for h in rows if h.get("condition") == "Near Mint")
    ins.append(("Condition", f"{pct(nm, Q):.0f}% of cards are Near Mint; {Q - nm} cards are lower grade "
                f"({eur(sum(h['valueEur'] for h in rows if h.get('condition') != 'Near Mint'))} of value)."))
    # data quality
    z = [h for h in rows if h["valueEur"] == 0]; est = [h for h in rows if h.get("isEstimate")]
    if z or est:
        ins.append(("Pricing gaps", f"{len(z)} holdings have no usable price (counted as €0) and {len(est)} use an estimate from the standard variant — "
                    "true value is slightly higher/lower than shown."))
    if A["cost"] == 0:
        ins.append(("Cost basis", "No purchase cost is recorded for this portfolio, so profit/loss is not meaningful. Record purchases to unlock P/L."))
    else:
        ins.append(("Profit / loss", f"Cost basis {eur(A['cost'], 0)} vs value {eur(T, 0)} → {eur(T - A['cost'], 0)} ({pct(T - A['cost'], A['cost']):+.0f}%)."))
    if summary and summary.get("totalValue"):
        ins.append(("Share of account", f"This portfolio is {pct(T, summary['totalValue']):.0f}% of the whole account ({eur(summary['totalValue'], 0)})."))
    if sets_missing:
        ins.append(("Release years", f"{len(sets_missing)} set(s) have no known release year and are grouped as “Unknown”: {e(', '.join(sorted(sets_missing)))}. "
                    "Add them to data/set_years.csv (or pass --sets-csv)."))
    return ins


# ---------------------------------------------------------------- page
CSS = """
:root{color-scheme:light dark;--bg:#f6f7f9;--surface:#fff;--ink:#191919;--ink2:#666;--grid:#e6e6e6;--acc:#257de0;--acc2:#f47230;--soft:rgba(37,125,224,.10)}
@media (prefers-color-scheme:dark){:root{--bg:#101010;--surface:#191919;--ink:#efefef;--ink2:#9c9c9c;--grid:#303030;--acc:#338ced;--acc2:#e76624;--soft:rgba(51,140,237,.16)}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif}
main{max-width:1080px;margin:0 auto;padding:24px 16px 64px}
header h1{margin:0 0 4px;font-size:28px}header p{margin:0;color:var(--ink2)}
nav{position:sticky;top:0;background:var(--bg);padding:8px 0;margin:12px 0;display:flex;flex-wrap:wrap;gap:6px 14px;font-size:13px;z-index:2;border-bottom:1px solid var(--grid)}
nav a{color:var(--ink2);text-decoration:none}nav a:hover{color:var(--acc)}
section{background:var(--surface);border-radius:12px;padding:18px 20px;margin:16px 0;box-shadow:0 1px 2px rgba(0,0,0,.06)}
h2{margin:0 0 4px;font-size:19px}.lead{color:var(--ink2);margin:0 0 14px;font-size:13px}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.kpi{background:var(--soft);border-radius:10px;padding:12px 14px}.kpi b{display:block;font-size:24px;line-height:1.2}.kpi span{color:var(--ink2);font-size:12px}
.ins{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.in{border-left:3px solid var(--acc);padding:4px 12px}.in b{display:block;font-size:13px;color:var(--ink2);text-transform:uppercase;letter-spacing:.04em}
.grid2{display:grid;grid-template-columns:repeat(auto-fit,minmax(420px,1fr));gap:24px}
.bars .br{display:grid;grid-template-columns:minmax(110px,190px) 1fr minmax(120px,auto);gap:8px;align-items:center;padding:3px 0;font-size:13px}
.bl{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.bt{height:14px;background:var(--soft);border-radius:0 4px 4px 0}
.bf{height:100%;background:var(--acc);border-radius:0 4px 4px 0}.bv{text-align:right;font-variant-numeric:tabular-nums}.sub{color:var(--ink2);font-size:11px}
.br:hover .bf,.col:hover .cf{filter:brightness(1.15)}.br:hover{background:var(--soft)}
.cols{display:flex;gap:4px;align-items:flex-end;height:230px;padding-top:4px}.col{flex:1;display:flex;flex-direction:column;align-items:center;height:100%;min-width:0}
.cb{flex:1;width:100%;display:flex;align-items:flex-end}.cf{width:100%;background:var(--acc);border-radius:4px 4px 0 0}
.cv{font-size:10px;color:var(--ink2);height:14px;white-space:nowrap}.cl{font-size:11px;color:var(--ink2);margin-top:4px}
table{border-collapse:collapse;width:100%;font-size:13px}th,td{padding:5px 8px;border-bottom:1px solid var(--grid);text-align:left;vertical-align:top}
th{color:var(--ink2);font-weight:600;font-size:12px}.r{text-align:right;font-variant-numeric:tabular-nums}
td.hm{text-align:right;font-variant-numeric:tabular-nums;min-width:56px}
details{margin-top:10px}summary{cursor:pointer;color:var(--acc);font-size:13px}
svg.line{width:100%;height:auto}.grid{stroke:var(--grid);stroke-width:1}.ax{fill:var(--ink2);font-size:11px}
.l1{fill:none;stroke:var(--acc);stroke-width:2}.l2{fill:none;stroke:var(--acc2);stroke-width:2;stroke-dasharray:5 3}
.lab1{fill:var(--ink);font-size:11px}.lab2{fill:var(--ink);font-size:11px}.hit{fill:transparent}.hit:hover{fill:var(--acc)}
.note{font-size:12px;color:var(--ink2)}footer{color:var(--ink2);font-size:12px;margin-top:24px}
@media print{nav{display:none}section{box-shadow:none;border:1px solid #ddd;break-inside:avoid}details{display:block}}
@media (max-width:560px){.grid2{grid-template-columns:1fr}.bars .br{grid-template-columns:90px 1fr auto}}
"""


def build(args):
    rows, head = load_holdings(args.holdings)
    if not rows: sys.exit("no holdings found")
    sets = load_sets(args.sets_csv)
    summary = json.load(open(args.summary, encoding="utf-8")) if args.summary else None
    history = json.load(open(args.history, encoding="utf-8")).get("history") if args.history else None
    A = analyse(rows, sets)
    T, Q = A["total"], A["qty"]
    if head.get("totalValueEur") is not None and abs(head["totalValueEur"] - T) > 0.05:
        print(f"WARNING: sum of holdings {T:.2f} != header totalValueEur {head['totalValueEur']:.2f} "
              "(missing page or data transcription error)", file=sys.stderr)
    if head.get("totalCount") is not None and head["totalCount"] != len(rows):
        print(f"WARNING: {len(rows)} holdings loaded, header says {head['totalCount']}", file=sys.stderr)
    missing = {h["setId"] for h in rows if h["_year"] is None and h.get("setId")}
    ins = make_insights(A, summary, missing)
    name = args.name; today = args.date or dt.date.today().isoformat()
    nsets = len({h.get("setId") for h in rows}); nlang = len({h["languageCode"] for h in rows})
    nprints = len({h["_print"] for h in rows})
    kp = [(eur(T, 0), "market value"), (f"{Q:,}", f"cards ({len(rows)} lines)"), (str(nprints), "distinct prints"),
          (str(nsets), "sets"), (str(nlang), "languages"), (eur(T / Q), "avg value / card"),
          (eur(statistics.median([h["unitPriceEur"] for h in rows for _ in range(h["quantity"])])), "median card")]
    if A["cost"]: kp.append((f"{eur(T - A['cost'], 0)}", f"P/L on {eur(A['cost'], 0)} cost"))
    S = []
    S.append(f'<header><h1>{e(name)}</h1><p>CollectHolo portfolio report · {e(today)} · prices: {e(head.get("lane", "CollectHolo"))} (EUR)</p></header>')
    S.append('<nav>' + "".join(f'<a href="#{i}">{t}</a>' for i, t in [("insights", "Insights"), ("lang", "Languages"), ("era", "Eras & years"), ("sets", "Sets"),
             ("prints", "Prints"), ("var", "Variants & condition"), ("tiers", "Price tiers"), ("top", "Top holdings"), ("hist", "Account trend"), ("dq", "Data notes")]) + '</nav>')
    S.append('<section><div class="kpis">' + "".join(f'<div class="kpi"><b>{v}</b><span>{l}</span></div>' for v, l in kp) + '</div></section>')
    S.append('<section id="insights"><h2>Insights</h2><p class="lead">Generated automatically from the holdings.</p><div class="ins">'
             + "".join(f'<div class="in"><b>{e(t)}</b>{x}</div>' for t, x in ins) + '</div></section>')

    # languages
    lg = group(rows, lambda h: h["_lang"]); lgs = sorted(lg.items(), key=lambda kv: -kv[1]["v"])
    lr = A["lang_ratio"]
    rt = [[e(LANG.get(l, l)), f"{m:.2f}×", str(n)] for l, (m, n) in sorted(lr.items(), key=lambda kv: -kv[1][0])]
    S.append('<section id="lang"><h2>By language</h2><p class="lead">Value per language and what a card of the same print &amp; variant costs relative to English.</p><div class="grid2"><div>'
             + bars([(k, v["v"], f"{k}: {eur(v['v'])} · {v['q']} cards · {pct(v['v'], T):.1f}%", f"{v['q']} cards · {pct(v['v'], T):.0f}%") for k, v in lgs])
             + '</div><div>' + (table(["Language", "Median price vs EN", "Matched prints"], rt, right=(1, 2)) if rt else '<p class="note">Not enough prints owned in English and another language.</p>')
             + '<p class="note">Median of unit price ÷ English unit price for identical set / number / variant (needs ≥3 matches).</p></div></div></section>')

    # eras & years
    er = group(rows, lambda h: h["_era"]); ers = [(k, er[k]) for k in ERA_ORDER if k in er]
    yr = group(rows, lambda h: h["_year"] if h["_year"] else None)
    ys = sorted(k for k in yr if k); yrow = []
    if ys:
        for y in range(ys[0], ys[-1] + 1):
            v = yr.get(y, {"v": 0, "q": 0}); yrow.append((str(y)[2:] if len(ys) > 14 else str(y), v["v"], f"{y}: {eur(v['v'])} · {v['q']} cards"))
    unk = yr.get(None)
    S.append('<section id="era"><h2>By era &amp; release year</h2><p class="lead">Release year of the set (English release; Japanese/Chinese sets by their own release). Hover a column for details.</p><div class="grid2"><div>'
             + bars([(k, v["v"], f"{k}: {eur(v['v'])} · {v['q']} cards", f"{v['q']} cards · {pct(v['v'], T):.0f}%") for k, v in ers])
             + '</div><div>' + columns(yrow) + (f'<p class="note">Unknown year: {eur(unk["v"])} ({unk["q"]} cards)</p>' if unk else '') + '</div></div>'
             + details("Table: value by year", table(["Year", "Value", "Cards"], [[str(y), eur(yr[y]["v"]), str(yr[y]["q"])] for y in ys], right=(1, 2))) + '</section>')

    # sets
    stg = group(rows, lambda h: (h.get("setId"), h.get("setName") or h.get("setId"))); sts = sorted(stg.items(), key=lambda kv: -kv[1]["v"])
    full = table(["Set", "Year", "Lines", "Cards", "Value", "Share"],
                 [[e(f"{k[1]} ({k[0]})"), str(sets.get(k[0], (None,))[0] or "—"), str(v["n"]), str(v["q"]), eur(v["v"]), f"{pct(v['v'], T):.1f}%"] for k, v in sts], right=(1, 2, 3, 4, 5))
    S.append('<section id="sets"><h2>By set</h2><p class="lead">Top 15 sets by value.</p>'
             + bars([(k[1], v["v"], f"{k[1]} [{k[0]}]: {eur(v['v'])} · {v['q']} cards", f"{v['q']} cards · {pct(v['v'], T):.0f}%") for k, v in sts[:15]])
             + details(f"Table: all {len(sts)} sets", full) + '</section>')

    # prints + heatmap
    pg = group(rows, lambda h: (h["_print"], h.get("setName") or h.get("setId"))); pgs = sorted(pg.items(), key=lambda kv: -kv[1]["v"])
    langs_by_print = defaultdict(set)
    for h in rows: langs_by_print[h["_print"]].add(h["languageCode"])
    top = pgs[:20]; cols = sorted({l for (k, _), _v in top for l in langs_by_print[k]}, key=lambda l: -lg.get(LANG.get(l, l), {"v": 0})["v"])
    cell = defaultdict(float)
    for h in rows: cell[(h["_print"], h["languageCode"])] += h["valueEur"]
    cmx = max(cell[(k, l)] for (k, _), _v in top for l in cols) or 1
    hm = []
    for (k, nm), v in top:
        tds = [f'<td>{e(nm)} #{e(k[1])}</td>']
        for l in cols:
            c = cell.get((k, l), 0)
            a = 0 if c <= 0 else 0.12 + 0.75 * math.sqrt(c / cmx)
            tds.append(f'<td class="hm" style="background:color-mix(in srgb,var(--acc) {a * 100:.0f}%,transparent)" title="{e(LANG.get(l, l))}: {eur(c)}">{eur(c, 0) if c >= 1 else (eur(c) if c > 0 else "")}</td>')
        tds.append(f'<td class="r"><b>{eur(v["v"], 0)}</b></td>'); hm.append("<tr>" + "".join(tds) + "</tr>")
    hm_html = ('<div style="overflow-x:auto"><table><thead><tr><th>Print</th>' + "".join(f'<th class="r">{e(l.upper())}</th>' for l in cols)
               + '<th class="r">Total</th></tr></thead><tbody>' + "".join(hm) + '</tbody></table></div>')
    ptab = table(["Print", "Year", "Lines", "Cards", "Languages", "Value", "Share"],
                 [[e(f"{nm} #{k[1]}"), str(sets.get(k[0], (None,))[0] or "—"), str(v["n"]), str(v["q"]), str(len(langs_by_print[k])), eur(v["v"]), f"{pct(v['v'], T):.1f}%"] for (k, nm), v in pgs], right=(1, 2, 3, 4, 5, 6))
    S.append(f'<section id="prints"><h2>By print (card × set)</h2><p class="lead">Each set/number combined over all languages and variants. Heat-map: value of the top 20 prints per language (colour = value, darker = more).</p>'
             + hm_html + details(f"Table: all {len(pgs)} prints", ptab) + '</section>')

    # variants & condition
    vr = sorted(group(rows, lambda h: h["_var"]).items(), key=lambda kv: -kv[1]["v"])
    cg = group(rows, lambda h: h.get("condition") or "—"); cs = sorted(cg.items(), key=lambda kv: (COND_ORDER.index(kv[0]) if kv[0] in COND_ORDER else 99))
    S.append('<section id="var"><h2>Variants &amp; condition</h2><div class="grid2"><div><h3 style="font-size:14px;margin:0 0 6px">By variant</h3>'
             + bars([(k, v["v"], f"{k}: {eur(v['v'])} · {v['q']} cards", f"{v['q']} cards · {pct(v['v'], T):.0f}%") for k, v in vr[:14]])
             + '</div><div><h3 style="font-size:14px;margin:0 0 6px">By condition</h3>'
             + bars([(k, v["v"], f"{k}: {eur(v['v'])} · {v['q']} cards", f"{v['q']} cards · {pct(v['v'], T):.0f}%") for k, v in cs]) + '</div></div></section>')

    # tiers
    trows = []
    for lo, hi, lab in TIERS:
        sel = [h for h in rows if lo <= h["unitPriceEur"] < hi]
        trows.append((lab, sum(h["valueEur"] for h in sel), sum(h["quantity"] for h in sel), len(sel)))
    srt = sorted(rows, key=lambda h: -h["valueEur"])
    S.append('<section id="tiers"><h2>Price tiers &amp; concentration</h2><p class="lead">Left: value by unit-price tier (cards count in grey). Right: how fast the value accumulates.</p><div class="grid2"><div>'
             + bars([(l, v, f"{l}: {eur(v)} · {q} cards in {n} lines", f"{q} cards") for l, v, q, n in trows])
             + '</div><div>' + pareto_chart([h["valueEur"] for h in srt], T or 1) + '</div></div></section>')

    # top holdings
    tt = table(["#", "Card", "Set", "Lang", "Variant", "Cond.", "Qty", "Unit", "Value"],
               [[str(i + 1), e(h["name"]), e(f'{h.get("setName")} #{h.get("number")}'), e(h["languageCode"].upper()), e(h["_var"]), e(h.get("condition", "")),
                 str(h["quantity"]), eur(h["unitPriceEur"]), eur(h["valueEur"])] for i, h in enumerate(srt[:25])], right=(6, 7, 8))
    S.append(f'<section id="top"><h2>Top 25 holdings</h2>{tt}</section>')

    # history
    if history and len(history) > 1:
        S.append('<section id="hist"><h2>Account trend</h2><p class="lead"><b>Whole account, all portfolios</b> (CollectHolo does not expose per-portfolio history). Solid = market value, dashed = cost basis.</p>'
                 + line_chart(history) + '</section>')
    else:
        S.append('<section id="hist"><h2>Account trend</h2><p class="note">No account history supplied.</p></section>')

    # data quality
    z = [h for h in rows if h["valueEur"] == 0]; est = [h for h in rows if h.get("isEstimate")]
    dq = [f"<li>{len(rows)} holdings loaded; value {eur(T)} (header total {eur(head['totalValueEur']) if head.get('totalValueEur') is not None else 'n/a'}).</li>",
          f"<li>{len(z)} holdings priced at €0 (no price data / no recent price for the condition).</li>",
          f"<li>{len(est)} holdings use an estimated price (standard-variant fallback).</li>",
          "<li>Release years come from the bundled set table (best effort); Chinese and some Japanese sets may show as Unknown.</li>",
          "<li>Values are CollectHolo market prices (lowest listing on the selected source) and are not guaranteed sale prices.</li>"]
    zt = table(["Card", "Set", "Lang", "Note"], [[e(h["name"]), e(f'{h.get("setName")} #{h.get("number")}'), e(h["languageCode"].upper()), e(h.get("priceNote", ""))] for h in z]) if z else ""
    S.append(f'<section id="dq"><h2>Data notes</h2><ul>{"".join(dq)}</ul>{details("Unpriced holdings", zt) if zt else ""}</section>')
    S.append(f'<footer>Generated {e(today)} by the PortfolioReportExport skill (CollectHoloImports plugin). Single self-contained file — safe to share; it contains no account identifiers.</footer>')

    doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
           f'<title>{e(name)} – portfolio report</title><style>{CSS}</style></head><body><main>{"".join(S)}</main></body></html>')
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", name)
    fp = out / f"{slug}_{today}.html"
    fp.write_text(doc, encoding="utf-8")
    print(f"wrote {fp} ({len(doc) / 1024:.0f} KB) · {len(rows)} lines · {eur(T)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True, help="portfolio name shown in the report")
    ap.add_argument("--holdings", nargs="+", required=True, help="list_holdings JSON page file(s)")
    ap.add_argument("--summary", help="portfolio_summary JSON (optional, for share of account)")
    ap.add_argument("--history", help="portfolio_analytics value_history JSON (optional, account-wide)")
    ap.add_argument("--out", required=True, help="output directory (ask the user)")
    ap.add_argument("--sets-csv", help="extra id,year,era CSV overriding the bundled table")
    ap.add_argument("--date", help="YYYY-MM-DD override")
    build(ap.parse_args())
