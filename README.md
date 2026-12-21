# ThriftyPlate

Daily posting system for [@thriftyplate](https://www.instagram.com/thriftyplate): healthy meals under $3 a serving, with Walmart prices and macros.

## How a day works
1. GitHub Actions runs `pipeline/post.py` at 11:30 AM Eastern.
2. It picks the next meal in `data/recipes.json` that hasn't been posted (`state/posted.json`).
3. It pulls current prices and nutrition from the **Prices** tab of the Google Sheet "ThriftyPlate Prices and Meals".
4. Checks: every ingredient has a price, cost is $3.00 a serving or less, calories are 250–1,100, protein is at least 15 g. A meal that fails is skipped and the next one is used.
5. It renders 6 slides (cover, what to buy, nutrition, how to make it, save this, cost per meal), commits them to `posts/<date>/`, and publishes a carousel through the Instagram API.

## Weekly upkeep (about 10 minutes)
- Update changed prices in the blue cells of the Prices tab.
- Download new sketches from the "ThriftyPlate Art" folder in Canva and send them to Claude to add to `assets/covers/` (named after the meal's slug). Meals without a sketch get a typographic cover.

## Test without posting
Actions tab → "Daily ThriftyPlate post" → Run workflow (leave "dry run" checked). The slides appear as a downloadable artifact.

## Secrets
`IG_ACCESS_TOKEN` (Settings → Secrets and variables → Actions). Never commit tokens to this repository: it is public so Instagram can fetch the slide images.
