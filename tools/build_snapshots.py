"""Build the static snapshot pages (docs/v1, docs/v2) and data/ground_truth.json.

Both pages are generated from the same frozen data (data/snapshot_source.json), so
v1, v2 and the ground truth can never drift apart.

    python tools/build_snapshots.py
"""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = json.loads((ROOT / "data" / "snapshot_source.json").read_text(encoding="utf-8"))
FILMS = SRC["films"]
INFL = SRC["inflation_adjusted"]
NOTES = SRC["notes"]
NOTE_IDS = {label: n["id"] for label, n in NOTES.items()}   # "T" -> "Titanic" (anchor ids)

LEAD = (
    "Films generate income from several revenue streams, including theatrical exhibition, "
    "home video, television broadcast rights, and merchandising. However, theatrical box-office "
    "earnings are the primary metric for trade publications in assessing the success of a film, "
    "mostly because of the availability of the data compared to sales figures for home video and "
    "broadcast rights, but also because of historical practice."
)
SECTION_INTRO = (
    "With a worldwide box-office gross of over $2.9 billion, Avengers: Endgame is proclaimed to be "
    "the \"highest-grossing\" film, but such claims usually refer to theatrical revenues only and do "
    "not take into account home video and television income, which can form a significant portion "
    "of a film's earnings."
)

e = html.escape


def attribution(version: str) -> str:
    return (
        f"Snapshot {version} of <a href=\"{SRC['source_url']}\">“List of highest-grossing films”</a> "
        f"from English Wikipedia, retrieved {SRC['retrieved']}. Text and data are available under the "
        f"<a href=\"{SRC['license_url']}\">{SRC['license']}</a> license; this is a simplified static copy "
        "made for a university course demo (Scraping Arena) and is not affiliated with Wikipedia or the "
        "Wikimedia Foundation."
    )


# --------------------------------------------------------------------------- v1
V1_CSS = """
body{margin:0;background:#f8f9fa;color:#202122;font-family:sans-serif;font-size:15px}
.vector-header{display:flex;align-items:center;gap:16px;padding:10px 24px;background:#fff;border-bottom:1px solid #eaecf0}
.mw-logo{font-family:'Linux Libertine','Georgia','Times',serif;font-size:22px;letter-spacing:.5px}
.mw-logo small{display:block;font-family:sans-serif;font-size:11px;letter-spacing:0;color:#54595d}
.snapshot-note{margin-left:auto;font-size:12px;color:#54595d;background:#eaf3ff;border:1px solid #a3d3ff;padding:4px 8px;border-radius:2px}
.mw-page-container{max-width:1000px;margin:0 auto;padding:0 24px 40px;background:#fff;min-height:100vh}
h1.firstHeading{font-family:'Linux Libertine','Georgia','Times',serif;font-weight:normal;font-size:28.8px;margin:0;padding-top:20px;border-bottom:1px solid #a2a9b1}
#siteSub{font-size:12.7px;color:#54595d;margin:6px 0 16px}
h2{font-family:'Linux Libertine','Georgia','Times',serif;font-weight:normal;font-size:21px;border-bottom:1px solid #a2a9b1;margin:24px 0 8px}
p{line-height:1.6}
a{color:#3366cc;text-decoration:none}
table.wikitable{background:#f8f9fa;color:#202122;margin:1em 0;border:1px solid #a2a9b1;border-collapse:collapse}
table.wikitable>caption{font-weight:bold;padding:4px}
table.wikitable>tbody>tr>th,table.wikitable>tbody>tr>td{border:1px solid #a2a9b1;padding:4px 8px}
table.wikitable>tbody>tr>th{background:#eaecf0;text-align:center}
table.plainrowheaders th[scope=row]{font-weight:normal;text-align:left}
td.num{text-align:right}
sup{font-size:75%;line-height:0}
.reflist{font-size:13px}
.license-footer{margin-top:32px;padding-top:12px;border-top:1px solid #a2a9b1;font-size:12px;color:#54595d}
"""


def v1_peak_note(f: dict, field: str = "peak") -> str:
    n = f.get(f"{field}_note")
    return f'<sup class="plainlinks nourlexpansion citation"><a href="#endnote_{NOTE_IDS[n]}">{n}</a></sup>' if n else ""


