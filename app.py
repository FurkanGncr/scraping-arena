"""Scraping Arena — 4 ways to scrape the same page.   Run:  streamlit run app.py"""
from __future__ import annotations

import html
import inspect
import os
import textwrap
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd
import streamlit as st

from scrapers import classic, firecrawl_scraper, scrapegraph_scraper, scrapling_scraper
from scrapers.common import (ANY_EXAMPLE_PROMPT, ANY_EXAMPLE_URL, ANY_MODE, TOP_N, TOP_N_CHOICES, clean_url,
                             default_prompt, MODES, ScrapeResult, compare_to_truth, default_url, is_public,
                             key_status, load_replay, save_replay, snapshot_base_url, wrong_fields)

METHODS = {
    "classic":     ("Classic",       "requests + BeautifulSoup · hand-written selectors", classic),
    "scrapling":   ("Scrapling",     "adaptive (self-healing) selectors",                 scrapling_scraper),
    "scrapegraph": ("ScrapeGraphAI", "LLM + natural-language prompt",                      scrapegraph_scraper),
    "firecrawl":   ("Firecrawl",     "cloud API · JSON extraction",                        firecrawl_scraper),
}

LLM_METHODS = {"scrapegraph", "firecrawl"}
NOT_APPLICABLE = ("Not applicable in Any URL mode — fixed selectors only fit the film table. "
                  "A new website means writing new selectors (new code).")
MAX_SHOWN_ROWS = 100

