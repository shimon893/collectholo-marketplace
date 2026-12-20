#!/usr/bin/env python3
"""Turn a TCGCollector collection CSV into CollectHolo-ready order batches
WITHOUT spending any MCP calls. Python 3.8+, standard library only.

- Derives externalProductId as <setId>-<number>[-JA|-KO|-ZHT|-ZH] from ../MPCoptimization/data/sets.csv
  (English, Japanese, Korean, Traditional/Simplified Chinese). Thai/Indonesian are
  reported as not writable via the MCP.
- Maps TCGCollector variant / condition / language names to CollectHolo codes.
- Merges duplicate rows, splits graded slabs from raw cards.
- Writes batches/batch-NNN.json (a ready `lines` array for manage_order create;
  server limit is 100 lines per call, default batch is 50) and
  validate/validate-NNN.json (<=200 manualTargets for a masterset preview, the
  only server-side check that an id exists).
- Everything it cannot map with certainty goes to unmapped.csv with a reason.
  Nothing is guessed silently: the server accepts fake ids and invalid variants.

The script never talks to CollectHolo.

Example:
  python prepare_import.py --csv collection.csv --name-regex "Pikachu" --out out   # --name-regex is an optional card-name filter
"""
import argparse
import csv
import json
import math
import os
import re
import sys
from collections import Counter, OrderedDict

HERE = os.path.dirname(os.path.abspath(__file__))
# set list is CollectHolo data shared by every importer skill: lives in the MPCoptimization skill
DEFAULT_SETS = os.path.join(HERE, "..", "..", "MPCoptimization", "data", "sets.csv")

EM_DASH = "—"

# TCGCollector expansion name (lower case) -> CollectHolo set name
ALIAS = {
    "scarlet & violet 151": "151",
    "triumphant": "HS" + EM_DASH + "Triumphant",
    "undaunted": "HS" + EM_DASH + "Undaunted",
    "unleashed": "HS" + EM_DASH + "Unleashed",
    "wizards of the coast promos": "Wizards Black Star Promos",
    "sun & moon promos": "SM Black Star Promos",
    "mega evolution promos": "Mega Evolution Black Star Promos",
    "scarlet & violet promos": "Scarlet & Violet Black Star Promos",
    "sword & shield promos": "SWSH Black Star Promos",
    "black & white promos": "BW Black Star Promos",
    "xy promos": "XY Black Star Promos",
    "diamond & pearl promos": "DP Black Star Promos",
    "heartgold & soulsilver promos": "HGSS Black Star Promos",
    "nintendo promos": "Nintendo Black Star Promos",
    "chasing glory": "Chasing Glory Together",   # China
}

# sets whose "Normal" print is called `unlimited` (they also have `firstEdition`)
UNLIMITED_SETS = {"base1", "base2", "base3", "base4", "base5", "gym1", "gym2",
                  "neo1", "neo2", "neo3", "neo4", "si1"}

LANG = {"English": "en", "German": "de", "French": "fr", "Italian": "it",
        "Spanish": "es", "Portuguese": "pt", "Dutch": "nl", "Polish": "pl",
        "Japanese": "ja", "Korean": "ko", "Chinese (S)": "zh",
        "Chinese (T)": "zh-hant", "Thai": "th", "Indonesian": "id"}
WESTERN = {"en", "de", "fr", "it", "es", "pt"}  # share the English catalog id

# language -> (set-list language to search, id suffix, masterset catalog, keep printed zero padding)
# The server rewrites the id suffix from language_code, so the suffix is for validation only.
# th / id are separate catalogs that the MCP refuses to write ("game not available through this interface").
CATALOG = {
    **{l: ("en", "", "pokemon", False) for l in WESTERN},
    "ja": ("ja", "-JA", "pokemon_ja", False),
    "ko": ("ja", "-KO", "pokemon_ja", False),       # Korean prints reuse the Japanese set ids
    "zh-hant": ("zh-hant", "-ZHT", "pokemon_ja", True),
    "zh": ("zh", "-ZH", "pokemon_zh", True),
}
UNSUPPORTED = {"th", "id", "nl", "pl"}

