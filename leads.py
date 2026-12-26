import csv
import os
import time
import requests

KEY = os.environ["GOOGLE_PLACES_KEY"]
URL = "https://places.googleapis.com/v1/places:searchText"

SUBURBS = [
    "Parramatta",
    "Blacktown",
    "Penrith",
    "Liverpool",
    "Bankstown",
    "Chatswood",
    "Hornsby",
    "Ryde",
    "Hurstville",
    "Strathfield",
]

TRADES = [
    "plumber",
    "electrician",
    "roofer",
]


def search_ids(query: str, max_pages: int = 3) -> list[str]:
    ids, token = [], None
    for page in range(1, max_pages + 1):
        body = {"textQuery": query, "pageSize": 20}
        if token:
            body["pageToken"] = token
        r = requests.post(
            URL,
            json=body,
            headers={
                "X-Goog-Api-Key": KEY,
                "X-Goog-FieldMask": "places.id,nextPageToken",
            },
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        page_ids = [p["id"] for p in data.get("places", []) if p.get("id")]
        ids.extend(page_ids)
        print(f"  page {page}: +{len(page_ids)} ids", flush=True)
        token = data.get("nextPageToken")
        if not token:
            break
        time.sleep(1.5)
    return ids


def main() -> None:
    queries = [(trade, f"{trade} in {suburb} NSW") for suburb in SUBURBS for trade in TRADES]
    seen: dict[str, str] = {}

    for i, (trade, q) in enumerate(queries, start=1):
        print(f"[{i}/{len(queries)}] {q}", flush=True)
        try:
            for pid in search_ids(q):
                seen.setdefault(pid, trade)
        except Exception as e:
            print(f"  WARN query failed: {str(e)[:120]}", flush=True)
        time.sleep(1)

    with open("leads.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["place_id", "source_query"])
        for pid, trade in seen.items():
            w.writerow([pid, trade])

    print(f"Wrote {len(seen)} unique place_ids to leads.csv", flush=True)


if __name__ == "__main__":
    main()
