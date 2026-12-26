import os, time, csv, requests

KEY = os.environ["GOOGLE_PLACES_KEY"]
URL = "https://places.googleapis.com/v1/places:searchText"

def search_ids(query, max_pages=3):
    ids, token = [], None
    for _ in range(max_pages):
        body = {"textQuery": query, "pageSize": 20}
        if token:
            body["pageToken"] = token
        r = requests.post(URL, json=body, headers={
            "X-Goog-Api-Key": KEY,
            "X-Goog-FieldMask": "places.id,nextPageToken",
        }, timeout=30)
        r.raise_for_status()
        data = r.json()
        ids += [p["id"] for p in data.get("places", [])]
        token = data.get("nextPageToken")
        if not token:
            break
        time.sleep(1)
    return ids

def get_details(place_id):
    r = requests.get(
        f"https://places.googleapis.com/v1/places/{place_id}",
        headers={
            "X-Goog-Api-Key": KEY,
            "X-Goog-FieldMask": "id,displayName,websiteUri,rating,userRatingCount",
        }, timeout=30)
    r.raise_for_status()
    return r.json()

if __name__ == "__main__":
    queries = [f"plumber in {s} NSW" for s in ["Parramatta", "Blacktown", "Penrith"]]
    seen = set()
    for q in queries:
        seen.update(search_ids(q))
    with open("leads.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["place_id", "source_query"])
        for pid in seen:
            w.writerow([pid, "plumber"])