COND = {"Near Mint": "Near Mint", "Lightly Played": "Light Played",
        "Moderately Played": "Played", "Heavily Played": "Poor", "Damaged": "Poor"}

GRADED = re.compile(r"^(PSA|CGC|BGS|TAG|SGC|ACE)\s*([\d.]+)")

# exact-match variants (verified against the live catalog, see references/)
VARIANT_EXACT = {
    "Reverse Holo": "reverseHolofoil",
    "Normal Holo": "holofoil",
    "1st Edition": "firstEdition",
    "WOTC Stamp": "wStamp",
    "Energy Reverse Holo": "energyReverseHolofoil",
    "Love Ball Reverse Holo": "loveBallReverseHolofoil",
    "Master Ball Reverse Holo": "masterBallReverseHolofoil",
    "Build-A-Bear Workshop": "buildABearStamp",
    # single-print promos: basep-20 = normal only, mep-7 = holofoil only
    "Promo": "normal",
    "Non-holo": "normal",
    "Holo": "holofoil",
    "Cosmos Holo": "holofoil",
}
RE_POKEBALL = re.compile(r"^Pok.{1,2}\s?Ball Reverse Holo$")
RE_OTHERBALL = re.compile(r"^([A-Za-z]+) Ball Reverse Holo$")  # pattern only, NOT verified
RE_PRIZE_HOLO = re.compile(r"^Play!.*Cosmos Holo$")
RE_PRIZE_PLAIN = re.compile(r"^Play!.*Non-holo$")


def map_variant(v, set_id, has_first_ed=False):
    """Return CollectHolo variantKindCode or None when unknown.
    `Normal` is `unlimited` in sets that also have 1st Edition prints (evidence: a '1st Edition'
    row for the same expansion anywhere in the CSV, or the hardcoded Base-Neo list)."""
    if v == "Normal":
        return "unlimited" if (has_first_ed or set_id in UNLIMITED_SETS) else "normal"
    if v in VARIANT_EXACT:
        return VARIANT_EXACT[v]
    if RE_POKEBALL.match(v):
        return "pokeBallReverseHolofoil"
    m = RE_OTHERBALL.match(v)
    if m:
        return m.group(1).lower() + "BallReverseHolofoil"
    if RE_PRIZE_HOLO.match(v):
        return "playPokemonStampHolofoil"
    if RE_PRIZE_PLAIN.match(v):
        return "playPokemonStamp"
    return None


# (set-list language, TCGCollector name) -> CollectHolo set name. Best guesses: run with --variants to verify.
ALIAS_LANG = {
    ("ja", "scarlet & violet 151"): "pokémon card 151",
    ("ja", "scarlet & violet promos"): "scarlet & violet promos",
    ("zh", "shining synergy (shower)"): "shining synergy (bath)",
    ("zh", "happy set: trainer's pokémon"): "trainers' pokémon happy set",
    ("zh-hant", "scarlet & violet promos"): "sv-p traditional chinese promos",
    ("zh-hant", "mega evolution promos"): "m-p traditional chinese promos",
    ("zh-hant", "sword & shield promos"): "s-p traditional chinese promos",
    ("zh-hant", "sun & moon promos"): "sm-p traditional chinese promos",
    ("ja", "sun collection"): "collection sun",
    ("ja", "team rocket"): "rocket gang",
    ("ja", "miscellaneous promos"): "unnumbered promos",
    ("ja", "miscellaneous decks"): "id:hcg_ja",
    ("ja", "trainer battle decks"): "brock & misty trainer battle decks",
    ("zh", "primordial arts (overgrow)"): "primordial arts (flourish)",
    # sets whose id is missing from catalog_lists: "id:<setId>" (checked with the masterset preview, which echoes setName)
    ("zh", "start deck 100"): "id:CS4DaC",
    ("zh", "sword & shield promos"): "id:PROMO3",
}