st.set_page_config(page_title="Scraping Arena", page_icon="🕷️", layout="wide")
st.markdown("""
<style>
html, body, [class*="css"] { font-size: 18px; }
.block-container { padding: 1.2rem 1.6rem 2rem; max-width: 100%; }
section[data-testid="stSidebar"] { width: 270px !important; min-width: 270px !important; }
section[data-testid="stSidebar"] .block-container, section[data-testid="stSidebar"] > div { padding-left: .6rem; padding-right: .6rem; }
h1 { font-size: 2.3rem !important; }
.badge { display:block; text-align:center; font-size:1.55rem; font-weight:800; padding:.45rem .6rem;
         border-radius:10px; margin:.35rem 0 .5rem; border:2px solid transparent; }
.badge.ok   { background:#e6f6ec; color:#0b6b2f; border-color:#7fd19b; }
.badge.fail { background:#fdecec; color:#a11a1a; border-color:#f19c9c; }
.badge.skip { background:#f1f2f4; color:#4a4f57; border-color:#c9ccd2; }
.badge.idle { background:#f7f7f9; color:#8a8f98; border-color:#e3e5e8; font-weight:600; }
.badge.run  { background:#eef3ff; color:#2643a6; border-color:#a9bcf5; }
.metrics { font-size:1.05rem; color:#30343b; margin-bottom:.4rem; }
.acc { font-size:1.25rem; font-weight:700; margin:.2rem 0 .4rem; }
.acc.good { color:#0b6b2f; } .acc.bad { color:#a11a1a; } .acc.na { color:#6b7079; font-weight:500; }
.err { background:#fff6f6; border-left:4px solid #d33; padding:.5rem .7rem; font-size:.95rem; border-radius:4px; }
.skipmsg { background:#f6f7f9; border-left:4px solid #9aa0a8; padding:.5rem .7rem; font-size:.95rem; border-radius:4px; }
.info { font-size:.9rem; color:#4a4f57; }
.replay-tag { display:inline-block; background:#ffb703; color:#222; font-weight:800; letter-spacing:1px;
              padding:.15rem .6rem; border-radius:6px; font-size:.95rem; vertical-align:middle; }
[data-testid="stTable"] table { font-size: 14.5px; }
[data-testid="stTable"] th, [data-testid="stTable"] td { padding: 3px 5px !important; line-height: 1.3; }
[data-testid="stTable"] td:nth-last-child(2) { white-space: nowrap; }   /* gross never wraps */
.method-sub { color:#5b6170; font-size:.95rem; margin-top:-.6rem; }
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ state & sidebar
ss = st.session_state
ss.setdefault("results", {})      # (mode, method) -> (ScrapeResult, meta)
ss.setdefault("mode", "live")

with st.sidebar:
    st.header("Target")
    mode = st.radio("Mode", list(MODES), format_func=MODES.get, key="mode")
    any_mode = mode == ANY_MODE
    if ss.get("_url_mode") != mode:                # mode changed → refill the URL box
        if ss.get("_url_mode") == ANY_MODE:
            ss["_any_url_saved"] = ss.get("url", ANY_EXAMPLE_URL)
        ss["url"] = ss.get("_any_url_saved", ANY_EXAMPLE_URL) if any_mode else default_url(mode)
        ss["_url_mode"] = mode
    url = clean_url(st.text_input("Target URL", key="url",   # trims spaces, adds https:// if missing
                                  help="Any public web page in 'Any URL' mode." if any_mode else None))
    if any_mode:
        top_n = TOP_N                              # not used: the prompt decides how many rows
        ss.setdefault("_prompt_any_saved", ANY_EXAMPLE_PROMPT)
        ss["prompt_any"] = ss.get("prompt_any", ss["_prompt_any_saved"])
        prompt = st.text_area(
            "Prompt — what to extract", key="prompt_any", height=130,
            help="Say which data you want and which fields, e.g. 'List every product with name, price and "
                 "rating'. The table columns come from your prompt. Only the LLM methods run in this mode.")
        ss["_prompt_any_saved"] = prompt
    else:
        top_n = st.segmented_control("Films to scrape", TOP_N_CHOICES, default=TOP_N, key="top_n", required=True) or TOP_N
        # keep the prompt in sync with N, unless the user typed their own prompt
        if ss.get("_prompt_n") != top_n:
            if ss.get("prompt") in (None, default_prompt(ss.get("_prompt_n") or TOP_N)):
                ss["prompt"] = default_prompt(top_n)
            ss["_prompt_n"] = top_n
        if "prompt" not in ss:                     # widget state is dropped while Any URL mode is shown
            ss["prompt"] = ss.get("_prompt_film_saved") or default_prompt(top_n)
        prompt = st.text_area(
            "Prompt (LLM methods only)", key="prompt", height=110,
            help="Only ScrapeGraphAI and Firecrawl read the prompt — Classic and Scrapling use fixed "
                 "selectors and always return the top N rows.\n\nOn the big live page, name the table and "
                 "the column, e.g.: From the main 'Highest-grossing films' ranking table only, list the films "
                 "whose worldwide gross is above $1,500,000,000, in rank order.")
        ss["_prompt_film_saved"] = prompt

    st.header("Status")
    keys = key_status()
    for name, ok in keys.items():
        st.markdown(f"{'✓' if ok else '✗'} `{name}` {'set' if ok else 'missing'}")
    st.markdown(f"LLM: `{os.getenv('SCRAPEGRAPH_MODEL', 'openai/gpt-4o-mini')}`")
    base = snapshot_base_url()
    st.markdown(f"Snapshots: {'`' + base + '`' if base else '_local server (not public)_'}")

    st.header("Scrapling memory")
    ss["_mem_count"] = scrapling_scraper.memory_count()
    st.caption(f"{ss['_mem_count']} saved fingerprint(s) · cache/scrapling_memory.db")
    if st.button("Reset Scrapling memory", width="stretch"):
        n = scrapling_scraper.reset_memory()
        st.toast(f"Scrapling memory cleared ({n} fingerprint(s) removed)")
        st.rerun()

    st.header("Backup")
    replay = st.toggle("Replay mode (no network)", value=False,
                       help="Show the last recorded result for each method instead of scraping.")


# ------------------------------------------------------------------ header
title_html = "Scraping Arena — 4 ways to scrape the same page"
if replay:
    title_html += ' <span class="replay-tag">REPLAY</span>'
st.markdown(f"<h1>{title_html}</h1>", unsafe_allow_html=True)
st.markdown(f"**{MODES[mode]}** · <a href='{html.escape(url)}' target='_blank'>{html.escape(url)}</a>",
            unsafe_allow_html=True)

if any_mode:
    st.info("**Any URL mode** — give any public page and say in the prompt what you want. Only the LLM methods "
            "run; the table columns come from your prompt. No ground truth, nothing saved to replay.", icon="🧭")
elif mode != "live" and not is_public(url):
    st.warning("Snapshot URL is local (127.0.0.1) — Firecrawl needs a public URL. "
               "Set `SNAPSHOT_BASE_URL` in `.env` to your GitHub Pages address.", icon="⚠️")

run_all = st.button("▶  Run all", type="primary")


# ------------------------------------------------------------------ rendering helpers
WRONG_CELL = "background-color:#fde2e2;color:#8a1010;font-weight:700"
COLUMN_LABELS = {"rank": "\\#", "title": "Title", "worldwide_gross": "Worldwide gross", "year": "Year"}


def render_result(box, key: str, res: ScrapeResult | None, meta: dict | None) -> None:
    with box.container():
        if any_mode and (key not in LLM_METHODS or res is not None):
            render_any(key, res, meta)
            return
        if res is None:
            st.markdown('<div class="badge idle">Not run yet</div>', unsafe_allow_html=True)
            return
        if res.skipped:
            st.markdown('<div class="badge skip">⚠ Skipped</div>', unsafe_allow_html=True)
            st.markdown(f'<div class="skipmsg">{html.escape(res.error or "")}</div>', unsafe_allow_html=True)
            return
        badge = '<div class="badge ok">✓ Success</div>' if res.ok else '<div class="badge fail">✗ Failed</div>'
        st.markdown(badge, unsafe_allow_html=True)
        parts = [f"⏱ <b>{res.duration_s:.2f} s</b>", f"{len(res.rows)} rows"]
        if res.cost_note:
            parts.append(f"💰 {html.escape(res.cost_note)}")
        st.markdown(f'<div class="metrics">{" · ".join(parts)}</div>', unsafe_allow_html=True)
        if meta and meta.get("replay"):
            st.caption(f"REPLAY · recorded {meta['recorded_at']}")

        custom = key in LLM_METHODS and prompt.strip() != default_prompt(top_n)
        if custom:
            flags = []
            st.markdown('<div class="acc na">Custom prompt — ground truth n/a</div>', unsafe_allow_html=True)
        elif mode != "live":
            flags, correct, total = compare_to_truth(res.rows, top_n)
            cls = "good" if correct == total else "bad"
            st.markdown(f'<div class="acc {cls}">{correct}/{total} correct</div>', unsafe_allow_html=True,
                        help="Each row compared field-by-field with data/ground_truth.json")
        else:
            flags = []
            st.markdown('<div class="acc na">Ground truth: n/a (live data)</div>', unsafe_allow_html=True)

        if key not in LLM_METHODS and prompt.strip() != default_prompt(top_n):
            st.markdown('<div class="skipmsg">Prompt not used — fixed selectors always return the '
                        f'top {top_n} rows.</div>', unsafe_allow_html=True)
        titles = [r["title"] for r in res.rows]
        if len(titles) != len(set(titles)):
            st.markdown(f'<div class="err">⚠ {len(titles) - len(set(titles))} duplicate title(s) — the LLM '
                        'mixed rows from several tables on the page. Name the table in the prompt.</div>',
                        unsafe_allow_html=True)
        if res.error:
            st.markdown(f'<div class="err">{html.escape(res.error)}</div>', unsafe_allow_html=True)

        if res.rows:
            # st.table (not st.dataframe): it wraps long titles, so all four fields stay
            # readable in a quarter-width column on a projector.
            df = pd.DataFrame(res.rows).astype(str).replace({"None": "—"})
            bad = {}
            if mode != "live" and not custom:
                df.insert(0, "✓", ["✓" if f else "✗" for f in flags] + ["✗"] * (len(df) - len(flags)))
                bad = {i: wrong_fields(r, i, top_n) for i, r in enumerate(res.rows)}

            def style_row(row):
                wrong = {COLUMN_LABELS[f] for f in bad.get(row.name, [])}
                return [WRONG_CELL if c in wrong or (c == "✓" and wrong) else "" for c in row.index]

            df["worldwide_gross"] = df["worldwide_gross"].str.replace("$", "\\$", regex=False)  # no LaTeX
            df = df.rename(columns=COLUMN_LABELS)
            st.table(df.style.apply(style_row, axis=1), hide_index=True, border="horizontal")

        for line in res.info:
            st.markdown(f'<div class="info">• {html.escape(line)}</div>', unsafe_allow_html=True)
        if res.raw_preview:
            with st.expander("Raw output / traceback"):
                st.code(res.raw_preview, language="text")


def render_any(key: str, res: ScrapeResult | None, meta: dict | None) -> None:
    """Any URL mode: free-form columns, no ground truth."""
    if key not in LLM_METHODS:
        st.markdown('<div class="badge skip">— Not applicable</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="skipmsg">{html.escape(NOT_APPLICABLE)}</div>', unsafe_allow_html=True)
        return
    if res.skipped:
        st.markdown('<div class="badge skip">⚠ Skipped</div>', unsafe_allow_html=True)
        st.markdown(f'<div class="skipmsg">{html.escape(res.error or "")}</div>', unsafe_allow_html=True)
        return
    badge = '<div class="badge ok">✓ Success</div>' if res.ok else '<div class="badge fail">✗ Failed</div>'
    st.markdown(badge, unsafe_allow_html=True)
    parts = [f"⏱ <b>{res.duration_s:.2f} s</b>", f"{len(res.rows)} rows"]
    if res.cost_note:
        parts.append(f"💰 {html.escape(res.cost_note)}")
    st.markdown(f'<div class="metrics">{" · ".join(parts)}</div>', unsafe_allow_html=True)
    if res.error:
        st.markdown(f'<div class="err">{html.escape(res.error)}</div>', unsafe_allow_html=True)
    if res.rows:
        df = pd.DataFrame(res.rows[:MAX_SHOWN_ROWS]).fillna("").astype(str)
        df = df.apply(lambda col: col.str.replace("$", "\\$", regex=False))     # no LaTeX in st.table
        df.columns = [str(c).replace("$", "\\$") for c in df.columns]
        st.table(df, hide_index=True, border="horizontal")
        if len(res.rows) > MAX_SHOWN_ROWS:
            st.caption(f"Showing the first {MAX_SHOWN_ROWS} of {len(res.rows)} rows.")
    for line in res.info:
        st.markdown(f'<div class="info">• {html.escape(line)}</div>', unsafe_allow_html=True)
    if res.raw_preview:
        with st.expander("Raw output / traceback"):
            st.code(res.raw_preview, language="text")


def code_for(module) -> str:
    fns = getattr(module, "ANY_SHOW_CODE", module.SHOW_CODE) if any_mode else module.SHOW_CODE
    return "\n\n".join(textwrap.dedent(inspect.getsource(fn)) for fn in fns)


def execute(key: str) -> tuple[ScrapeResult, dict]:
    mod = METHODS[key][2]
    if any_mode:                                   # free-form run: never written to the replay backup
        if key not in LLM_METHODS:
            return ScrapeResult(skipped=True, error=NOT_APPLICABLE), {}
        return mod.scrape_any(url, prompt), {"replay": False}
    res = mod.scrape(url, mode, prompt, top_n=top_n)
    if key not in LLM_METHODS or prompt.strip() == default_prompt(top_n):   # replay = backup of the standard demo
        save_replay(mode, key, url, res, top_n)
    return res, {"replay": False}


def from_replay(key: str) -> tuple[ScrapeResult, dict]:
    if any_mode:
        return ScrapeResult(skipped=True, error="Replay is not available in Any URL mode (needs the network)."), {}
    hit = load_replay(mode, key, top_n)
    if hit is None:
        return ScrapeResult(skipped=True, error="No recording for this mode yet — run it once online."), {}
    res, payload = hit
    return res, {"replay": True, "recorded_at": payload["recorded_at"]}


# ------------------------------------------------------------------ columns
cols = st.columns(4, gap="small")
boxes, run_one = {}, {}
for col, (key, (name, sub, module)) in zip(cols, METHODS.items()):
    with col:
        st.subheader(name)
        st.markdown(f'<div class="method-sub">{sub}</div>', unsafe_allow_html=True)
        run_one[key] = st.button("Run", key=f"run_{key}", width="stretch")
        boxes[key] = st.empty()
        with st.expander("Show code"):
            st.code(code_for(module), language="python")

to_run = [k for k in METHODS if run_all or run_one[k]]


def result_key(key: str) -> tuple:
    return (mode, key, url, prompt.strip()) if any_mode else (mode, key, top_n)

for key in METHODS:                       # paint previous results (or "running…")
    if key in to_run:
        with boxes[key].container():
            st.markdown('<div class="badge run">⏳ Running…</div>', unsafe_allow_html=True)
    else:
        render_result(boxes[key], key, *ss["results"].get(result_key(key), (None, None)))

if to_run:
    worker = from_replay if replay else execute
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(worker, k): k for k in to_run}
        for fut in as_completed(futures):            # each column fills in as soon as it finishes
            k = futures[fut]
            res, meta = fut.result()
            ss["results"][result_key(k)] = (res, meta)
            render_result(boxes[k], k, res, meta)
    if ss.get("_mem_count") != scrapling_scraper.memory_count():
        ss["_mem_count"] = scrapling_scraper.memory_count()
        st.rerun()                                   # refresh the sidebar's fingerprint counter

st.divider()
st.caption("Data: English Wikipedia, “List of highest-grossing films” (CC BY-SA 4.0). "
           "Snapshots v1/v2 are simplified static copies made for this demo. Nothing is hard-coded: "
           "every number above was scraped just now (or, in REPLAY, recorded from an earlier live run).")
