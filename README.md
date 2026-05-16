# IMDb Review Scraper

An asynchronous Python tool for scraping user reviews and ratings from IMDb using their internal GraphQL API. Supports full pagination, configurable sort order, and CSV export.

---

## Features

- Asynchronous requests via `aiohttp` for fast, efficient scraping
- Fetches all pages of reviews automatically (full pagination)
- Extracts comment text and numeric ratings (1–10)
- Configurable sort order: by helpfulness or submission date
- Exports results to CSV using `pandas`
- Clean CLI interface with `argparse`

---

## Requirements

```
aiohttp
pandas
```

Install dependencies:

```bash
pip install aiohttp pandas
```

---

## Usage

```bash
python imdb_review_scraper.py <title_id> [options]
```

### Arguments

| Argument | Description |
|---|---|
| `title_id` | IMDb title ID (e.g. `tt11280740`) |
| `-s`, `--sort_by` | Sort order: `HELPFULNESS_SCORE` (default) or `SUBMISSION_DATE` |
| `-o`, `--output` | Output CSV filename (e.g. `reviews.csv`). If omitted, prints a preview |

### Examples

```bash
# Print a preview of the top-rated reviews
python imdb_review_scraper.py tt11280740

# Save all reviews sorted by date to a CSV file
python imdb_review_scraper.py tt11280740 -s SUBMISSION_DATE -o reviews.csv
```

---

## Output

The output is a two-column table:

| Column | Description |
|---|---|
| `comment` | Full review text |
| `rating` | Author's numeric rating (1–10), or empty if not provided |

---

## How It Works

1. Sends requests to IMDb's internal GraphQL endpoint (`caching.graphql.imdb.com`) mimicking the official Android app.
2. Parses the response to extract review text and ratings from the edge/node structure.
3. Follows `pageInfo.endCursor` to paginate through all available reviews.
4. Cleans the text to remove control characters that would break CSV files.
5. Returns the collected data as a `pandas` DataFrame for easy export or further analysis.

---

## Notes

- The IMDb title ID is the `tt`-prefixed string found in any IMDb movie/series URL.  
  Example: `https://www.imdb.com/title/tt11280740/` → ID is `tt11280740`
- This tool is intended for personal and educational use only.