def v1_film_row(f: dict) -> str:
    note = (
        f'<sup class="plainlinks nourlexpansion citation" id="ref_{NOTE_IDS[f["note"]]}">'
        f'<a href="#endnote_{NOTE_IDS[f["note"]]}">{f["note"]}</a></sup>'
        if f["note"] else ""
    )
    style = ' style="background:#b6fcb6;"' if f["dagger"] else ""
    dagger = " †" if f["dagger"] else ""
    return (
        "<tr>"
        f'<td>{f["rank"]}{v1_peak_note(f, "rank")}</td><td>{f["peak"]}{v1_peak_note(f)}</td>'
        f'<th scope="row"{style}><i><a href="{e(f["href"])}" title="{e(f["title"])}">{e(f["title"])}</a></i>{dagger}</th>'
        f'<td>{note}{f["gross"]}</td>'
        f'<td>{f["year"]}</td>'
        f'<td><sup class="reference"><a href="#cite_note-{f["rank"]}">[{f["rank"]}]</a></sup></td>'
        "</tr>"
    )


def build_v1() -> str:
    rows = "\n".join(v1_film_row(f) for f in FILMS)
    infl = "\n".join(
        f'<tr><td>{r["rank"]}</td><th scope="row"><i>{e(r["title"])}</i></th>'
        f'<td>{r["gross"]}</td><td>{r["year"]}</td></tr>'
        for r in INFL
    )
    notes = "\n".join(
        f'<li id="endnote_{NOTE_IDS[k]}"><b>{k}</b> — {e(v["text"])}</li>' for k, v in NOTES.items()
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>List of highest-grossing films — Snapshot v1</title>
<style>{V1_CSS}</style>
</head>
<body class="skin-vector mediawiki ltr">
<header class="vector-header">
  <div class="mw-logo">Wikipedia <span style="font-size:14px;color:#54595d">(static copy)</span><small>Unofficial snapshot for a classroom demo — not the live site</small></div>
  <div class="snapshot-note">Static snapshot v1 (original layout) · demo copy</div>
</header>
<div class="mw-page-container">
<main id="content" class="mw-body">
  <h1 id="firstHeading" class="firstHeading mw-first-heading">List of highest-grossing films</h1>
  <div id="siteSub">From Wikipedia, the free encyclopedia</div>
  <div id="mw-content-text" class="mw-body-content">
  <div class="mw-content-ltr mw-parser-output" lang="en" dir="ltr">
    <p>{e(LEAD)}</p>
    <h2 id="Highest-grossing_films">Highest-grossing films</h2>
    <p>{e(SECTION_INTRO)}</p>
    <table class="wikitable sortable plainrowheaders">
      <caption>Highest-grossing films</caption>
      <tbody>
        <tr><th>Rank</th><th>Peak</th><th>Title</th><th>Worldwide gross</th><th>Year</th><th><abbr title="References">Ref</abbr></th></tr>
{rows}
      </tbody>
    </table>
    <p><small>† Background shading indicates films playing in cinemas around the world.</small></p>
    <h2 id="Adjusted_for_inflation">Highest-grossing films adjusted for inflation</h2>
    <table class="wikitable plainrowheaders">
      <caption>Highest-grossing films as of 2025 adjusted for inflation</caption>
      <tbody>
        <tr><th>Rank</th><th>Title</th><th>Worldwide gross (2025 $)</th><th>Year</th></tr>
{infl}
      </tbody>
    </table>
    <h2 id="Notes">Notes</h2>
    <ol class="reflist">
{notes}
    </ol>
  </div>
  </div>
  <footer class="license-footer">{attribution("v1")}</footer>
</main>
</div>
</body>
</html>
"""


# --------------------------------------------------------------------------- v2
# What changes in v2 (keep this list in sync with README / DEMO_SCRIPT):
#   1. table class "wikitable sortable plainrowheaders" -> "data-grid ranking-table" (+ new id)
#   2. table wrapped in two extra <div>s (card + horizontal scroller) inside a <section>
#   3. header row moved into <thead>; title cell <th scope="row"> -> <td class="col-title">
#   4. page containers renamed (mw-content-text / mw-parser-output -> app-shell / article-body)
#   5. column label "Worldwide gross" -> "Worldwide box office"; completely new visual style
#   6. the second (inflation) table is renamed the same way, so no "wikitable" is left anywhere
V2_CSS = """
:root{--ink:#14161a;--muted:#5b6170;--line:#e3e6ec;--accent:#5b4bdb;--bg:#f3f4f8}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 system-ui,-apple-system,'Segoe UI',Roboto,sans-serif}
.topbar{display:flex;align-items:center;gap:14px;padding:14px 32px;background:#14161a;color:#fff}
.brand{font-weight:800;letter-spacing:.3px}
.brand span{color:#a99bff}
.pill{margin-left:auto;font-size:12px;background:#2a2d36;padding:4px 10px;border-radius:999px;color:#cfd3dc}
.app-shell{max-width:1060px;margin:28px auto;padding:0 24px}
.hero h1{font-size:34px;line-height:1.15;margin:0 0 6px}
.hero .kicker{color:var(--accent);font-weight:700;text-transform:uppercase;font-size:12px;letter-spacing:1px}
.hero .sub{color:var(--muted);margin:0 0 20px}
.article-body p{color:#2c3038}
.panel{background:#fff;border:1px solid var(--line);border-radius:14px;box-shadow:0 6px 24px rgba(20,22,26,.06);margin:24px 0;overflow:hidden}
.panel-head{padding:16px 20px;border-bottom:1px solid var(--line);display:flex;align-items:baseline;gap:10px}
.panel-head h2{margin:0;font-size:20px}
.panel-head .meta{color:var(--muted);font-size:13px}
.scroll-x{overflow-x:auto}
table.data-grid{width:100%;border-collapse:separate;border-spacing:0}
table.data-grid caption{caption-side:bottom;text-align:left;padding:10px 20px;color:var(--muted);font-size:13px}
table.data-grid thead th{position:sticky;top:0;background:#fafbfd;text-align:left;font-size:12px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);padding:10px 20px;border-bottom:1px solid var(--line)}
table.data-grid td{padding:11px 20px;border-bottom:1px solid var(--line)}
table.data-grid tbody tr:hover{background:#f7f6ff}
td.col-title a{color:var(--ink);font-weight:600;text-decoration:none}
td.col-title a:hover{color:var(--accent)}
.still-running{display:inline-block;margin-left:6px;font-size:11px;color:#0a7a3d;background:#e3f8ec;border-radius:6px;padding:0 6px}
.fn{font-size:11px;color:var(--accent);margin-right:4px;vertical-align:super}
.muted{color:var(--muted)}
.notes{font-size:13px;color:var(--muted)}
.site-footer{margin:32px 0;font-size:12px;color:var(--muted)}
.site-footer a,.article-body a{color:var(--accent)}
"""


def v2_peak_note(f: dict, field: str = "peak") -> str:
    n = f.get(f"{field}_note")
    return f'<sup class="fn"><a href="#note-{NOTE_IDS[n]}">{n}</a></sup>' if n else ""


def v2_film_row(f: dict) -> str:
    note = (
        f'<sup class="fn"><a href="#note-{NOTE_IDS[f["note"]]}">{f["note"]}</a></sup>' if f["note"] else ""
    )
    running = '<span class="still-running">†</span>' if f["dagger"] else ""
    return (
        '<tr class="film-row">'
        f'<td class="col-rank">{f["rank"]}{v2_peak_note(f, "rank")}</td><td class="col-peak muted">{f["peak"]}{v2_peak_note(f)}</td>'
        f'<td class="col-title"><a href="{e(f["href"])}">{e(f["title"])}</a>{running}</td>'
        f'<td class="col-gross">{note}{f["gross"]}</td>'
        f'<td class="col-year">{f["year"]}</td>'
        f'<td class="col-src muted"><a href="#src-{f["rank"]}">[{f["rank"]}]</a></td>'
        "</tr>"
    )


def build_v2() -> str:
    rows = "\n".join(v2_film_row(f) for f in FILMS)
    infl = "\n".join(
        f'<tr><td>{r["rank"]}</td><td class="col-title">{e(r["title"])}</td>'
        f'<td>{r["gross"]}</td><td>{r["year"]}</td></tr>'
        for r in INFL
    )
    notes = "\n".join(
        f'<li id="note-{NOTE_IDS[k]}"><b>{k}</b> — {e(v["text"])}</li>' for k, v in NOTES.items()
    )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>List of highest-grossing films — Snapshot v2 (redesigned)</title>
<style>{V2_CSS}</style>
</head>
<body>
<nav class="topbar">
  <div class="brand">Wiki<span>Lists</span></div>
  <div class="pill">Static snapshot v2 · simulated redesign · demo copy</div>
</nav>
<div class="app-shell">
<main class="article-body">
  <header class="hero">
    <div class="kicker">Film · Box office</div>
    <h1>List of highest-grossing films</h1>
    <p class="sub">Based on English Wikipedia</p>
  </header>
  <p>{e(LEAD)}</p>
  <section class="panel" id="ranking">
    <div class="panel-head"><h2>Highest-grossing films</h2><span class="meta">Top {len(FILMS)} · nominal US$</span></div>
    <div class="panel-body">
      <div class="scroll-x">
        <table class="data-grid ranking-table" id="top-grossing">
          <caption>† still playing in cinemas around the world</caption>
          <thead>
            <tr><th>Rank</th><th>Peak</th><th>Title</th><th>Worldwide box office</th><th>Year</th><th>Source</th></tr>
          </thead>
          <tbody>
{rows}
          </tbody>
        </table>
      </div>
    </div>
  </section>
  <p>{e(SECTION_INTRO)}</p>
  <section class="panel" id="inflation">
    <div class="panel-head"><h2>Adjusted for inflation</h2><span class="meta">2025 US$</span></div>
    <div class="panel-body">
      <div class="scroll-x">
        <table class="data-grid compact">
          <thead><tr><th>Rank</th><th>Title</th><th>Worldwide gross (2025 $)</th><th>Year</th></tr></thead>
          <tbody>
{infl}
          </tbody>
        </table>
      </div>
    </div>
  </section>
  <ol class="notes">
{notes}
  </ol>
  <footer class="site-footer">{attribution("v2")}</footer>
</main>
</div>
</body>
</html>
"""


# ------------------------------------------------------------------------ index
def build_index() -> str:
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Scraping Arena snapshots</title>
<style>body{{font:16px/1.6 system-ui,sans-serif;max-width:680px;margin:40px auto;padding:0 16px;color:#222;background:#fff}}a{{color:#3366cc}}</style>
</head><body>
<h1>Scraping Arena — snapshot pages</h1>
<ul>
<li><a href="v1/">Snapshot v1 — original (Wikipedia-like) layout</a></li>
<li><a href="v2/">Snapshot v2 — simulated redesign</a></li>
</ul>
<p><small>{attribution("pages")}</small></p>
</body></html>
"""


def main() -> None:
    docs = ROOT / "docs"
    (docs / "v1").mkdir(parents=True, exist_ok=True)
    (docs / "v2").mkdir(parents=True, exist_ok=True)
    (docs / "v1" / "index.html").write_text(build_v1(), encoding="utf-8")
    (docs / "v2" / "index.html").write_text(build_v2(), encoding="utf-8")
    (docs / "index.html").write_text(build_index(), encoding="utf-8")
    (docs / ".nojekyll").write_text("", encoding="utf-8")

    truth = {
        "source_url": SRC["source_url"],
        "retrieved": SRC["retrieved"],
        "license": SRC["license"],
        "rows": [
            {"rank": f["rank"], "title": f["title"], "worldwide_gross": f["gross"], "year": f["year"]}
            for f in FILMS            # all 50; the app compares the first N
        ],
    }
    (ROOT / "data" / "ground_truth.json").write_text(
        json.dumps(truth, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("wrote docs/v1/index.html, docs/v2/index.html, docs/index.html, data/ground_truth.json")


if __name__ == "__main__":
    main()
