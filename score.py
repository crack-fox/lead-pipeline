import csv
import os
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import requests

KEY = os.environ["GOOGLE_PLACES_KEY"]
LIMIT = 50
SUMMARY_EVERY = 5


def clean_url(url: str) -> str:
    parts = urlsplit(url.strip())
    q = [
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_")
    ]
    return urlunsplit((parts.scheme or "https", parts.netloc, parts.path, urlencode(q), ""))


def get_details(pid: str) -> dict:
    r = requests.get(
        f"https://places.googleapis.com/v1/places/{pid}",
        headers={
            "X-Goog-Api-Key": KEY,
            "X-Goog-FieldMask": "id,websiteUri,rating,userRatingCount,businessStatus",
        },
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def psi_mobile(url: str):
    target = clean_url(url)
    for attempt in range(2):
        try:
            r = requests.get(
                "https://www.googleapis.com/pagespeedonline/v5/runPagespeed",
                params={
                    "url": target,
                    "strategy": "mobile",
                    "category": "performance",
                    "key": KEY,
                },
                timeout=90,
            )
            if r.status_code in (429, 500, 502, 503, 504) and attempt == 0:
                time.sleep(3)
                continue
            r.raise_for_status()
            score = (
                r.json()
                .get("lighthouseResult", {})
                .get("categories", {})
                .get("performance", {})
                .get("score")
            )
            return round(score * 100) if isinstance(score, (int, float)) else None
        except Exception as e:
            if attempt == 1:
                print(f"    psi fail {target}: {str(e)[:80]}", flush=True)
    return None


def html_signals(url: str) -> dict:
    try:
        h = requests.get(
            clean_url(url),
            timeout=20,
            headers={"User-Agent": "Mozilla/5.0"},
        ).text.lower()
        return {
            "viewport": 'name="viewport"' in h or "name='viewport'" in h,
            "schema": "application/ld+json" in h,
            "builder": next(
                (b for b in ("wix", "squarespace", "weebly", "godaddy", "shopify") if b in h),
                "",
            ),
        }
    except Exception:
        return {"viewport": None, "schema": None, "builder": "unreachable"}


def fmt_sec(sec: float) -> str:
    m, s = divmod(max(0, int(round(sec))), 60)
    return f"{m}m{s:02d}s"


def main():
    with open("leads.csv", newline="", encoding="utf-8") as src:
        rows = [r for r in csv.DictReader(src) if (r.get("place_id") or "").strip()][:LIMIT]

    total = len(rows)
    if total == 0:
        print("No place_ids found in leads.csv", flush=True)
        return

    start = time.monotonic()
    written = 0
    skipped = 0
    no_site = 0
    psi_ok = 0
    psi_fail = 0

    print(f"Starting score.py for {total} leads...", flush=True)

    with open("scored.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "place_id",
            "partial_score",
            "has_site",
            "psi",
            "low_reviews_flag",
            "viewport",
            "schema",
            "builder",
        ])
        f.flush()

        for idx, row in enumerate(rows, start=1):
            pid = row["place_id"].strip()
            t0 = time.monotonic()
            try:
                d = get_details(pid)
                site = d.get("websiteUri")
                reviews = d.get("userRatingCount")
                rating = d.get("rating")
                low_reviews = int(
                    (reviews is None or reviews < 15) or (rating is None or rating < 4.0)
                )

                score = 0
                psi_out = ""
                sig = {"viewport": "", "schema": "", "builder": ""}

                if not site:
                    score += 30
                    no_site += 1
                    status_tag = "no_site"
                else:
                    psi_val = psi_mobile(site)
                    if psi_val is None:
                        psi_fail += 1
                        psi_out = ""
                    else:
                        psi_ok += 1
                        psi_out = psi_val
                        if psi_val < 50:
                            score += 10
                    sig = html_signals(site)
                    status_tag = f"psi={psi_out if psi_out != '' else 'ERR'}"

                if low_reviews:
                    score += 10

                w.writerow([
                    pid,
                    score,
                    bool(site),
                    psi_out,
                    low_reviews,
                    sig["viewport"],
                    sig["schema"],
                    sig["builder"],
                ])
                f.flush()
                written += 1
                dt = time.monotonic() - t0
                print(
                    f"[{idx}/{total}] {pid[:18]}... score={score} {status_tag} ({dt:.1f}s)",
                    flush=True,
                )
            except Exception as e:
                skipped += 1
                dt = time.monotonic() - t0
                print(
                    f"[{idx}/{total}] SKIP {pid[:18]}... ({dt:.1f}s) {str(e)[:90]}",
                    flush=True,
                )

            if idx % SUMMARY_EVERY == 0 or idx == total:
                elapsed = time.monotonic() - start
                avg = elapsed / idx
                eta = avg * (total - idx)
                print(
                    f"--- SUMMARY {idx}/{total} | elapsed={fmt_sec(elapsed)} | "
                    f"eta={fmt_sec(eta)} | written={written} skipped={skipped} "
                    f"no_site={no_site} psi_ok={psi_ok} psi_fail={psi_fail} ---",
                    flush=True,
                )

            if idx < total:
                time.sleep(1)

    print("done", flush=True)


if __name__ == "__main__":
    main()