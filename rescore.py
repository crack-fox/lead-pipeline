import csv

from scoring_v2 import score_row


def main() -> None:
    with open("scored.csv", newline="", encoding="utf-8") as src:
        rows = list(csv.DictReader(src))

    fieldnames = ["place_id", "score_v2_a", "score_v2_b", "segment"]
    with open("scored_v2.csv", "w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            result = score_row(row)
            writer.writerow(
                {
                    "place_id": row.get("place_id", ""),
                    **result,
                }
            )
    print(f"Wrote {len(rows)} rows to scored_v2.csv")


if __name__ == "__main__":
    main()
