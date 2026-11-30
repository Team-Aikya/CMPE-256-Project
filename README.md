# CMPE-256-Project

## Recommender: what to do about the fish

After the analysis, `recommender/` turns the alerts into first steps and product suggestions with store links.

- `python -m p1.cli analyze seed:ich_white_spots` prints the steps and products; `recommendations.json` is written next to `report.json` (`--no-advice` hides the text).
- The UI shows a "What you can do" section with product cards and "Find on Amazon / Chewy" buttons.
- How it ranks: each catalog product (`recommender/catalog.json`) says how strongly it helps each issue label (0 to 1). An issue's weight is its strongest alert (severity x confidence); a product's score is the sum of weight x strength. The list is capped at 6 with at most 2 per category.
- Links are store search links built from a query, not hard-coded product pages, so they do not go stale. Edit the catalog to add or change products; `make test-harness` validates it.
- Advice is a screening aid, not veterinary guidance (see the disclaimer in the catalog).
