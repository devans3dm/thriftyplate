"""Render a ThriftyPlate carousel (6 slides, 1080x1350 JPEG) from a priced meal."""
import base64, html
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
HANDLE = "@thriftyplate"
INK, KRAFT, ORANGE, OLIVE, TEXT = "#262626", "#E9DFCB", "#C25A24", "#4E5B36", "#1E1E1E"

def _b64(path):
    return "data:image/png;base64," + base64.b64encode(Path(path).read_bytes()).decode()

def money(x):
    return f"${x:,.2f}"

BASE_CSS = (ROOT / "assets" / "fonts.css").read_text() + f"""
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ width:1080px; height:1350px; background:{KRAFT}; color:{TEXT}; font-family:'Slab', serif; overflow:hidden; position:relative; }}
.pad {{ padding:90px 90px 0; }}
.kicker {{ font-size:30px; font-weight:700; letter-spacing:4px; text-transform:uppercase; color:{OLIVE}; }}
.h1 {{ font-family:'Oswald'; font-weight:700; font-size:104px; line-height:1.0; text-transform:uppercase; }}
.footer {{ position:absolute; left:90px; right:90px; bottom:60px; display:flex; justify-content:space-between; align-items:center; font-size:26px; font-weight:700; color:{OLIVE}; }}
.pager {{ display:flex; gap:10px; }} .dot {{ width:12px; height:12px; background:#C9C0AA; }} .dot.on {{ background:{INK}; width:36px; }}
.grain {{ position:absolute; inset:0; pointer-events:none; opacity:.35; }}
.box {{ background:#F7F2E8; border:4px solid {INK}; box-shadow:8px 8px 0 {INK}; }}
"""
GRAIN = ('<svg class="grain" width="1080" height="1350"><filter id="g"><feTurbulence type="fractalNoise" baseFrequency="0.85" '
         'numOctaves="3" seed="4"/><feColorMatrix values="0 0 0 0 0.25  0 0 0 0 0.2  0 0 0 0 0.12  0 0 0 0.35 0"/></filter>'
         '<rect width="100%" height="100%" filter="url(#g)"/></svg>')

def footer(i, n=6, dark=False):
    dots = "".join(f'<div class="dot{" on" if k == i else ""}"></div>' for k in range(n))
    style = ' style="color:#B9AE97"' if dark else ""
    return f'<div class="footer"{style}><span>{HANDLE}</span><div class="pager">{dots}</div></div>'

def slide_cover(m, art):
    n = m["nutrition"]
    title = html.escape(m["title"]).upper()
    art_html = (f'<img class="art" src="{_b64(art)}">' if art else
                f'<div class="noart">{money(m["per_serving"])}<span>a meal</span></div>')
    return f"""<style>
.title {{ position:absolute; left:80px; right:80px; top:80px; text-align:center; font-family:'Oswald'; font-weight:700;
  font-size:{118 if len(title) < 22 else 96}px; line-height:0.98; }}
.art {{ position:absolute; left:140px; top:330px; width:800px; height:800px; mix-blend-mode:multiply;
  -webkit-mask-image:radial-gradient(circle at 50% 50%, #000 62%, transparent 74%); }}
.noart {{ position:absolute; left:0; right:0; top:470px; text-align:center; font-family:'Oswald'; font-weight:700; font-size:300px;
  line-height:1; color:{INK}; }}
.noart span {{ display:block; font-family:'Slab'; font-size:48px; font-weight:800; letter-spacing:6px; text-transform:uppercase; color:{OLIVE}; margin-top:20px; }}
.stamp {{ position:absolute; right:70px; top:{330 if art else 300}px; width:230px; height:230px; border-radius:50%; background:{ORANGE};
  color:#FFF; transform:rotate(-10deg); display:{'flex' if art else 'none'}; flex-direction:column; align-items:center; justify-content:center;
  box-shadow:6px 6px 0 {INK}; }}
.stamp b {{ font-family:'Oswald'; font-size:78px; line-height:1; }} .stamp i {{ font-style:normal; font-size:24px; font-weight:800; letter-spacing:2px; }}
.strip {{ position:absolute; left:80px; right:80px; bottom:150px; background:{INK}; color:#F2EBDD; text-align:center; padding:22px;
  font-family:'Oswald'; font-weight:600; font-size:42px; letter-spacing:2px; }}
</style>
<div class="title">{title}</div>{art_html}
<div class="stamp"><b>{money(m["per_serving"])}</b><i>PER SERVING</i></div>
<div class="strip">{n["protein_g"]}G PROTEIN · {n["calories"]} CAL · {m["servings"]} SERVINGS</div>
{footer(0)}"""

