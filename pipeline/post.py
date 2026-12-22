"""Daily ThriftyPlate post: pick the next meal, price it from the Google Sheet, check it, render it, publish it.

Environment:
  IG_ACCESS_TOKEN  (secret)  Meta system-user token
  IG_USER_ID                 Instagram account ID
  SHEET_ID                   Google Sheet with the Prices tab (shared as "anyone with the link can view")
  IMAGE_BASE_URL             public base URL the committed images are served from
  DRY_RUN=1                  render and check only; don't publish
"""
import csv, io, json, os, subprocess, sys, time, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import render
from caption import build_caption

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "state" / "posted.json"
GRAPH = "https://graph.facebook.com/v25.0"
MAX_PER_SERVING = 3.00

def fetch_prices():
    sheet, text = os.environ.get("SHEET_ID"), None
    if sheet:
        url = f"https://docs.google.com/spreadsheets/d/{sheet}/gviz/tq?tqx=out:csv&sheet=Prices"
        try:
            text = urllib.request.urlopen(url, timeout=30).read().decode("utf-8")
            if not text.startswith('"ID"') and not text.startswith("ID"):
                raise ValueError("sheet is not shared for link viewing")
            print("Prices: Google Sheet")
        except Exception as e:
            print(f"Prices: Google Sheet unavailable ({e}); using data/prices.csv")
            text = None
    if text is None:
        text = (ROOT / "data" / "prices.csv").read_text()
    rows = list(csv.DictReader(io.StringIO(text)))
    num = lambda v: float(str(v).replace("$", "").replace(",", "") or 0)
    prices = {}
    for r in rows:
        if not r.get("ID"):
            continue
        prices[r["ID"]] = {"name": r["Item"], "package": r["Package"], "grams": num(r["Package grams"]),
                           "price": num(r["Walmart price ($)"]), "checked": r.get("Last checked", ""),
                           "n": [num(r[k]) for k in ("Calories per 100 g", "Protein per 100 g", "Carbs per 100 g",
                                                     "Fat per 100 g", "Fiber per 100 g")]}
    return prices

def price_meal(meal, prices):
    problems, items, total, nut = [], [], 0.0, [0.0] * 5
    for ing in meal["ingredients"]:
        p = prices.get(ing["id"])
        if not p or p["price"] <= 0 or p["grams"] <= 0:
            problems.append(f"no price for {ing['id']}")
            continue
        cost = round(p["price"] * ing["grams"] / p["grams"], 2)
        total += cost
        nut = [a + b * ing["grams"] / 100 for a, b in zip(nut, p["n"])]
        items.append({"name": p["name"], "package": p["package"], "pkg_price": p["price"], "used": ing["used"], "cost": cost})
    s = meal["servings"]
    m = dict(meal, ingredients=items, total=round(total, 2), per_serving=round(total / s, 2),
             nutrition=dict(zip(["calories", "protein_g", "carbs_g", "fat_g", "fiber_g"], [round(x / s) for x in nut])))
    n = m["nutrition"]
    if m["per_serving"] > MAX_PER_SERVING: problems.append(f"cost {m['per_serving']} is over ${MAX_PER_SERVING:.2f}")
    if not 250 <= n["calories"] <= 1100: problems.append(f"calories {n['calories']} out of range")
    if n["protein_g"] < 15: problems.append(f"protein {n['protein_g']}g is too low")
    return m, problems

def graph(path, params, method="POST"):
    data = urllib.parse.urlencode(params).encode()
    url = f"{GRAPH}/{path}"
    req = urllib.request.Request(url, data=data if method == "POST" else None, method=method)
    if method == "GET":
        req = urllib.request.Request(url + "?" + urllib.parse.urlencode(params))
    try:
        return json.loads(urllib.request.urlopen(req, timeout=60).read())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"Instagram API error on {path}: {e.read().decode()[:500]}")

def wait_ready(container, token):
    for _ in range(30):
        st = graph(container, {"fields": "status_code", "access_token": token}, "GET").get("status_code")
        if st == "FINISHED": return
        if st in ("ERROR", "EXPIRED"): raise RuntimeError(f"container {container} status {st}")
        time.sleep(5)
    raise RuntimeError(f"container {container} not ready in time")

def publish(urls, caption):
    token, user = os.environ["IG_ACCESS_TOKEN"], os.environ["IG_USER_ID"]
    children = []
    for u in urls:
        c = graph(f"{user}/media", {"image_url": u, "is_carousel_item": "true", "access_token": token})["id"]
        children.append(c)
    for c in children: wait_ready(c, token)
    carousel = graph(f"{user}/media", {"media_type": "CAROUSEL", "children": ",".join(children), "caption": caption,
                                       "access_token": token})["id"]
    wait_ready(carousel, token)
    return graph(f"{user}/media_publish", {"creation_id": carousel, "access_token": token})["id"]

def main():
    recipes = json.loads((ROOT / "data" / "recipes.json").read_text())["meals"]
    state = json.loads(STATE.read_text()) if STATE.exists() else {"posted": []}
    done = {p["slug"] for p in state["posted"]}
    queue = [m for m in recipes if m["slug"] not in done]  # every meal posts once; never repeat
    print(f"{len(queue)} unposted meals left in data/recipes.json")
    prices = fetch_prices()
    today = date.today().isoformat()
    month = date.today().strftime("%b %Y")
    note = f"Est. Walmart prices, Cleveland OH, {month}. Prices vary by store."
    for meal in queue:
        art = ROOT / "assets" / "covers" / f"{meal['slug']}.png"
        if not art.exists():
            print(f"SKIP {meal['title']}: no cover art (assets/covers/{art.name})")
            continue
        m, problems = price_meal(meal, prices)
        if problems:
            print(f"SKIP {meal['title']}: {'; '.join(problems)}")
            continue
        out = ROOT / "posts" / today
        paths = render(m, out, note, art, os.environ.get("CHROME_PATH"))
        caption = build_caption(m, month)
        (out / "caption.txt").write_text(caption)
        print(f"Rendered {m['title']}: ${m['per_serving']:.2f}/serving, {m['nutrition']['protein_g']}g protein")
        if os.environ.get("DRY_RUN") == "1":
            print(caption); return
        subprocess.run(["git", "add", str(out)], check=True, cwd=ROOT)
        subprocess.run(["git", "commit", "-m", f"Slides for {today}: {m['title']}"], check=True, cwd=ROOT)
        subprocess.run(["git", "push"], check=True, cwd=ROOT)
        base = os.environ["IMAGE_BASE_URL"].rstrip("/")
        urls = [f"{base}/posts/{today}/{p.name}" for p in paths]
        time.sleep(20)  # give the image host a moment to serve the new files
        media_id = publish(urls, caption)
        state["posted"].append({"date": today, "slug": m["slug"], "media_id": media_id, "per_serving": m["per_serving"]})
        STATE.parent.mkdir(exist_ok=True)
        STATE.write_text(json.dumps(state, indent=1))
        subprocess.run(["git", "add", str(STATE)], check=True, cwd=ROOT)
        subprocess.run(["git", "commit", "-m", f"Posted {m['title']}"], check=True, cwd=ROOT)
        subprocess.run(["git", "push"], check=True, cwd=ROOT)
        print(f"Published {m['title']} (media {media_id})")
        return
    sys.exit("Nothing posted: no unposted meal has cover art and passes the checks. See the SKIP lines above.")

if __name__ == "__main__":
    main()
