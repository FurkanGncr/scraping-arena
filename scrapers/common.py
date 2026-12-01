"""Shared plumbing for all four scrapers: result type, polite HTTP, targets, normalisation, scoring."""
from __future__ import annotations

import functools
import json
import os
import re
import socket
import threading
import time
import traceback
import urllib.robotparser
from dataclasses import asdict, dataclass, field
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

USER_AGENT = "ScrapingArenaDemo/1.0 (university course demo; python-requests)"
HEADERS = {"User-Agent": USER_AGENT}
LIVE_URL = "https://en.wikipedia.org/wiki/List_of_highest-grossing_films"
TOP_N_CHOICES = (10, 25, 50)
TOP_N = int(os.getenv("TOP_N", "10"))           # default number of films


def default_prompt(n: int = 10) -> str:
    return f"List the top {n} films with rank, title, worldwide gross and year"


DEFAULT_PROMPT = default_prompt(10)
FIELDS = ["rank", "title", "worldwide_gross", "year"]
MODES = {"live": "Live — Wikipedia", "v1": "Snapshot v1 (original)", "v2": "Snapshot v2 (redesigned)"}
LOCAL_PORT = int(os.getenv("LOCAL_SNAPSHOT_PORT", "8765"))
CACHE_DIR = ROOT / "cache"


# ----------------------------------------------------------------------------- result type
@dataclass
class ScrapeResult:
    rows: list[dict] = field(default_factory=list)
    duration_s: float = 0.0
    ok: bool = False
    error: str | None = None
    cost_note: str | None = None
    raw_preview: str | None = None
    skipped: bool = False          # e.g. API key missing / public URL required
    info: list[str] = field(default_factory=list)  # e.g. "Fetcher: ...", "Adaptive relocation used"

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "ScrapeResult":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


class Skip(Exception):
    """Raise inside a scraper to report 'skipped' (not a failure), e.g. missing API key."""


def friendly_error(exc: BaseException) -> str:
    """One readable line for the UI instead of a traceback."""
    name = type(exc).__name__
    msg = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
    if isinstance(exc, AttributeError) and "NoneType" in msg:
        hint = "a CSS selector matched nothing — did the page structure change?"
        return f"{name}: {msg} → {hint}"
    if isinstance(exc, (IndexError, KeyError)):
        return f"{name}: {msg or 'missing element'} → expected element/column not found on the page"
    if "AuthenticationError" in name or "401" in msg or "Unauthorized" in msg:
        return f"{name}: API key rejected (401) → check the key in .env and restart the app"
    if isinstance(exc, requests.RequestException):
        return f"Network error ({name}): {msg[:200]}"
    return f"{name}: {msg[:300]}"


_KEYISH = re.compile(r"\b(sk|key|fc)[-_][A-Za-z0-9*_\-]{4,}")


def redact(text: str | None) -> str | None:
    """Never show API keys (or the masked fragments providers echo back) on screen or in logs."""
    if not text:
        return text
    for name in ("OPENAI_API_KEY", "FIRECRAWL_API_KEY"):
        value = os.getenv(name, "").strip()
        if len(value) > 6:
            text = text.replace(value, "[redacted]")
    return _KEYISH.sub("[redacted-key]", text)


def run_timed(fn: Callable[[], ScrapeResult | list[dict]], polite_url: str | None = None,
              precheck: Callable[[], object] | None = None) -> ScrapeResult:
    """Run a scraper body, time it, turn exceptions into a readable failed result."""
    start = time.perf_counter()
    try:
        if precheck:
            precheck()  # may raise Skip before any network traffic
        if polite_url:
            check_robots(polite_url)
        out = fn()
        res = out if isinstance(out, ScrapeResult) else ScrapeResult(rows=out)
        res.rows = normalize_rows(res.rows)
        res.ok = res.error is None and len(res.rows) > 0
        if not res.ok and not res.error:
            res.error = "No rows extracted (selectors matched nothing?)"
    except Skip as exc:
        res = ScrapeResult(skipped=True, error=str(exc))
    except Exception as exc:  # noqa: BLE001 — a broken scraper must never crash the app
        res = ScrapeResult(ok=False, error=friendly_error(exc), raw_preview=traceback.format_exc()[-1500:])
    res.error, res.raw_preview = redact(res.error), redact(res.raw_preview)
    res.duration_s = round(time.perf_counter() - start, 2)
    return res


