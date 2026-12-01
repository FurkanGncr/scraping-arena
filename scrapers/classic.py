"""
CLASSIC — requests + BeautifulSoup with hand-written CSS selectors.

┌─ HOW TO DROP IN ENES'S OLD SCRAPER ───────────────────────────────────────────┐
│ Only `extract_rows(html)` needs to change. Paste the old parsing code into it │
│ and make it return a list of dicts with these keys (strings are fine, the     │
│ app cleans "$", commas, "†", footnote marks for you):                         │
│     {"rank": ..., "title": ..., "worldwide_gross": ..., "year": ...}          │
│ Return ALL rows of the table — the app keeps the first N (10/25/50).          │
│ Don't catch exceptions — if the page changed, let it crash; the app shows     │
│ the error nicely in the Classic column.                                       │
│ If the old code also does its own `requests.get(...)`, delete that part:      │
│ `fetch_html(url)` below already downloads the page with a polite User-Agent.  │
└───────────────────────────────────────────────────────────────────────────────┘
"""
from __future__ import annotations

import requests
from bs4 import BeautifulSoup

from .common import HEADERS, ScrapeResult, run_timed


def fetch_html(url: str) -> bytes:
    return requests.get(url, headers=HEADERS, timeout=30).content   # bytes: BS4 reads <meta charset>


def extract_rows(html: str | bytes) -> list[dict]:
    soup = BeautifulSoup(html, "lxml")
    table = soup.select_one("table.wikitable")          # first "wikitable" = the main ranking
    rows = []
    for tr in table.select("tr")[1:]:                   # skip the header row
        tds = tr.find_all("td")                         # Rank | Peak | Worldwide gross | Year | Ref
        rows.append({
            "rank": tds[0].get_text(strip=True),
            "title": tr.select_one("th[scope=row]").get_text(" ", strip=True),
            "worldwide_gross": tds[2].get_text(strip=True),
            "year": tds[3].get_text(strip=True),
        })
    return rows


SHOW_CODE = [fetch_html, extract_rows]
FETCHER_NOTE = "requests.get + BeautifulSoup(lxml)"


def scrape(url: str, mode: str, prompt: str | None = None, top_n: int = 10) -> ScrapeResult:
    def body() -> ScrapeResult:
        res = ScrapeResult(rows=extract_rows(fetch_html(url))[:top_n])
        res.info.append(f"Fetcher: {FETCHER_NOTE}")
        res.info.append('Selectors: table.wikitable → tr → td / th[scope=row]')
        return res

    return run_timed(body, polite_url=url)
