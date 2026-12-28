import re

def merge_with_details_cache(record, cache_row):
    """Fill missing contact and strong_reviews fields from sidecar cache."""
    if not cache_row:
        return record
    for field in ("name", "phone", "website", "address"):
        if not record.get(field) and cache_row.get(field):
            record[field] = cache_row[field]
    if not record.get("suburb"):
        suburb_val = cache_row.get("suburb") or cache_row.get("address", "")
        if suburb_val:
            record["suburb"] = suburb_val
    if "strong_reviews_flag" not in record or record.get("strong_reviews_flag") in ("", None):
        if cache_row.get("strong_reviews_flag") is not None:
            record["strong_reviews_flag"] = cache_row["strong_reviews_flag"]
    return record

import argparse
import csv
from pathlib import Path

DETAILS_CACHE_FILE = "details_cache.csv"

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
from pathlib import Path

FIELDNAMES = [
    "rank",
    "segment",
    "priority_score",
    "score_v2_b",
    "score_v2_a",
    "partial_score",
    "place_id",
    "source_query",
    "name",
    "suburb",
    "trade",
    "phone",
    "website",
    "has_site",
    "psi",
    "builder",
    "strong_reviews_flag",
    "low_reviews_flag",
    "abn",
    "acn",
    "abn_status",
    "spam_act_status",
]


def _int(value, default=0) -> int:
    try:
        return int(float(str(value).strip()))
    except (TypeError, ValueError):
        return default


def _load_by_place_id(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as f:
        return {
            (r.get("place_id") or "").strip(): r
            for r in csv.DictReader(f)
            if (r.get("place_id") or "").strip()
        }


def extract_acn(abn: str) -> str:
    """Extract 9-digit ACN from an 11-digit company ABN if valid."""
    clean = re.sub(r"\D", "", str(abn or ""))
    if len(clean) == 11:
        return clean[2:]
    return ""

def load_enrich_seeds(seeds_path: Path = Path("enrich_seeds.csv")) -> dict[str, dict]:
    if not seeds_path.exists():
        return {}
    seeds = {}
    try:
        with seeds_path.open(newline="", encoding="utf-8-sig") as f:
            for r in csv.DictReader(f):
                pid = (r.get("place_id") or "").strip()
                if pid:
                    seeds[pid] = r
    except Exception:
        pass
    return seeds


def build_queue(
    leads_path: Path = Path("leads.csv"),
    scored_path: Path = Path("scored.csv"),
    scored_v2_path: Path = Path("scored_v2.csv"),
    cache_path: Path = Path(DETAILS_CACHE_FILE),
    seeds_path: Path = Path(\"enrich_seeds.csv\"),
) -> list[dict]:
    leads = _load_by_place_id(leads_path)
    scored = _load_by_place_id(scored_path)
    scored_v2 = _load_by_place_id(scored_v2_path)
    details_cache = load_details_cache(cache_path)
    seeds = load_enrich_seeds(seeds_path)

    all_ids = list(dict.fromkeys([*scored_v2.keys(), *scored.keys(), *leads.keys()]))
    rows: list[dict] = []

    for pid in all_ids:
        lead = leads.get(pid, {})
        s1 = scored.get(pid, {})
        s2 = scored_v2.get(pid, {})

        segment = (s2.get("segment") or "").strip()
        if segment not in {"A", "B"}:
            continue

        score_b = _int(s2.get("score_v2_b"))
        score_a = _int(s2.get("score_v2_a"))
        partial = _int(s1.get("partial_score"))
        priority = score_b if segment == "B" else score_a

        row = {
            "segment": segment,
                "priority_score": priority,
                "score_v2_b": score_b,
                "score_v2_a": score_a,
                "partial_score": partial,
                "place_id": pid,
                "source_query": (lead.get("source_query") or "").strip(),
                "name": (lead.get("name") or lead.get("title") or "").strip(),
                "suburb": (lead.get("suburb") or "").strip(),
                "trade": (lead.get("trade") or lead.get("category") or "").strip(),
                "phone": (lead.get("phone") or lead.get("phone_number") or "").strip(),
                "website": (lead.get("website") or lead.get("websiteUri") or "").strip(),
                "has_site": (s1.get("has_site") or "").strip(),
                "psi": (s1.get("psi") or "").strip(),
                "builder": (s1.get("builder") or "").strip(),
                "strong_reviews_flag": (s1.get("strong_reviews_flag") or "").strip(),
                "low_reviews_flag": (s1.get("low_reviews_flag") or "").strip(),
            }
        seed = seeds.get(pid, {})
        abn_val = (seed.get("abn") or "").strip()
        acn_val = extract_acn(abn_val)
        abn_status_val = (seed.get("abn_status") or ("active" if abn_val else "")).strip()

        row["abn"] = abn_val
        row["acn"] = acn_val
        row["abn_status"] = abn_status_val
        row["spam_act_status"] = "needs_review" 
        row = merge_with_details_cache(row, details_cache.get(pid))
        rows.append(row)

    segment_order = {"B": 0, "A": 1}
    rows.sort(
        key=lambda r: (
            segment_order.get(r["segment"], 9),
            -r["priority_score"],
            -r["partial_score"],
            r["place_id"],
        )
    )

    for idx, row in enumerate(rows, start=1):
        row["rank"] = idx
    return rows


def main() -> int:
    details_cache = load_details_cache()
    parser = argparse.ArgumentParser(description="Build Segment B / A outreach queue.")
    parser.add_argument("--leads", type=Path, default=Path("leads.csv"))
    parser.add_argument("--scored", type=Path, default=Path("scored.csv"))
    parser.add_argument("--scored-v2", type=Path, default=Path("scored_v2.csv"))
    parser.add_argument("--cache", type=Path, default=Path(DETAILS_CACHE_FILE))
    parser.add_argument("--out", type=Path, default=Path("outreach_queue_v2.csv"))
    parser.add_argument("--limit", type=int, default=0, help="0 means all rows.")
    args = parser.parse_args()

    rows = build_queue(args.leads, args.scored, args.scored_v2, cache_path=args.cache)
    if args.limit > 0:
        rows = rows[: args.limit]

    with args.out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    seg_b = sum(1 for r in rows if r["segment"] == "B")
    seg_a = sum(1 for r in rows if r["segment"] == "A")
    print(f"Wrote {len(rows)} rows to {args.out} (Segment B: {seg_b}, Segment A: {seg_a})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())