def load_sets(path):
    """name(lower) -> list of (id, lang). Names are unique in the live list, but stay defensive."""
    sets = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            sets.setdefault(row["name"].lower(), []).append((row["id"], row["lang"]))
    return sets


def find_set(sets, name, set_lang):
    """Resolve a TCGCollector expansion name to a CollectHolo set id for one catalog language.
    Returns (id, None) or (None, reason)."""
    key = name.strip().lower()
    # per-language alias first, then the exact name in the target language, then the (English) alias
    candidates = []
    if (set_lang, key) in ALIAS_LANG:
        forced = ALIAS_LANG[(set_lang, key)]
        if forced.startswith("id:"):
            return forced[3:], None
        candidates.append(forced)
    candidates.append(key)
    candidates.append(ALIAS.get(key, key).lower())
    if candidates[-1].startswith("ex "):
        candidates.append(candidates[-1][3:])
    if set_lang == "zh-hant":
        candidates.append(key + " (traditional chinese)")
    for c in candidates:
        hits = [i for i, l in sets.get(c, []) if l == set_lang]
        if len(hits) == 1:
            return hits[0], None
        if len(hits) > 1:
            return None, "ambiguous-set"
    if any(sets.get(c) for c in candidates):
        return None, "needs-search (set exists only in another language catalog)"
    return None, "needs-search (set name not in sets.csv)"


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--csv", required=True, help="TCGCollector collection export")
    ap.add_argument("--name-regex", default=".", help="only cards whose name matches (default: all)")
    ap.add_argument("--region", default="All", help="TCG region column (International, Japan, ...) or All")
    ap.add_argument("--sets-csv", default=DEFAULT_SETS)
    ap.add_argument("--out", default="out")
    ap.add_argument("--batch-size", type=int, default=50, help="order lines per batch (max 100)")
    ap.add_argument("--variants", nargs="*", default=[],
                    help="saved diy_masterset_lookup kind=cards results (JSON files with {catalog, cards:[...]}); "
                         "used to auto-correct normal<->unlimited and to flag variants/languages the catalog lacks")
    ap.add_argument("--use-price-as-cost", action="store_true",
                    help="import the CSV Price column as unitPrice (it is a MARKET price, not what you paid)")
    a = ap.parse_args()
    if a.batch_size > 100 or a.batch_size < 1:
        sys.exit("--batch-size must be 1..100 (manage_order limit)")

    sets = load_sets(a.sets_csv)
    name_re = re.compile(a.name_regex)
    os.makedirs(os.path.join(a.out, "batches"), exist_ok=True)
    os.makedirs(os.path.join(a.out, "validate"), exist_ok=True)
    for sub in ("batches", "validate"):
        for fn in os.listdir(os.path.join(a.out, sub)):
            if fn.endswith(".json"):
                os.remove(os.path.join(a.out, sub, fn))

    with open(a.csv, newline="", encoding="utf-8-sig") as f:
        all_rows = list(csv.DictReader(f))
    # expansions that have 1st Edition prints (looked at over the WHOLE file, not just the filter)
    first_ed = {(r["Expansion"].lower(), r["Card language"]) for r in all_rows
                if "1st Edition" in r["Card variant"]}
    rows = [r for r in all_rows
            if name_re.search(r["Card name"])
            and (a.region == "All" or r["TCG region"] == a.region)]

    # saved diy_masterset_lookup results: (catalog, cardId) -> {variant: {languages}}
    known = {}
    for path in a.variants:
        with open(path, encoding="utf-8-sig") as f:
            doc = json.load(f)
        for c in doc.get("cards", []):
            known[(doc["catalog"], c["cardId"])] = {v: set(l) for v, l in c.get("variantLanguages", {}).items()}

    catalogs = {}           # externalProductId -> (masterset catalog, masterset cardId)
    lines = OrderedDict()   # merge key -> line dict
    graded = OrderedDict()
    unmapped = []

    def miss(r, reason):
        unmapped.append({"reason": reason, "name": r["Card name"], "number": r["Card number"],
                         "expansion": r["Expansion"], "variant": r["Card variant"],
                         "language": r["Card language"], "condition": r["Card condition"],
                         "quantity": r["Quantity"]})

    for r in rows:
        lang = LANG.get(r["Card language"])
        if not lang:
            miss(r, "unknown-language"); continue
        if lang in UNSUPPORTED:
            miss(r, "not-writable-via-mcp (%s)" % lang); continue
        set_lang, suffix, catalog, keep_pad = CATALOG[lang]

        keep_pad_row = keep_pad
        set_id, why = find_set(sets, r["Expansion"], set_lang)
        if not set_id and lang == "zh-hant":
            # some Traditional Chinese prints live under the Japanese set ids (sv2a_ja-175-ZHT)
            set_id, why2 = find_set(sets, r["Expansion"], "ja")
            keep_pad_row = False
            if not set_id:
                why = why2 if why2.startswith("ambiguous") else why
        if not set_id:
            miss(r, why); continue

        num = r["Card number"].split("/")[0].strip()
        if not num:
            # old JA sets print no number: use the single lookup card of that set (needs --variants)
            own = [cid for (cat, cid) in known if cat == catalog and cid.startswith(set_id + "-")]
            if len(own) != 1:
                miss(r, "no-card-number" + (" (lookup has %d cards in %s)" % (len(own), set_id) if known else " (pass --variants)")); continue
            num = own[0][len(set_id) + 1:]
        if num.isdigit() and not keep_pad_row:
            num = str(int(num))
        gem = re.fullmatch(r"(\d\d)(\d\d)", num)
        if gem and lang == "zh" and set_id.startswith("CBB"):   # Gem Pack: "0301/07" -> "03-01"
            num = "%s-%s" % gem.groups()
        base_id = "%s-%s" % (set_id, num)          # = masterset cardId
        card_id = base_id + suffix                  # = externalProductId (server re-derives the suffix from language)
        catalogs[card_id] = (catalog, base_id)

        has_first = (r["Expansion"].lower(), r["Card language"]) in first_ed
        variant = map_variant(r["Card variant"], set_id, has_first)
        if not variant:
            miss(r, "variant-unmapped: " + r["Card variant"]); continue

        qty = int(r["Quantity"] or 1)
        cond = r["Card condition"]

        g = GRADED.match(cond)
        if g:
            gk = (card_id, lang, variant, cond)
            if gk in graded:
                graded[gk]["quantityOrdered"] += qty
            else:
                graded[gk] = {"externalProductId": card_id, "languageCode": lang,
                              "variantKindCode": variant, "company": g.group(1),
                              "grade": float(g.group(2)), "quantityOrdered": qty, "source": cond}
            continue

        mapped = COND.get(cond)
        if not mapped and cond != "Unspecified":
            miss(r, "condition-unmapped: " + cond); continue

        price = None
        if a.use_price_as_cost:
            pm = re.match(r"^\$([\d.]+)", r.get("Price", ""))
            if pm:
                price = float(pm.group(1))

        mk = (card_id, lang, variant, mapped, price)
        if mk in lines:
            lines[mk]["quantityOrdered"] += qty
            continue
        line = OrderedDict(externalProductId=card_id, languageCode=lang,
                           variantKindCode=variant, quantityOrdered=qty)
        if mapped:
            line["condition"] = mapped
        if price is not None:
            line["unitPrice"] = price
        lines[mk] = line

    # ---- optional: check every line against saved catalog lookups ----
    fixed = checked = 0
    corrections = []
    if known:
        keep = OrderedDict()
        for mk, line in lines.items():
            cat, base = catalogs[line["externalProductId"]]
            vl = known.get((cat, base))
            if vl is None:
                keep[mk] = line; continue          # not covered by the supplied lookups: left as is
            checked += 1
            v = line["variantKindCode"]
            if v not in vl:
                alt = {"normal": "unlimited", "unlimited": "normal"}.get(v)
                if v == "holofoil" and set(vl) == {"normal"}:
                    alt = "normal"          # the card's only print: the CSV's "Normal Holo" is that print
                if v == "reverseHolofoil":
                    named = [x for x in vl if x.endswith("ReverseHolofoil")]
                    if len(named) == 1:
                        alt = named[0]      # e.g. Chinese energyReverseHolofoil
                if alt in vl:
                    corrections.append({"externalProductId": line["externalProductId"], "from": v, "to": alt})
                    line["variantKindCode"] = v = alt; fixed += 1
                else:
                    miss({"Card name": line["externalProductId"], "Card number": "", "Expansion": "",
                          "Card variant": v, "Card language": line["languageCode"],
                          "Card condition": line.get("condition", ""), "Quantity": line["quantityOrdered"]},
                         "variant-not-in-catalog (has: %s)" % ",".join(sorted(vl)))
                    continue
            if line["languageCode"] not in vl[v]:
                miss({"Card name": line["externalProductId"], "Card number": "", "Expansion": "",
                      "Card variant": v, "Card language": line["languageCode"],
                      "Card condition": line.get("condition", ""), "Quantity": line["quantityOrdered"]},
                     "language-not-available (has: %s)" % ",".join(sorted(vl[v])))
                continue
            keep[mk] = line
        lines = keep

    # corrections can make two lines identical: merge them
    merged = OrderedDict()
    for line in lines.values():
        k = (line["externalProductId"], line["languageCode"], line["variantKindCode"],
             line.get("condition"), line.get("unitPrice"))
        if k in merged:
            merged[k]["quantityOrdered"] += line["quantityOrdered"]
        else:
            merged[k] = line
    all_lines = list(merged.values())
    n_batches = 0
    for n_batches, chunk in enumerate(chunks(all_lines, a.batch_size), 1):
        with open(os.path.join(a.out, "batches", "batch-%03d.json" % n_batches), "w", encoding="utf-8") as f:
            json.dump(chunk, f, separators=(",", ":"))

    ids = sorted({l["externalProductId"] for l in all_lines} |
                 {g["externalProductId"] for g in graded.values()})
    with open(os.path.join(a.out, "distinct-ids.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(ids))
    n_val = 0
    by_catalog = OrderedDict()
    for i in ids:
        cat, base = catalogs[i]
        by_catalog.setdefault(cat, []).append(base)
    for cat, bases in by_catalog.items():
        for chunk in chunks(sorted(set(bases)), 200):
            n_val += 1
            targets = [{"catalog": cat, "cardId": b} for b in chunk]
            with open(os.path.join(a.out, "validate", "validate-%03d-%s.json" % (n_val, cat)), "w", encoding="utf-8") as f:
                json.dump({"version": 2, "progressMode": "any_language", "rules": None,
                           "manualTargets": targets, "exclusions": [], "alternativeGroups": []},
                          f, separators=(",", ":"))
    with open(os.path.join(a.out, "graded.json"), "w", encoding="utf-8") as f:
        json.dump(list(graded.values()), f, indent=2)
    if corrections:
        with open(os.path.join(a.out, "corrections.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=["externalProductId", "from", "to"])
            w.writeheader(); w.writerows(corrections)
    if unmapped:
        with open(os.path.join(a.out, "unmapped.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(unmapped[0].keys()))
            w.writeheader(); w.writerows(unmapped)

    summary = OrderedDict(
        csvRowsMatched=len(rows), orderLines=len(all_lines),
        units=sum(l["quantityOrdered"] for l in all_lines),
        distinctCardIds=len(ids), batches=n_batches, batchSize=a.batch_size,
        validationChunks=n_val, gradedSlabLines=len(graded), unmappedRows=len(unmapped),
        linesCheckedAgainstCatalog=checked, variantsAutoCorrected=fixed,
        # create + list_orders + confirm per batch, one preview per 200 ids, one for graded/sets
        estimatedMcpCalls=3 * n_batches + n_val + 1)
    with open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    print(json.dumps(summary, indent=2))
    if unmapped:
        print("Unmapped reasons:")
        for reason, n in Counter(u["reason"].split(":")[0] for u in unmapped).most_common():
            print("  %5d  %s" % (n, reason))


if __name__ == "__main__":
    main()

