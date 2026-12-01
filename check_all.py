"""Run every method on every mode and compare with what the demo expects.

    python check_all.py                 # reset Scrapling memory, teach on v1, then test v2
    python check_all.py --keep-memory   # don't reset (e.g. right before the demo)
    python check_all.py --only classic scrapling
    python check_all.py --modes v1 v2
    python check_all.py --top 50        # scrape 50 films instead of 10

Every non-skipped result is also written to cache/replay/ (this fills the replay backup).
Exit code 0 = everything matches the expectation, 1 = at least one mismatch.
"""
from __future__ import annotations

import argparse
import sys

from scrapers import classic, firecrawl_scraper, scrapegraph_scraper, scrapling_scraper
from scrapers.common import TOP_N, TOP_N_CHOICES, compare_to_truth, default_url, save_replay

METHODS = {"classic": classic, "scrapling": scrapling_scraper,
           "scrapegraph": scrapegraph_scraper, "firecrawl": firecrawl_scraper}
MODES = ["live", "v1", "v2"]                      # v1 must run before v2 (Scrapling learns on v1)
EXPECT_FAIL = {("classic", "v2")}                 # the whole point of the demo


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep-memory", action="store_true")
    ap.add_argument("--only", nargs="*", choices=list(METHODS), default=list(METHODS))
    ap.add_argument("--modes", nargs="*", choices=MODES, default=MODES)
    ap.add_argument("--top", type=int, choices=TOP_N_CHOICES, default=TOP_N)
    args = ap.parse_args()

    if not args.keep_memory and "scrapling" in args.only:
        print(f"Scrapling memory reset ({scrapling_scraper.reset_memory()} fingerprint(s) removed)")

    lines, mismatches = [], 0
    for mode in [m for m in MODES if m in args.modes]:
        url = default_url(mode)
        print(f"\n== {mode}: {url}")
        for name in args.only:
            res = METHODS[name].scrape(url, mode, None, top_n=args.top)
            save_replay(mode, name, url, res, args.top)
            if res.skipped:
                status, verdict = "skipped", "SKIP"
            else:
                status = "ok" if res.ok else "FAILED"
                expected_ok = (name, mode) not in EXPECT_FAIL
                good = res.ok == expected_ok
                if res.ok:
                    good = good and len(res.rows) == args.top
                if res.ok and mode != "live":
                    good = good and compare_to_truth(res.rows, args.top)[1] == args.top
                verdict = "PASS" if good else "MISMATCH"
                mismatches += not good
            acc = "-"
            if mode != "live" and not res.skipped:
                _, c, t = compare_to_truth(res.rows, args.top)
                acc = f"{c}/{t}"
            note = (res.error or "; ".join(i for i in res.info if not i.startswith("Fetcher")) or "")[:90]
            lines.append((name, mode, status, len(res.rows), acc, f"{res.duration_s:.2f}s", verdict, note))
            print(f"   {name:12} {status:8} rows={len(res.rows):<3} acc={acc:6} {res.duration_s:6.2f}s  {verdict}")

    hdr = ("method", "mode", "result", "rows", "accuracy", "time", "vs expected", "note")
    widths = [max(len(str(x[i])) for x in [hdr, *lines]) for i in range(len(hdr))]
    fmt = " | ".join(f"{{:{w}}}" for w in widths)
    print("\n" + fmt.format(*hdr))
    print("-+-".join("-" * w for w in widths))
    for line in sorted(lines, key=lambda l: (list(METHODS).index(l[0]), MODES.index(l[1]))):
        print(fmt.format(*line))
    print(f"\n{'ALL AS EXPECTED' if mismatches == 0 else f'{mismatches} MISMATCH(ES)'}"
          f" (top {args.top}; expected: classic fails only on v2; everything else {args.top}/{args.top} on snapshots;"
          " SKIP = no key/public URL)")
    return 1 if mismatches else 0


if __name__ == "__main__":
    sys.exit(main())