# ----------------------------------------------------------------------------- polite HTTP
_session = requests.Session()
_session.headers.update(HEADERS)
_last_hit: dict[str, float] = {}
_throttle_lock = threading.Lock()
MIN_INTERVAL_S = 1.0  # keep request rate low (Wikipedia etiquette)


def throttle(url: str) -> None:
    host = urlparse(url).netloc
    with _throttle_lock:
        wait = _last_hit.get(host, 0) + MIN_INTERVAL_S - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        _last_hit[host] = time.monotonic()


@functools.lru_cache(maxsize=16)
def _robots_for(origin: str) -> urllib.robotparser.RobotFileParser | None:
    rp = urllib.robotparser.RobotFileParser()
    try:
        r = _session.get(origin + "/robots.txt", timeout=10)
    except requests.RequestException:
        return None
    if r.status_code >= 400:
        return None  # no robots.txt → allowed
    rp.parse(r.text.splitlines())
    return rp


def check_robots(url: str) -> None:
    p = urlparse(url)
    if p.hostname in ("127.0.0.1", "localhost"):
        return
    rp = _robots_for(f"{p.scheme}://{p.netloc}")
    if rp is not None and not rp.can_fetch(USER_AGENT, url):
        raise PermissionError(f"robots.txt disallows fetching {url}")
    throttle(url)


def polite_get(url: str, timeout: float = 30) -> requests.Response:
    """GET with our User-Agent (robots.txt + throttling already done by run_timed)."""
    r = _session.get(url, timeout=timeout)
    r.raise_for_status()
    if "charset" not in r.headers.get("content-type", "").lower():
        r.encoding = "utf-8"  # requests would otherwise assume ISO-8859-1 for text/html
    return r


# ----------------------------------------------------------------------------- targets
def snapshot_base_url() -> str | None:
    base = os.getenv("SNAPSHOT_BASE_URL", "").strip().rstrip("/")
    return base or None


def is_public(url: str) -> bool:
    host = urlparse(url).hostname or ""
    return host not in ("127.0.0.1", "localhost", "0.0.0.0") and not host.startswith("192.168.")


def default_url(mode: str) -> str:
    if mode == "live":
        return LIVE_URL
    base = snapshot_base_url()
    if base:
        return f"{base}/{mode}/"
    ensure_local_server()
    return f"http://127.0.0.1:{LOCAL_PORT}/{mode}/"


_server_lock = threading.Lock()
_server: ThreadingHTTPServer | None = None


def _port_serves_snapshots(port: int) -> bool:
    try:
        r = requests.get(f"http://127.0.0.1:{port}/v1/", timeout=2)
        return r.ok and "Snapshot v1" in r.text
    except requests.RequestException:
        return False


def ensure_local_server() -> None:
    """Fallback when SNAPSHOT_BASE_URL is unset: serve docs/ like `python -m http.server`."""
    global _server
    with _server_lock:
        if _server is not None or _port_serves_snapshots(LOCAL_PORT):
            return
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", LOCAL_PORT)) == 0:
                raise RuntimeError(f"Port {LOCAL_PORT} is busy with something else; set LOCAL_SNAPSHOT_PORT")
        handler = functools.partial(_QuietHandler, directory=str(ROOT / "docs"))
        _server = ThreadingHTTPServer(("127.0.0.1", LOCAL_PORT), handler)
        threading.Thread(target=_server.serve_forever, daemon=True).start()


class _QuietHandler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".html": "text/html; charset=utf-8"}

    def log_message(self, *args):  # keep terminal clean during the demo
        pass


# ----------------------------------------------------------------------------- normalisation
_money_re = re.compile(r"\$\s*([\d][\d,\.]*)\s*(billion|bn|million|m)?", re.I)


def parse_int(value) -> int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    m = re.search(r"\d+", str(value).replace(",", ""))
    return int(m.group()) if m else None


