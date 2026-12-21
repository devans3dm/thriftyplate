"""Weekly price robot: look up each ingredient on Walmart.com through Apify and update data/prices.csv.

A looked-up price is used only if it passes the checks below; otherwise the old price is kept and the
item is listed under FLAGGED in the log. Environment: APIFY_TOKEN (secret), DRY_RUN=1 to report only.
"""
import csv, json, os, re, sys, time, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "prices.csv"
ACTOR = "jamhimself~walmart-search-scraper"
MAX_CHANGE = float(os.environ.get("MAX_CHANGE") or 0.40)  # a bigger one-week move is treated as a bad match
SKIP_WORDS = ("organic", "pack)", "-pack", " pack", "multipack", "variety")

def _api(path, token, body=None):
    url = f"https://api.apify.com/v2/{path}{'&' if '?' in path else '?'}token={token}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())

def search_all(queries, token):
    """One Apify run for every query; waits for it to finish, then reads rows tagged with their searchQuery."""
    run = _api(f"acts/{ACTOR}/runs", token, {"searchQueries": queries, "maxResults": 4})["data"]
    for _ in range(120):  # up to about 20 minutes
        if run["status"] in ("SUCCEEDED", "FAILED", "ABORTED", "TIMED-OUT"):
            break
        time.sleep(10)
        run = _api(f"actor-runs/{run['id']}", token)["data"]
    if run["status"] != "SUCCEEDED":
        raise RuntimeError(f"Apify run ended with status {run['status']}")
    rows = _api(f"datasets/{run['defaultDatasetId']}/items?clean=true&format=json", token)
    by_query = {}
    for r in rows:
        by_query.setdefault(r.get("searchQuery"), []).append(r)
    print(f"Apify returned {len(rows)} listings for {len(by_query)} searches")
    return by_query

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
    """Per-pound price from the listing name's weight, e.g. '... 2.5 lb Tray' at $7.45 -> $2.98/lb."""
    price = item_price(it)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(lb|lbs|pound)", str(it.get("name", "")).lower())
    if not price or not m or float(m.group(1)) <= 0: return None
    return round(price / float(m.group(1)), 2)

def pick(items, rule):
    items = sorted(items, key=lambda it: bool(it.get("sponsored")))  # prefer non-sponsored listings
    for it in items:
        name = str(it.get("name") or it.get("title") or "").lower()
        if not all(w in name for w in rule["must"]): continue
        if any(w in name for w in SKIP_WORDS): continue
        if rule["q"].lower().startswith("great value") and "great value" not in name: continue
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
    try:
        results = search_all([rules[r["ID"]]["q"] for r in rows if r["ID"] in rules], token)
    except Exception as e:
        sys.exit(f"Apify lookup failed: {str(e)[:200]}. No prices changed.")
    for r in rows:
        rule = rules.get(r["ID"])
        if not rule: continue
        old = float(r["Walmart price ($)"])
        new, name = pick(results.get(rule["q"], []), rule)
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
