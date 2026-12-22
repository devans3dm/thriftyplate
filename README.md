# ThriftyPlate

Daily posting system for [@thriftyplate](https://www.instagram.com/thriftyplate): healthy meals under $3 a serving, with Walmart prices and macros.

## How a day works
1. GitHub Actions runs `pipeline/post.py` at 11:30 AM Eastern.
2. It picks the next meal in `data/recipes.json` that hasn't been posted (`state/posted.json`). Meals never repeat, so new ones have to be added before the list runs out.
3. It prices the meal from `data/prices.csv`, which the "Weekly Walmart price check" workflow refreshes every Sunday from Walmart.com (through Apify). A looked-up price that changed more than 40% or didn't match the product is not used; the run log lists it under FLAGGED.
4. Checks: the meal has cover art (`assets/covers/<slug>.png`), every ingredient has a price, cost is $3.00 a serving or less, calories are 250–1,100, protein is at least 15 g. A meal that fails is skipped and the next one is used.
5. It renders 6 slides (cover, what to buy, nutrition, how to make it, save this, cost per meal), commits them to `posts/<date>/`, and publishes a carousel through the Instagram API.

## Upkeep
- None for prices. Glance at the Sunday price-check log now and then for FLAGGED items.
- Download new sketches from the "ThriftyPlate Art" folder in Canva and send them to Claude to add to `assets/covers/` (named after the meal's slug). Meals without a sketch are skipped: nothing posts without cover art.

## Test without posting
Actions tab → "Daily ThriftyPlate post" → Run workflow (leave "dry run" checked). The slides appear as a downloadable artifact.

## Secrets
`IG_ACCESS_TOKEN` and `APIFY_TOKEN` (Settings → Secrets and variables → Actions). Never commit tokens to this repository: it is public so Instagram can fetch the slide images.
