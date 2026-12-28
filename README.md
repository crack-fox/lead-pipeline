# Lead Pipeline

This project finds local trade businesses in NSW that need a better website, ranks the best ones first, and builds a safe checklist of who to contact. It is built to run on a $0 budget using Python, GitHub Actions, and Windows PowerShell.

## What We Are Trying to Build

We want a simple, repeatable system that finds good local businesses with weak or missing websites, so we can offer to build or fix them without wasting money or spamming anyone.

* **Spend $0 on data:** Every Google API call counts. We save what we already looked up so we never pay twice for the same business.
* **Pick the best leads first:** A business with great reviews (50+ reviews, 4.5+ stars) but a slow or broken website (**Segment B**) is much easier to help than a brand-new business with no site (**Segment A**). We put Segment B at the top.
* **Stay legal and polite:** Australia has strict anti-spam rules (Spam Act 2003). Every lead starts marked as `needs_review` so a real person checks it before sending any message.
* **Keep it easy to share:** Small pull requests, clear tests, and simple file formats mean anyone jumping into the repo can see how it works in a few minutes.

## How It Works

1. **Find leads (`leads.csv`):** Saves each business's Google `place_id` and the search term that found it (`source_query`, like `plumber`).
2. **Score leads (`score.py`, `scored.csv`, `scored_v2.csv`):** Checks if the business has a website, how fast it loads on mobile, and basic tech signs (like whether it uses Wix or has missing mobile settings).
3. **Rank leads (`rank_v2.py`, `outreach_queue_v2.csv`):** Joins the files together, puts Segment B above Segment A, and writes out the final list to review.
4. **Test everything (`tests/`):** Quick automated checks make sure our scoring and ranking math never breaks.

## What Is Next

* **Save contact details once:** Update `score.py` to save each business's name, phone, website, address, rating, and review count into a private local file (`details_cache.csv`) during the API call it already makes.
* **Use that cache in ranking:** Let `rank_v2.py` read `details_cache.csv` so the outreach list has full contact details without extra API calls.
* **Run ranking in GitHub Actions:** Add a `rank` step to `.github/workflows/pipeline.yml` so the list builds automatically.
* **Keep sensitive files out of git:** Generated contact lists stay ignored so private info is never uploaded.
* **Short notes per file (later):** Only add extra READMEs inside folders if a script gets confusing. For now, this one file is the map.

## How to Run It

1. Open the repo folder and run the tests:
   ```bash
   python -m unittest tests.test_scoring_v2 tests.test_check_v2 tests.test_rank_v2 -v
