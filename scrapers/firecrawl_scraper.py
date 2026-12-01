"""
FIRECRAWL — cloud API: Firecrawl's servers fetch the page, render it and run LLM-based
structured (JSON) extraction against our schema. Uses firecrawl-py v4 (`Firecrawl().scrape`
with a `{"type": "json"}` format — the v1 `FirecrawlApp.scrape_url(..., extract=...)` API is legacy).

Because it runs in the cloud it can only reach PUBLIC URLs — set SNAPSHOT_BASE_URL to the
GitHub Pages address for the snapshot modes.
"""
from __future__ import annotations

import os

from firecrawl import Firecrawl

from .common import default_prompt, ScrapeResult, Skip, is_public, run_timed

SCHEMA = {
    "type": "object",
    "properties": {
        "films": {
            "type": "array",
            # Without this, Firecrawl fills the array with the whole table and ignores the prompt.
            "description": "Only the films that satisfy the user's request in the prompt "
                           "(it may be a single film), in the order requested.",
            "items": {
                "type": "object",
                "properties": {
                    "rank": {"type": "integer"},
                    "title": {"type": "string"},
                    "worldwide_gross": {"type": "string"},
                    "year": {"type": "integer"},
                },
                "required": ["rank", "title", "worldwide_gross", "year"],
            },
        }
    },
    "required": ["films"],
}


def extract(url: str, prompt: str):
    app = Firecrawl(api_key=os.environ["FIRECRAWL_API_KEY"])
    doc = app.scrape(
        url,
        formats=[{"type": "json", "prompt": prompt, "schema": SCHEMA}],
        only_main_content=True,
        max_age=0,                      # always fetch fresh, never Firecrawl's cache
    )
    return (doc.json or {}).get("films", []), doc


SHOW_CODE = [extract]


def scrape(url: str, mode: str, prompt: str | None = None, top_n: int = 10) -> ScrapeResult:
    prompt = (prompt or default_prompt(top_n)).strip()

    def body() -> ScrapeResult:
        if not os.getenv("FIRECRAWL_API_KEY"):
            raise Skip("FIRECRAWL_API_KEY not set (.env)")
        if not is_public(url):
            raise Skip("Public URL required — Firecrawl runs in the cloud and cannot reach "
                       "localhost. Set SNAPSHOT_BASE_URL to your GitHub Pages URL.")
        films, doc = extract(url, prompt)
        credits = getattr(doc.metadata, "credits_used", None) if doc.metadata else None
        res = ScrapeResult(rows=films, cost_note=f"{credits} Firecrawl credits" if credits else None)
        res.info.append("Fetcher: Firecrawl cloud (their servers + their LLM)")
        if doc.warning:
            res.info.append(f"Firecrawl warning: {doc.warning}")
        res.raw_preview = str(doc.json)[:1500]
        return res

    return run_timed(body)
