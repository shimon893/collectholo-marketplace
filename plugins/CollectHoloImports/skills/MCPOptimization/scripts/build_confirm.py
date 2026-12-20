#!/usr/bin/env python3
"""Build the `confirmLines` array for `manage_order action=confirm` from a saved `list_orders` result.

Why: list_orders returns ~250 tokens per line; retyping 100 itemIds into the confirm call is slow and
error-prone. Large tool results are saved to a file by the client - point this script at that file
(or at a file you pasted the JSON into) and paste the short output instead.

    python build_confirm.py <list_orders_result.json> [--order-id ID] [--out confirm.json]

- Picks the order with --order-id, or the only/first order in the file.
- Skips lines that are fully received (quantityReceived >= quantityOrdered).
- receiveQuantity = quantityOrdered - quantityReceived (override all with --qty-from-ordered false is not needed).
- Splits into chunks of 100 (the confirm limit): writes confirm-1.json, confirm-2.json ... when --out is given.
- The tool result file may wrap the JSON in {"result": ...} or a text envelope; the first JSON object that has
  an "orders" array is used.
"""
import argparse, json, os, sys


def find_orders(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get("orders"), list):
            return obj["orders"]
        for v in obj.values():
            r = find_orders(v)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_orders(v)
            if r:
                return r
    elif isinstance(obj, str) and '"orders"' in obj:
        try:
            return find_orders(json.loads(obj))
        except ValueError:
            return None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--order-id")
    ap.add_argument("--out")
    a = ap.parse_args()
    with open(a.file, encoding="utf-8-sig") as f:
        doc = json.load(f)
    orders = find_orders(doc)
    if not orders:
        sys.exit("no orders array found")
    order = next((o for o in orders if o["id"] == a.order_id), None) if a.order_id else orders[0]
    if not order:
        sys.exit("order id not found")
    lines = []
    for l in order["lines"]:
        rest = l["quantityOrdered"] - l.get("quantityReceived", 0)
        if rest > 0:
            lines.append({"itemId": l["itemId"], "receiveQuantity": rest})
    chunks = [lines[i:i + 100] for i in range(0, len(lines), 100)]
    print("orderId=%s lines=%d chunks=%d" % (order["id"], len(lines), len(chunks)), file=sys.stderr)
    for n, c in enumerate(chunks, 1):
        text = json.dumps(c, separators=(",", ":"))
        if a.out:
            base, ext = os.path.splitext(a.out)
            with open("%s-%d%s" % (base, n, ext or ".json"), "w", encoding="utf-8") as f:
                f.write(text)
        else:
            print(text)


if __name__ == "__main__":
    main()