def parse_gross(value) -> int | None:
    """'T$2,257,906,828' / '$2.9 billion' / 2942747589 → int dollars."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return int(value)
    s = str(value)
    m = _money_re.search(s)
    if m:
        num, unit = m.group(1).replace(",", ""), (m.group(2) or "").lower()
        mult = 1_000_000_000 if unit in ("billion", "bn") else 1_000_000 if unit in ("million", "m") else 1
        try:
            return int(round(float(num) * mult))
        except ValueError:
            return None
    digits = re.sub(r"[^\d]", "", s)
    return int(digits) if digits else None


def clean_title(value) -> str:
    s = str(value or "")
    s = re.sub(r"\[[^\]]*\]", "", s)          # [1], [# 2]
    s = s.replace("†", "").replace("‡", "")
    s = s.strip().strip("\"'“”").strip()
    return re.sub(r"\s+", " ", s)


def format_gross(n: int | None) -> str | None:
    return f"${n:,}" if n is not None else None


def normalize_rows(rows: list[dict], top_n: int | None = None) -> list[dict]:
    """Bring every method's output into the same shape: rank, title, worldwide_gross, year."""
    out = []
    for r in rows[:top_n]:  # None = keep everything the method returned
        if not isinstance(r, dict):
            continue
        out.append({
            "rank": parse_int(r.get("rank")),
            "title": clean_title(r.get("title")),
            "worldwide_gross": format_gross(parse_gross(r.get("worldwide_gross"))),
            "year": parse_int(r.get("year")),
        })
    return out


# ----------------------------------------------------------------------------- ground truth
@functools.lru_cache(maxsize=1)
def ground_truth() -> list[dict]:
    data = json.loads((ROOT / "data" / "ground_truth.json").read_text(encoding="utf-8"))
    return normalize_rows(data["rows"])


def _title_key(t) -> str:
    return re.sub(r"[\W_]+", "", str(t or "").casefold())  # drop spaces/punctuation, keep all letters


def compare_to_truth(rows: list[dict], n: int = 10) -> tuple[list[bool], int, int]:
    """Row i is correct iff all four fields equal ground-truth row i (first n). Returns (flags, correct, total)."""
    truth = ground_truth()[:n]
    flags = []
    for i, row in enumerate(rows[: len(truth)]):
        t = truth[i]
        flags.append(
            row["rank"] == t["rank"]
            and _title_key(row["title"]) == _title_key(t["title"])
            and row["worldwide_gross"] == t["worldwide_gross"]
            and row["year"] == t["year"]
        )
    return flags, sum(flags), len(truth)


def wrong_fields(row: dict, i: int, n: int = 10) -> list[str]:
    truth = ground_truth()[:n]
    if i >= len(truth):
        return list(FIELDS)
    t = truth[i]
    bad = []
    for f in FIELDS:
        a, b = row.get(f), t[f]
        same = _title_key(a) == _title_key(b) if f == "title" else a == b
        if not same:
            bad.append(f)
    return bad


# ----------------------------------------------------------------------------- replay cache
def _cache_file(mode: str, method: str, n: int = 10) -> Path:
    return CACHE_DIR / "replay" / f"{mode}__{method}__top{n}.json"


def save_replay(mode: str, method: str, url: str, res: ScrapeResult, n: int = 10) -> None:
    """Keep the latest successful run. A failure is stored only if no success exists yet
    (so the 'classic breaks on v2' moment can be replayed, but a network blip never
    overwrites a good recording)."""
    if res.skipped:
        return
    path = _cache_file(mode, method, n)
    if not res.ok and path.exists():
        try:
            if json.loads(path.read_text(encoding="utf-8"))["result"]["ok"]:
                return
        except (ValueError, KeyError):
            pass
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"mode": mode, "method": method, "url": url, "top_n": n,
               "recorded_at": time.strftime("%Y-%m-%d %H:%M:%S"), "result": res.to_dict()}
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")


def load_replay(mode: str, method: str, n: int = 10) -> tuple[ScrapeResult, dict] | None:
    path = _cache_file(mode, method, n)
    if not path.exists():
        return None
    payload = json.loads(path.read_text(encoding="utf-8"))
    return ScrapeResult.from_dict(payload["result"]), payload


def key_status() -> dict[str, bool]:
    return {name: bool(os.getenv(name, "").strip()) for name in ("OPENAI_API_KEY", "FIRECRAWL_API_KEY")}
