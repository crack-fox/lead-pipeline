import argparse
import csv

from pathlib import Path

DETAILS_CACHE_FILE = "details_cache.csv"
DETAILS_CACHE_FIELDS = [
    "place_id", "name", "phone", "website", "address",
    "rating", "user_rating_count", "strong_reviews_flag"
]

def load_details_cache(cache_path=DETAILS_CACHE_FILE):
    cache = {}
    p = Path(cache_path)
    if not p.exists():
        return cache
    try:
        with open(p, mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                pid = row.get("place_id")
                if pid:
                    cache[pid] = row
    except Exception as e:
        print(f"[!] Warning reading {cache_path}: {e}")
    return cache

def save_details_cache(cache, cache_path=DETAILS_CACHE_FILE):
    p = Path(cache_path)
    try:
        with open(p, mode="w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=DETAILS_CACHE_FIELDS, extrasaction="ignore")
            writer.writeheader()
            for row in cache.values():
                writer.writerow(row)
    except Exception as e:
        print(f"[!] Warning writing {cache_path}: {e}")
import os
import time
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
import requests

KEY = os.environ["GOOGLE_PLACES_KEY"]
LIMIT = 50
SUMMARY_EVERY = 5
FIELDNAMES = [
    "place_id",
    "partial_score",
    "has_site",
    "psi",
    "low_reviews_flag",
    "strong_reviews_flag",
    "viewport",
    "schema",
    "builder",
]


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
            "X-Goog-FieldMask": "id,displayName,formattedAddress,nationalPhoneNumber,websiteUri,rating,userRatingCount,businessStatus",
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


def parse_args():
    parser = argparse.ArgumentParser(description="Score lead place IDs.")
    parser.add_argument(
        "--skip-existing",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Skip place IDs already present in scored.csv (default: enabled).",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=LIMIT,
        help=f"Maximum leads to score (default: {LIMIT}).",
    )
    parser.add_argument(
        "--retry-blank-psi",
        action="store_true",
        help="Retry PageSpeed for existing rows whose PSI value is blank.",
    )
    args = parser.parse_args()
    if args.limit < 0:
        parser.error("--limit must be zero or greater")
    return args


def _read_existing():
    try:
        with open("scored.csv", newline="", encoding="utf-8") as src:
            return {
                (row.get("place_id") or "").strip(): row
                for row in csv.DictReader(src)
                if (row.get("place_id") or "").strip()
            }
    except FileNotFoundError:
        return {}


def _partial_score(has_site, psi_value, low_reviews):
    score = 0 if has_site else 30
    if psi_value is not None and psi_value < 50:
        score += 10
    if low_reviews:
        score += 10
    return score


def _retry_psi(row):
    if (row.get("has_site") or "").strip().lower() != "true":
        return False
    details = get_details(row["place_id"])
    site = details.get("websiteUri")
    if not site:
        row["has_site"] = False
        row["psi"] = ""
        row["viewport"] = ""
        row["schema"] = ""
        row["builder"] = ""
        row["partial_score"] = _partial_score(
            False, None, (row.get("low_reviews_flag") or "").strip() == "1"
        )
        return True

    psi_value = psi_mobile(site)
    if psi_value is not None:
        row["psi"] = psi_value
    low_reviews = (row.get("low_reviews_flag") or "").strip() == "1"
    row["partial_score"] = _partial_score(
        True, psi_value, low_reviews
    )
    return psi_value is not None


def main():
    args = parse_args()
    with open("leads.csv", newline="", encoding="utf-8") as src:
        rows = [
            r for r in csv.DictReader(src)
            if (r.get("place_id") or "").strip()
        ][:args.limit]

    existing = _read_existing()
    records = dict(existing)
    lead_ids = list(dict.fromkeys(r["place_id"].strip() for r in rows))
    process_ids = [
        pid for pid in lead_ids
        if not (args.skip_existing and pid in existing)
    ]

    retries = []
    if args.retry_blank_psi:
        retries = [
            pid for pid in lead_ids
            if pid in existing
            and (existing[pid].get("psi") or "").strip() == ""
            and (existing[pid].get("has_site") or "").strip().lower() == "true"
        ]
    total = len(process_ids) + len(retries)
    if total == 0:
        print("No leads need scoring or PSI retry.", flush=True)
        return

    start = time.monotonic()
    written = 0
    skipped = 0
    no_site = 0
    psi_ok = 0
    psi_fail = 0

    print(f"Starting score.py for {total} leads...", flush=True)

    for idx, pid in enumerate(process_ids, start=1):
        t0 = time.monotonic()
        try:
            details = get_details(pid)
            site = details.get("websiteUri")
            reviews = details.get("userRatingCount")
            rating = details.get("rating")
            low_reviews = int(
                (reviews is None or reviews < 15) or (rating is None or rating < 4.0)
            )
            strong_reviews = int(

        # --- sidecar cache entry ---
        if 'details_cache' not in locals():
            details_cache = load_details_cache()

        raw_name = details.get("displayName", {})
        biz_name = raw_name.get("text", "") if isinstance(raw_name, dict) else str(raw_name or "")
        biz_phone = details.get("nationalPhoneNumber", "") or details.get("internationalPhoneNumber", "")
        biz_address = details.get("formattedAddress", "")

        details_cache[pid] = {
            "place_id": pid,
            "name": biz_name,
            "phone": biz_phone,
            "website": site,
            "address": biz_address,
            "rating": rating if rating is not None else "",
            "user_rating_count": reviews if reviews is not None else "",
            "strong_reviews_flag": "True" if strong_reviews else "False"
        }
                reviews is not None
                and rating is not None
                and reviews >= 50
                and rating >= 4.5
            )
            psi_value = None
            signals = {"viewport": "", "schema": "", "builder": ""}
            if site:
                psi_value = psi_mobile(site)
                signals = html_signals(site)
                if psi_value is None:
                    psi_fail += 1
                else:
                    psi_ok += 1
            else:
                no_site += 1

            score = _partial_score(bool(site), psi_value, low_reviews)
            records[pid] = {
                "place_id": pid,
                "partial_score": score,
                "has_site": bool(site),
                "psi": "" if psi_value is None else psi_value,
                "low_reviews_flag": low_reviews,
                "strong_reviews_flag": strong_reviews,
                **signals,
            }
            written += 1
            status_tag = "no_site" if not site else f"psi={psi_value if psi_value is not None else 'ERR'}"
            print(
                f"[{idx}/{total}] {pid[:18]}... score={score} {status_tag} "
                f"({time.monotonic() - t0:.1f}s)",
                flush=True,
            )
        except Exception as e:
            skipped += 1
            print(
                f"[{idx}/{total}] SKIP {pid[:18]}... "
                f"({time.monotonic() - t0:.1f}s) {str(e)[:90]}",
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

    for idx, pid in enumerate(retries, start=len(process_ids) + 1):
        try:
            if _retry_psi(records[pid]):
                written += 1
                print(f"[{idx}/{total}] Retried PSI for {pid[:18]}...", flush=True)
            else:
                psi_fail += 1
                print(f"[{idx}/{total}] PSI still blank for {pid[:18]}...", flush=True)
        except Exception as e:
            skipped += 1
            print(f"[{idx}/{total}] PSI retry failed for {pid[:18]}: {str(e)[:90]}", flush=True)

    with open("scored.csv", "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(records.values())

    print("done", flush=True)


if __name__ == "__main__":
    main()
    if 'details_cache' in locals():
        save_details_cache(details_cache)