def slide_groceries(m):
    rows = "".join(f"""<tr><td><div class="nm">{html.escape(i['name'])}</div><div class="pk">{html.escape(i['package'])} · {money(i['pkg_price'])}</div></td>
<td class="used">{html.escape(i['used'])}</td><td class="cost">{money(i['cost'])}</td></tr>""" for i in m["ingredients"])
    many = len(m["ingredients"]) > 8
    return f"""<style>
table {{ width:100%; border-collapse:collapse; margin-top:30px; }}
th {{ text-align:left; font-size:22px; letter-spacing:3px; text-transform:uppercase; color:{OLIVE}; padding-bottom:12px; border-bottom:4px solid {INK}; }}
th:last-child, td.cost {{ text-align:right; }}
td {{ padding:{7 if many else 10}px 0; border-bottom:2px solid #D3C7AE; }}
.nm {{ font-size:{30 if many else 33}px; font-weight:800; }} .pk {{ font-size:22px; color:#6B6455; margin-top:2px; }}
.used {{ font-size:26px; font-weight:700; color:#3C3A33; }} .cost {{ font-size:32px; font-weight:800; }}
.tot td {{ border-bottom:none; padding-top:16px; font-family:'Oswald'; font-weight:700; font-size:46px; }}
</style><div class="pad"><div class="kicker">Grocery list · Walmart</div><div class="h1" style="margin-top:12px">What to buy</div>
<table><tr><th>Item</th><th>You use</th><th>Cost</th></tr>{rows}
<tr class="tot"><td>Total</td><td></td><td class="cost" style="font-size:46px">{money(m["total"])}</td></tr></table></div>{footer(1)}"""

def slide_nutrition(m):
    n = m["nutrition"]
    tile = lambda v, u, l, big=False: (f'<div class="tile box{" big" if big else ""}"><div class="v">{v}<span>{u}</span></div><div class="l">{l}</div></div>')
    return f"""<style>
.grid {{ display:grid; grid-template-columns:1fr 1fr; gap:30px; margin-top:56px; }}
.tile {{ padding:38px 44px; }} .tile.big {{ grid-column:span 2; background:{INK}; color:#F2EBDD; }}
.tile .v {{ font-family:'Oswald'; font-weight:700; font-size:110px; line-height:1; }} .tile.big .v {{ font-size:150px; }}
.tile .v span {{ font-size:48px; margin-left:6px; }} .tile .l {{ font-size:28px; font-weight:800; letter-spacing:3px; text-transform:uppercase; margin-top:10px; color:{OLIVE}; }}
.tile.big .l {{ color:{ORANGE}; }} .note {{ margin-top:40px; font-size:24px; color:#6B6455; }}
</style><div class="pad"><div class="kicker">Per serving</div><div class="h1" style="margin-top:12px">Nutrition</div>
<div class="grid">{tile(n['protein_g'],'g','Protein',True)}{tile(n['calories'],'','Calories')}{tile(n['carbs_g'],'g','Carbs')}{tile(n['fat_g'],'g','Fat')}{tile(n['fiber_g'],'g','Fiber')}</div>
<div class="note">Calculated from USDA FoodData Central values. Estimates.</div></div>{footer(2)}"""

def slide_steps(m):
    def ic(k, s):
        p = ROOT / "assets" / "steps" / f"{s['icon']}.png" if s.get("icon") else None
        img = f'<img src="{_b64(p)}">' if p and p.exists() else ""
        return f'<div class="ic{" none" if not img else ""}">{img}<div class="num">{k+1}</div></div>'
    steps = "".join(f'<div class="st">{ic(k, s)}<div class="tx">{html.escape(s["text"])}'
                    f'{"<div class=tipline>" + html.escape(m["tip"]) + "</div>" if k == len(m["steps"]) - 1 else ""}</div></div>'
                    for k, s in enumerate(m["steps"]))
    h = 930 // max(len(m["steps"]), 1)
    return f"""<style>
.st {{ display:flex; gap:34px; align-items:center; height:{min(h, 200)}px; border-bottom:2px dashed #BFB197; }} .st:last-child {{ border-bottom:none; }}
.ic {{ position:relative; flex:none; width:168px; height:168px; }} .ic.none {{ height:70px; }}
.ic img {{ width:168px; height:168px; mix-blend-mode:multiply; filter:contrast(1.08); -webkit-mask-image:radial-gradient(circle, #000 58%, transparent 72%); }}
.num {{ position:absolute; left:-12px; top:-4px; width:58px; height:58px; background:{INK}; color:#FFF; font-family:'Oswald'; font-weight:700;
  font-size:34px; display:flex; align-items:center; justify-content:center; box-shadow:4px 4px 0 {ORANGE}; }}
.ic.none .num {{ left:60px; top:6px; }}
.tx {{ font-size:33px; font-weight:700; line-height:1.28; }}
.tipline {{ margin-top:10px; font-size:24px; font-weight:700; color:{ORANGE}; text-transform:uppercase; letter-spacing:1px; }}
</style><div class="pad"><div class="kicker">How to make it</div><div class="h1" style="margin-top:12px">How to make it</div>
<div style="margin-top:18px">{steps}</div></div>{footer(3)}""".replace('<div class="kicker">How to make it</div>', '<div class="kicker">Step by step</div>')

