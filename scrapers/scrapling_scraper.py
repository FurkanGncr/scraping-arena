"""
SCRAPLING — same kind of CSS selector as the classic scraper, but *adaptive* (self-healing).

Flow
  • Snapshot v1: `auto_save=True`  → Scrapling stores a fingerprint of the matched element
                                     (tag, attributes, text, DOM path, parent, siblings).
  • Snapshot v2: `adaptive=True`   → the selector no longer matches, so Scrapling scores every
                                     element on the page against the stored fingerprint and
                                     returns the best match.
  • Live:        plain selector, no memory.

The anchor we remember is the first film's title link. (Remembering the <table> itself is not
enough: Scrapling's fingerprint ignores the table's contents, and on v2 the decoy
"adjusted for inflation" table scored higher than the real one — we tested it.)

Fingerprints are stored per domain in cache/scrapling_memory.db (see README → "Scrapling memory").
Scrapling version: 0.5.x (`adaptive` / `auto_save`; older releases called it `auto_match`).
"""
from __future__ import annotations

import sqlite3

from scrapling.core.utils import log as scrapling_log
from scrapling.fetchers import Fetcher

from .common import CACHE_DIR, HEADERS, ScrapeResult, run_timed

scrapling_log.setLevel("WARNING")  # hide "Fetched (200)" lines in the terminal

SELECTOR = "table.wikitable th[scope=row] a"   # first match = #1 film's title link
MEMORY_DB = CACHE_DIR / "scrapling_memory.db"
FETCHER_NOTE = "Fetcher (static HTTP via curl_cffi, no browser)"


def fetch(url: str, mode: str):
    return Fetcher.get(
        url, headers=HEADERS, stealthy_headers=False, impersonate=None,   # honest, polite UA
        selector_config={"adaptive": mode != "live",
                         "storage_args": {"storage_file": str(MEMORY_DB), "url": url}},
    )


def extract(page, mode: str) -> list[dict]:
    first_film = page.css(SELECTOR, auto_save=(mode == "v1"), adaptive=(mode != "live"))
    if not first_film:
        raise LookupError("selector matched nothing and no saved fingerprint — run Snapshot v1 first")
    table = first_film[0].find_ancestor(lambda el: el.tag == "table")
    rows = []
    for tr in table.css("tr"):
        cells = [c.get_all_text(separator=" ", strip=True) for c in tr.children]
        if cells and cells[0][:1].isdigit():                   # data rows start with the rank ("43 JP" too)
            rows.append({"rank": cells[0], "title": cells[2],
                         "worldwide_gross": cells[3], "year": cells[4]})
    return rows


SHOW_CODE = [fetch, extract]


def scrape(url: str, mode: str, prompt: str | None = None, top_n: int = 10) -> ScrapeResult:
    def body() -> ScrapeResult:
        MEMORY_DB.parent.mkdir(parents=True, exist_ok=True)
        page = fetch(url, mode)
        direct_hit = len(page.css(SELECTOR)) > 0              # plain selector, no adaptive
        res = ScrapeResult(rows=extract(page, mode)[:top_n])
        res.info.append(f"Fetcher: {FETCHER_NOTE}")
        if mode == "live":
            res.info.append("Mode: plain selector (no adaptive memory on live)")
        elif direct_hit:
            res.info.append("Selector matched directly" + (" → fingerprint saved (auto_save)" if mode == "v1" else ""))
        else:
            res.info.append("Selector matched NOTHING → element relocated by adaptive fingerprint ✨")
        return res

    return run_timed(body, polite_url=url)


def memory_count() -> int:
    if not MEMORY_DB.exists():
        return 0
    with sqlite3.connect(MEMORY_DB) as con:
        try:
            return con.execute("SELECT COUNT(*) FROM storage").fetchone()[0]
        except sqlite3.OperationalError:
            return 0


def reset_memory() -> int:
    """Forget every saved fingerprint (rows are deleted, so open connections stay valid)."""
    if not MEMORY_DB.exists():
        return 0
    with sqlite3.connect(MEMORY_DB) as con:
        try:
            n = con.execute("DELETE FROM storage").rowcount
        except sqlite3.OperationalError:
            n = 0
    return n
