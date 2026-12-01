"""
SCRAPEGRAPHAI — no selectors at all: a natural-language prompt + an LLM (SmartScraperGraph).

Model is chosen in .env:
    SCRAPEGRAPH_MODEL=openai/gpt-4o-mini   (default, needs OPENAI_API_KEY)
    SCRAPEGRAPH_MODEL=ollama/llama3.2      (local, needs `ollama serve` + `ollama pull llama3.2`)

We download the HTML ourselves (polite Wikipedia User-Agent, robots.txt checked) and hand it
to SmartScraperGraph as `source`. If you pass a URL instead, ScrapeGraphAI launches a stealth
Playwright browser that cannot send a custom User-Agent.
"""
from __future__ import annotations

import logging
import os

from pydantic import BaseModel
from scrapegraphai.graphs import SmartScraperGraph

import json

from .common import (check_url, default_prompt, fetch_page, polite_get, rows_from_json, run_timed,
                     ScrapeResult, Skip)

# ScrapeGraphAI logs provider errors verbatim (they can contain key fragments); we report
# errors ourselves, redacted, in the UI column instead.
logging.getLogger("scrapegraphai").setLevel(logging.CRITICAL)


class Film(BaseModel):
    rank: int
    title: str
    worldwide_gross: str
    year: int


class Films(BaseModel):
    films: list[Film]


def llm_config() -> dict:
    model = os.getenv("SCRAPEGRAPH_MODEL", "openai/gpt-4o-mini").strip()
    if model.startswith("ollama/"):
        return {"model": model, "format": "json", "temperature": 0,
                "base_url": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")}
    if not os.getenv("OPENAI_API_KEY"):
        raise Skip("OPENAI_API_KEY not set (.env) — or use SCRAPEGRAPH_MODEL=ollama/llama3.2")
    return {"model": model, "api_key": os.environ["OPENAI_API_KEY"], "temperature": 0}


def extract(html: str, prompt: str) -> tuple[list[dict], list]:
    graph = SmartScraperGraph(
        prompt=prompt,                         # plain English — no selectors anywhere
        source=html,
        config={"llm": llm_config(), "force": True, "verbose": False},
        schema=Films,
    )
    answer = graph.run()                       # → {"films": [{"rank": 1, "title": ...}, ...]}
    if hasattr(answer, "model_dump"):
        answer = answer.model_dump()
    return answer.get("films", []), graph.get_execution_info()


SHOW_CODE = [extract]


def _cost_note(exec_info: list) -> str | None:
    total = next((n for n in exec_info or [] if n.get("node_name") == "TOTAL RESULT"), None)
    if not total:
        return None
    tokens, usd = total.get("total_tokens", 0), total.get("total_cost_USD", 0.0)
    if os.getenv("SCRAPEGRAPH_MODEL", "").startswith("ollama/"):
        return f"{tokens:,} tokens · local model ($0)"
    return f"{tokens:,} tokens · ≈ ${usd:.4f}" if tokens else None


def scrape(url: str, mode: str, prompt: str | None = None, top_n: int = 10) -> ScrapeResult:
    prompt = (prompt or default_prompt(top_n)).strip()

    def body() -> ScrapeResult:
        html = polite_get(url).text
        films, info = extract(html, prompt)
        res = ScrapeResult(rows=films, cost_note=_cost_note(info))
        res.info.append(f"Model: {os.getenv('SCRAPEGRAPH_MODEL', 'openai/gpt-4o-mini')}")
        res.info.append(f"Input: {len(html)/1024:,.0f} KB of HTML → markdown → LLM")
        res.raw_preview = str(films)[:1500]
        return res

    return run_timed(body, polite_url=url, precheck=llm_config)


# ----------------------------------------------------------------------------- Any URL mode
def extract_any(html: str, prompt: str):
    """Free-form: no schema, the prompt alone decides which fields come back."""
    graph = SmartScraperGraph(
        prompt=prompt,
        source=html,
        config={"llm": llm_config(), "force": True, "verbose": False},
    )
    return graph.run(), graph.get_execution_info()   # → e.g. {"buildings": [{"name": ..., ...}]}


ANY_SHOW_CODE = [extract_any]


def scrape_any(url: str, prompt: str) -> ScrapeResult:
    prompt = (prompt or "").strip()

    def precheck():
        check_url(url)
        if not prompt:
            raise Skip("Write a prompt that says which data you want from this page.")
        llm_config()

    def body() -> ScrapeResult:
        html, how = fetch_page(url)
        answer, info = extract_any(html, prompt)
        rows = rows_from_json(answer)
        res = ScrapeResult(rows=rows, cost_note=_cost_note(info))
        res.info.append(f"Model: {os.getenv('SCRAPEGRAPH_MODEL', 'openai/gpt-4o-mini')}")
        res.info.append(f"Page: {how} · {len(html)/1024:,.0f} KB of HTML → markdown → LLM")
        res.raw_preview = json.dumps(answer, ensure_ascii=False, indent=1, default=str)[:1500]
        if not rows:
            res.error = ("The LLM found nothing matching the prompt on this page (answer: NA). "
                         "Name the data more precisely, e.g. 'the table of …'.")
        return res

    return run_timed(body, polite_url=url, precheck=precheck, normalize=False)
