"""Template captions (no AI needed). Hooks rotate so posts don't read the same every day."""
import re

HOOKS = [
    "{title} for {price} a serving. {protein}g protein, {servings} meals.",
    "{servings} meals for {total}. That's {price} a plate with {protein}g protein.",
    "Cheaper than a drive-thru: {title} at {price} a serving.",
    "{protein}g of protein for {price}. Meal prep {title} this week.",
    "Feed yourself all week for {total}: {title}, {price} a serving.",
]
TAGS = ["#mealprep", "#budgetmeals", "#highprotein", "#cheapeats"]

def _tag(title):
    return "#" + re.sub(r"[^a-z0-9]", "", title.lower().split("&")[0])

def build_caption(m, month):
    n = m["nutrition"]
    f = dict(title=m["title"], price=f"${m['per_serving']:.2f}", total=f"${m['total']:.2f}",
             protein=n["protein_g"], servings=m["servings"])
    hook = HOOKS[sum(map(ord, m["slug"])) % len(HOOKS)].format(**f)
    groceries = "\n".join(f"• {i['used']} {i['name'].lower()} – ${i['cost']:.2f}" for i in m["ingredients"])
    steps = "\n".join(f"{k}. {s['text']}" for k, s in enumerate(m["steps"], 1))
    return f"""{hook}

Cheap high-protein meal prep from Walmart: {f['total']} for the whole batch. Save this for your next grocery run 📌

🛒 WHAT TO BUY (Walmart)
{groceries}

👨‍🍳 HOW TO MAKE IT
{steps}

🥡 {m['tip']}

📊 PER SERVING: {n['calories']} cal · {n['protein_g']}g protein · {n['carbs_g']}g carbs · {n['fat_g']}g fat · {n['fiber_g']}g fiber
💸 {f['total']} total ÷ {m['servings']} = {f['price']} per meal

Prices from Walmart, Cleveland OH, {month}. Yours may vary by store.

👉 Follow @thriftyplate for a new cheap, healthy meal every day.
What should I make next? Drop it below 👇

{' '.join(TAGS + [_tag(m['title'])])}"""
