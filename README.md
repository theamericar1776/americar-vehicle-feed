# Americar LLC vehicle ads feed

Public Google Merchant Center vehicle-ads feed for [Americar LLC](https://www.americar-llc.com) (7216 Main St, Ralston, NE).

This repo hosts the feed that replaces Dealer Merchant Center (DMC). Customers do not use these links; only Google fetches them.

## Public feed URLs

- XML: https://theamericar1776.github.io/americar-vehicle-feed/vehicle_feed.xml
- TSV: https://theamericar1776.github.io/americar-vehicle-feed/vehicle_feed.tsv

The builder scrapes live inventory from americar-llc.com and writes Google RSS 2.0 (`g:` namespace) XML plus a matching TSV.

Feed details:
- `body_style` uses Google's vehicle-ads values (`suv`, `sedan`, `truck`, `crossover`, `full_size_van`, ...).
- `vehicle_option` lists shopper features read from each car's Features section (repeated `<g:vehicle_option>` tags in XML, comma-separated in TSV), and includes `All-Wheel Drive (AWD)` / `Four-Wheel Drive (4WD)` when the site lists that drivetrain.
- AWD/4WD vehicles always mention `AWD` or `4WD` in the feed description.

## Refresh schedule

A GitHub Actions workflow rebuilds the feed twice a day, at 11:00 UTC (5:00 AM CST / 6:00 AM CDT) and 19:00 UTC (1:00 PM CST / 2:00 PM CDT), and on manual `workflow_dispatch`. If the build fails (for example a temporary website error), it retries up to 3 times, waiting 60 s and then 120 s. The updated files are committed to `docs/` only if the build succeeds and the feed contains at least 5 vehicles, so a website outage cannot publish an empty feed.

To run it by hand from this repo:

```bash
gh workflow run refresh-feed.yml
```

To rebuild on the box and push as a fallback:

```bash
/workspace/americar/merchant-feed/publish.sh
```

(or `./publish.sh` in this repo, with `REPO_DIR` pointing at a local clone if needed)

## Source

Python 3.10+ standard library only — no pip packages. Entry point is `./run.sh`.