def slide_cta(m, price_note):
    return f"""<style>body {{ background:{INK}; color:#F2EBDD; }}
.wrap {{ position:absolute; inset:0; display:flex; flex-direction:column; justify-content:center; padding:0 90px; }}
.big {{ font-family:'Oswald'; font-weight:700; font-size:122px; line-height:1.0; }} .big em {{ font-style:normal; color:{ORANGE}; }}
.sub {{ font-size:40px; font-weight:700; margin-top:40px; line-height:1.35; color:#D9D0BF; }}
.btn {{ display:inline-block; margin-top:60px; background:{ORANGE}; color:#FFF; font-size:40px; font-weight:800; padding:26px 44px; }}
.fine {{ position:absolute; left:90px; right:90px; bottom:130px; font-size:24px; color:#B9AE97; }}
</style><div class="wrap"><div class="big">Save this for your next <em>grocery run.</em></div>
<div class="sub">A new healthy meal every day,<br>with real prices and macros.</div><div><div class="btn">Follow {HANDLE}</div></div></div>
<div class="fine">{html.escape(price_note)}</div>{footer(4, dark=True)}"""

def slide_cost(m):
    ings = sorted(m["ingredients"], key=lambda i: -i["cost"])
    top = max(ings[0]["cost"], 0.01)
    bars = "".join(f"""<div class="row"><div class="lbl">{html.escape(i['name'])}</div><div class="track"><div class="bar" style="width:{max(i['cost']/top*100, 2):.1f}%"></div></div>
<div class="amt">{money(i['cost'])}</div></div>""" for i in ings)
    return f"""<style>
.eq {{ display:flex; align-items:center; gap:26px; margin-top:50px; font-family:'Oswald'; font-weight:700; }}
.eq .b {{ padding:24px 30px; text-align:center; }} .eq .v {{ font-size:62px; }} .eq .l {{ font-family:'Slab'; font-size:22px; font-weight:800; letter-spacing:2px; text-transform:uppercase; color:{OLIVE}; }}
.eq .op {{ font-size:60px; color:{OLIVE}; }} .eq .hi {{ background:{ORANGE}; color:#FFF; }} .eq .hi .l {{ color:#FFF; }}
.rows {{ margin-top:56px; }} .row {{ display:flex; align-items:center; gap:20px; margin-bottom:{30 if len(ings) > 8 else 38}px; }}
.lbl {{ width:360px; font-size:28px; font-weight:700; }} .track {{ flex:1; height:34px; background:#D3C7AE; }} .bar {{ height:100%; background:{INK}; }}
.amt {{ width:120px; text-align:right; font-size:30px; font-weight:800; }}
</style><div class="pad"><div class="kicker">The math</div><div class="h1" style="margin-top:12px">Cost per meal</div>
<div class="eq"><div class="b box"><div class="v">{money(m['total'])}</div><div class="l">Total</div></div><div class="op">÷</div>
<div class="b box"><div class="v">{m['servings']}</div><div class="l">Servings</div></div><div class="op">=</div>
<div class="b box hi"><div class="v">{money(m['per_serving'])}</div><div class="l">Per meal</div></div></div>
<div class="rows">{bars}</div></div>{footer(5)}"""

def render(m, out_dir, price_note, art=None, chrome=None):
    slides = [slide_cover(m, art), slide_groceries(m), slide_nutrition(m), slide_steps(m), slide_cta(m, price_note), slide_cost(m)]
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    paths = []
    with sync_playwright() as p:
        b = p.chromium.launch(**({"executable_path": chrome} if chrome else {}))
        pg = b.new_page(viewport={"width": 1080, "height": 1350})
        for k, s in enumerate(slides, 1):
            pg.set_content(f"<html><head><style>{BASE_CSS}</style></head><body>{s}{GRAIN}</body></html>")
            pg.wait_for_timeout(200)
            path = out / f"{m['slug']}-{k}.jpg"
            pg.screenshot(path=str(path), type="jpeg", quality=92)
            paths.append(path)
        b.close()
    return paths
