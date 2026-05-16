#!/usr/bin/env python3
import asyncio
import aiohttp
import random
import time
import pandas as pd
from typing import Dict, Any, List
import argparse
import re

# ---- helpers ----

def generate_amazon_session_id():
    """Generates a random Amazon session ID."""
    return f"{random.randint(100, 999)}-{random.randint(1000000, 9999999)}-{int(time.time() * 1000) % 10000000}"

# Remove Excel-illegal control chars (and other control chars that can be annoying in CSV/term)
_ILLEGAL_CTRL_RE = re.compile(r'[\x00-\x08\x0B-\x0C\x0E-\x1F]')

def clean_text(s: Any) -> str:
    if s is None or (isinstance(s, float) and pd.isna(s)):
        return ""
    return _ILLEGAL_CTRL_RE.sub("", str(s)).strip()

# ---- network ----

async def fetch_reviews(session: aiohttp.ClientSession, tconst: str, after: str = "", sort_by: str = "HELPFULNESS_SCORE") -> Dict[str, Any]:
    """
    Fetch reviews for a given title ID (tconst) from IMDb's GraphQL API.
    """
    sessionid = generate_amazon_session_id()
    headers = {
        'Host': 'caching.graphql.imdb.com',
        'X-Apollo-Operation-Id': '80ddad46e8e68fcfef2d7a400809a4ab7fd6d5213d8e313befa3db0a963bff68',
        'X-Apollo-Operation-Name': 'TitleUserReviewsQuery',
        'Accept': 'multipart/mixed; deferSpec=20220824, application/json',
        'X-Imdb-Consent-Info': 'e30',
        'X-Imdb-Weblab-Search-Algorithm': 'C',
        'User-Agent': 'Mozilla/5.0 (Linux; Android 14; Supreme; wv) AppleWebKit/537.36 (KHTML, like Gecko) Version/4.0 Chrome/131.0.6778.260 Mobile Safari/537.36 IMDb/9.1.2.109120200 (Supreme|Supreme; Android 34; Supreme) IMDb-flg/9.1.2 (1080,2031,403,402) IMDb-var/app-andr-ph',
        'X-Imdb-Client-Name': 'imdb-app-android',
        'X-Imdb-Client-Version': '9.1.2.109120200',
        'Content-Type': 'application/json',
        'X-Imdb-User-Language': 'en-US',
        'X-Imdb-User-Country': 'US',
        'X-Amzn-Sessionid': sessionid,
    }

    if sort_by not in ["HELPFULNESS_SCORE", "SUBMISSION_DATE"]:
        raise ValueError("Invalid sort_by value. Must be either 'HELPFULNESS_SCORE' or 'SUBMISSION_DATE'")

    params = {
        'operationName': 'TitleUserReviewsQuery',
        'variables': f'{{"tConst":"{tconst}","sort":{{"by":"{sort_by}","order":"DESC"}},"after":"{after}","filter":{{}}}}',
        'extensions': '{"persistedQuery":{"version":1,"sha256Hash":"80ddad46e8e68fcfef2d7a400809a4ab7fd6d5213d8e313befa3db0a963bff68"}}',
    }

    async with session.get('https://caching.graphql.imdb.com/', params=params, headers=headers) as response:
        response.raise_for_status()
        return await response.json()

# ---- scraping core ----

async def extract_reviews_data(tconst: str, sort_by: str = "HELPFULNESS_SCORE") -> List[Dict[str, Any]]:
    """
    Extracts *only* comment text and rating for a given title ID, handling pagination.
    Returns a list of dicts: {'comment': str, 'rating': int|None}
    """
    all_reviews: List[Dict[str, Any]] = []
    end_cursor = ""
    page_num = 1
    total_reviews = 0

    timeout = aiohttp.ClientTimeout(total=60)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        while True:
            print(f"Fetching page {page_num} for '{tconst}' (sorted by {sort_by})...")
            response_json = await fetch_reviews(session, tconst, end_cursor, sort_by)

            title = response_json.get('data', {}).get('title')
            if not title or 'reviews' not in title:
                print(f"Error: Invalid response format or no reviews found. Response keys: {list(response_json.keys())}")
                break

            reviews_data = title['reviews']
            if reviews_data is None:
                print(f"No reviews found for tconst: {tconst}")
                break

            edges = reviews_data.get('edges', [])
            total_reviews += len(edges)
            print(f"Retrieved {len(edges)} reviews on this page. Total so far: {total_reviews}")

            for edge in edges:
                node = edge.get('node', {})
                # comment text
                raw_text = (
                    node.get('text', {}) or {}
                ).get('originalText', {}) or {}
                comment = raw_text.get('plainText')
                # numeric rating (can be None)
                rating = node.get('authorRating', None)

                all_reviews.append({
                    'comment': clean_text(comment),
                    'rating': rating
                })

            page_info = reviews_data.get('pageInfo', {})
            end_cursor = page_info.get('endCursor')
            if not end_cursor:
                print(f"All pages fetched for '{tconst}'. Total reviews extracted: {total_reviews}")
                break

            page_num += 1

    return all_reviews

# ---- cli ----

def main():
    parser = argparse.ArgumentParser(description="Scrape IMDb reviews (comment + rating only) for a given title ID.")
    parser.add_argument("tconst", help="IMDb title ID (e.g., tt11280740)")
    parser.add_argument("-s", "--sort_by", choices=["HELPFULNESS_SCORE", "SUBMISSION_DATE"], default="HELPFULNESS_SCORE",
                        help="Sorting for reviews (default: HELPFULNESS_SCORE)")
    parser.add_argument("-o", "--output", help="Optional: output CSV filename (e.g., reviews.csv). If omitted, won't save.")
    args = parser.parse_args()

    tconst = args.tconst
    sort_by = args.sort_by

    print(f"Starting IMDb review scraper for title ID: {tconst}")
    print(f"Sorting reviews by: {sort_by}")

    # Use asyncio.run for modern Python
    reviews = asyncio.run(extract_reviews_data(tconst, sort_by))

    if reviews:
        df = pd.DataFrame(reviews, columns=["comment", "rating"])
        # If you want to drop empty comments, uncomment:
        # df = df[df["comment"].str.len() > 0].reset_index(drop=True)

        if args.output:
            if not args.output.lower().endswith(".csv"):
                print("Tip: supply a .csv filename to save. Showing a preview instead.")
                print(df.head(10).to_string(index=False))
            else:
                df.to_csv(args.output, index=False)
                print(f"Saved {len(df)} rows to {args.output}")
        else:
            print(f"\nExtracted {len(df)} reviews. Preview:")
            print(df.head(10).to_string(index=False))
    else:
        print("No reviews were extracted. Check the title ID or try a different sort order.")

if __name__ == "__main__":
    main()


