#!/usr/bin/env python3
"""Turn a TCGCollector collection CSV into CollectHolo-ready order batches
WITHOUT spending any MCP calls. Python 3.8+, standard library only.

- Derives externalProductId as <setId>-<number> from data/sets-en.csv
  (English-catalog cards: International region, Western languages).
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
  python prepare_import.py --csv collection.csv --name-regex Psyduck --out out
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
DEFAULT_SETS = os.path.join(HERE, "..", "data", "sets-en.csv")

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
}

# sets whose "Normal" print is called `unlimited` (they also have `firstEdition`)
UNLIMITED_SETS = {"base1", "base2", "base3", "base4", "base5", "gym1", "gym2",
                  "neo1", "neo2", "neo3", "neo4", "si1"}

LANG = {"English": "en", "German": "de", "French": "fr", "Italian": "it",
        "Spanish": "es", "Portuguese": "pt", "Dutch": "nl", "Polish": "pl",
        "Japanese": "ja", "Korean": "ko", "Chinese (S)": "zh",
        "Chinese (T)": "zh-hant", "Thai": "th", "Indonesian": "id"}
WESTERN = {"en", "de", "fr", "it", "es", "pt"}  # share the English catalog id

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


def map_variant(v, set_id):
    """Return CollectHolo variantKindCode or None when unknown."""
    if v == "Normal":
        return "unlimited" if set_id in UNLIMITED_SETS else "normal"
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


def load_sets(path):
    sets = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            sets[row["name"].lower()] = row["id"]
    return sets


def chunks(seq, n):
    for i in range(0, len(seq), n):
        yield seq[i:i + n]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--csv", required=True, help="TCGCollector collection export")
    ap.add_argument("--name-regex", default=".", help="only cards whose name matches (default: all)")
    ap.add_argument("--region", default="International", help="TCG region column, or All")
    ap.add_argument("--sets-csv", default=DEFAULT_SETS)
    ap.add_argument("--out", default="out")
    ap.add_argument("--batch-size", type=int, default=50, help="order lines per batch (max 100)")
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
        rows = [r for r in csv.DictReader(f)
                if name_re.search(r["Card name"])
                and (a.region == "All" or r["TCG region"] == a.region)]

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
        if lang not in WESTERN or r["TCG region"] != "International":
            miss(r, "needs-search (non-English catalog id)"); continue

        key = r["Expansion"].strip().lower()
        if key in ALIAS:
            key = ALIAS[key].lower()
        elif key not in sets and key.startswith("ex "):
            key = key[3:]
        if key not in sets:
            miss(r, "set-not-in-sets-en.csv"); continue
        set_id = sets[key]

        num = r["Card number"].split("/")[0].strip()
        if not num:
            miss(r, "no-card-number"); continue
        if num.isdigit():
            num = str(int(num))
        card_id = "%s-%s" % (set_id, num)

        variant = map_variant(r["Card variant"], set_id)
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

    all_lines = list(lines.values())
    n_batches = 0
    for n_batches, chunk in enumerate(chunks(all_lines, a.batch_size), 1):
        with open(os.path.join(a.out, "batches", "batch-%03d.json" % n_batches), "w", encoding="utf-8") as f:
            json.dump(chunk, f, separators=(",", ":"))

    ids = sorted({l["externalProductId"] for l in all_lines} |
                 {g["externalProductId"] for g in graded.values()})
    with open(os.path.join(a.out, "distinct-ids.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(ids))
    n_val = 0
    for n_val, chunk in enumerate(chunks(ids, 200), 1):
        targets = [{"catalog": "pokemon", "cardId": i} for i in chunk]
        with open(os.path.join(a.out, "validate", "validate-%03d.json" % n_val), "w", encoding="utf-8") as f:
            json.dump({"version": 2, "progressMode": "any_language", "rules": None,
                       "manualTargets": targets, "exclusions": [], "alternativeGroups": []},
                      f, separators=(",", ":"))
    with open(os.path.join(a.out, "graded.json"), "w", encoding="utf-8") as f:
        json.dump(list(graded.values()), f, indent=2)
    if unmapped:
        with open(os.path.join(a.out, "unmapped.csv"), "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(unmapped[0].keys()))
            w.writeheader(); w.writerows(unmapped)

    summary = OrderedDict(
        csvRowsMatched=len(rows), orderLines=len(all_lines),
        units=sum(l["quantityOrdered"] for l in all_lines),
        distinctCardIds=len(ids), batches=n_batches, batchSize=a.batch_size,
        validationChunks=n_val, gradedSlabLines=len(graded), unmappedRows=len(unmapped),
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
