import csv
import sys
from collections import Counter

VALID_SCORES = {0, 10, 20, 30, 40}


def main() -> int:
    path = "scored.csv"
    try:
        with open(path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    except FileNotFoundError:
        print("FAIL: scored.csv not found")
        return 1

    issues = []
    if not rows:
        issues.append("File is empty")

    pids = [(r.get("place_id") or "").strip() for r in rows]
    pid_counts = Counter(p for p in pids if p)
    dupes = [p for p, c in pid_counts.items() if c > 1]
    if dupes:
        issues.append(f"{len(dupes)} duplicate place_ids")

    for r in rows:
        pid = (r.get("place_id") or "").strip()
        if not pid:
            issues.append("Blank place_id")
            continue
        score_raw = (r.get("partial_score") or "").strip()
        if not score_raw.isdigit():
            issues.append(f"{pid}: non-numeric score")
            continue
        s = int(score_raw)
        if s not in VALID_SCORES:
            issues.append(f"{pid}: impossible score {s}")
        has_site = (r.get("has_site") or "").strip() == "True"
        if not has_site and s < 30:
            issues.append(f"{pid}: no site but score {s}")
        if has_site and s > 20:
            issues.append(f"{pid}: has site but score {s}")

    dist = Counter((r.get("partial_score") or "").strip() for r in rows)
    if len(rows) >= 10 and len(dist) == 1:
        issues.append("All scores identical, likely a bug")

    print(f"Rows: {len(rows)}")
    print("Score distribution:")
    for k in sorted(dist.keys(), key=lambda x: int(x) if x.isdigit() else 999):
        print(f"  {k}: {dist[k]}")
    print(f"No-site leads: {sum(1 for r in rows if (r.get('has_site') or '').strip() == 'False')}")

    if issues:
        print(f"FAIL: {len(issues)} issues")
        for item in issues[:20]:
            print(" ", item)
        return 1

    ranked = sorted(rows, key=lambda r: int((r.get("partial_score") or "0").strip()), reverse=True)
    fieldnames = list(rows[0].keys())
    with open("scored_ranked.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(ranked)

    print("PASS: no logic problems found")
    print("Wrote scored_ranked.csv")
    return 0


if __name__ == "__main__":
    sys.exit(main())
