"""Weekly price robot: look up each ingredient on Walmart.com through Apify and update data/prices.csv.

A looked-up price is used only if it passes the checks below; otherwise the old price is kept and the
item is listed under FLAGGED in the log. Environment: APIFY_TOKEN (secret), DRY_RUN=1 to report only.
"""
import csv, json, os, re, sys, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "prices.csv"
ACTOR = "tri_angle~walmart-fast-product-scraper"
MAX_CHANGE = 0.40  # a price that moved more than 40% in one check is treated as a bad match

def search(query, token):
    url = f"https://api.apify.com/v2/acts/{ACTOR}/run-sync-get-dataset-items?token={token}&timeout=180"
    body = {"startUrls": [{"url": "https://www.walmart.com/search?q=" + urllib.parse.quote(query)}],
            "maxItems": 8, "maxItemsPerStartUrl": 8}
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=240).read())

def money(v):
    if v is None: return None
    if isinstance(v, (int, float)): return float(v)
    m = re.search(r"(\d+(?:\.\d+)?)", str(v).replace(",", ""))
    return float(m.group(1)) if m else None

def item_price(it):
    pi = it.get("priceInfo") or {}
    for v in (pi.get("price"), pi.get("currentPrice"), it.get("price"), it.get("currentPrice")):
        p = money(v.get("price") if isinstance(v, dict) else v)
        if p: return p
    return None

def unit_price_per_lb(it):
    pi = it.get("priceInfo") or {}
    u = str(pi.get("unitPrice") or it.get("unitPrice") or "").lower()
    p = money(u)
    if not p: return None
    if "/lb" in u: return p
    if "¢/oz" in u or "c/oz" in u: return round(p / 100 * 16, 2)
    if "/oz" in u: return round(p * 16, 2)
    return None

def pick(items, rule):
    for it in items:
        name = str(it.get("name") or it.get("title") or "").lower()
        if not all(w in name for w in rule["must"]): continue
        if rule.get("size") and rule["size"] != "each" and rule["size"].lower() not in name: continue
        price = unit_price_per_lb(it) if rule.get("unit") == "lb" else item_price(it)
        if price: return price, name
    return None, None

def main():
    token = os.environ["APIFY_TOKEN"]
    rules = {k: v for k, v in json.loads((ROOT / "data" / "price_queries.json").read_text()).items() if not k.startswith("_")}
    rows = list(csv.DictReader(CSV_PATH.open()))
    fields = list(rows[0].keys())
    updated, flagged = [], []
    for r in rows:
        rule = rules.get(r["ID"])
        if not rule: continue
        old = float(r["Walmart price ($)"])
        try:
            new, name = pick(search(rule["q"], token), rule)
        except Exception as e:
            flagged.append(f"{r['ID']}: lookup failed ({str(e)[:80]})"); continue
        if not new:
            flagged.append(f"{r['ID']}: no matching product found"); continue
        if abs(new - old) / old > MAX_CHANGE:
            flagged.append(f"{r['ID']}: {name!r} at ${new:.2f} vs ${old:.2f} last time (kept old price)"); continue
        r["Walmart price ($)"] = f"{new:.2f}"
        r["Last checked"] = date.today().isoformat()
        updated.append(f"{r['ID']}: ${old:.2f} -> ${new:.2f}")
    print(f"UPDATED ({len(updated)}):", *updated, sep="\n  ")
    print(f"FLAGGED ({len(flagged)}):", *flagged, sep="\n  ")
    if os.environ.get("DRY_RUN") == "1": return
    with CSV_PATH.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)

if __name__ == "__main__":
    main()
