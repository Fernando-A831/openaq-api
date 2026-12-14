"""Send bad input to every v3 endpoint and count which ones crash (500).

Run from the openaq-api repo with its venv:
    DOTENV=local python capstone/count_500s.py [out.csv]

The database is stubbed out: if a request gets far enough to query the DB,
it is recorded as "passed validation" (that means the bad input was not
rejected, which is its own kind of finding).
"""

import csv
import sys
import traceback
from collections import Counter

from fastapi.testclient import TestClient

import openaq_api.db as dbmod
from openaq_api.main import app


class ReachedDB(Exception):
    pass


async def _no_db(self, *a, **k):
    raise ReachedDB()


dbmod.DB.pool = _no_db

client = TestClient(app, raise_server_exceptions=True)

# bad values to try for each kind of parameter
BAD_BY_NAME = {
    "bbox": ["10,10,0,0", "-200,0,0,10", "1,2,3", "a,b,c,d", "1,2,3,4,5", "1,2,3,4abc"],
    "coordinates": ["95,10", "foo", "1,1,1"],
    "radius": ["-5", "999999999", "abc"],
    "limit": ["0", "-1", "abc", "100000"],
    "page": ["0", "-1", "abc"],
    "sort_order": ["sideways"],
    "order_by": ["nope"],
    "iso": ["123", "toolongcode"],
    "datetime_from": ["xyz", "2024-13-45"],
    "datetime_to": ["xyz", "2024-13-45"],
    "date_from": ["xyz", "2024-13-45"],
    "date_to": ["xyz", "2024-13-45"],
    "datetime_min": ["xyz"],
    "periodName": ["weekly"],
    "monitor": ["maybe"],
    "mobile": ["maybe"],
}
COMBOS = [
    ("countries_id=1&iso=US", {"countries_id", "iso"}),
    ("bbox=0,0,1,1&coordinates=1,1&radius=100", {"bbox", "coordinates", "radius"}),
    ("radius=100", {"radius", "coordinates"}),
    ("datetime_from=2024-02-01&datetime_to=2024-01-01", {"datetime_from", "datetime_to"}),
    ("date_from=2024-02-01&date_to=2024-01-01", {"date_from", "date_to"}),
]
BAD_INT = ["abc", "0", "-1", "99999999999"]
BAD_INT_LIST = ["1,abc", "0", "99999999999"]
BAD_PATH_INT = ["abc", "0", "99999999999"]


def bad_values(param):
    name = param["name"]
    if name in BAD_BY_NAME:
        return BAD_BY_NAME[name]
    schema = param.get("schema", {})
    types = [schema.get("type")] + [s.get("type") for s in schema.get("anyOf", [])]
    items = [schema.get("items", {}).get("type")] + [
        s.get("items", {}).get("type") for s in schema.get("anyOf", [])
    ]
    if "array" in types and "integer" in items:
        return BAD_INT_LIST
    if "integer" in types:
        return BAD_INT
    return []


def fill_path(path, params):
    for p in params:
        if p["in"] == "path":
            path = path.replace("{" + p["name"] + "}", "1")
    return path


def probe(url):
    try:
        r = client.get(url)
        body_is_json_object = False
        try:
            body_is_json_object = isinstance(r.json(), dict)
        except Exception:
            pass
        return str(r.status_code), "" if body_is_json_object or r.status_code < 400 else "body not a JSON object"
    except ReachedDB:
        return "passed validation", ""
    except Exception as e:
        tb = traceback.extract_tb(e.__traceback__)[-1]
        return "500", f"{type(e).__name__}: {str(e)[:80]} @ {tb.filename.split('site-packages')[-1]}:{tb.lineno}"


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "count_500s.csv"
    spec = app.openapi()
    rows = []
    for path, ops in spec["paths"].items():
        if not path.startswith("/v3") or "get" not in ops:
            continue
        params = ops["get"].get("parameters", [])
        base = fill_path(path, params)
        for p in params:
            for v in bad_values(p):
                if p["in"] == "path":
                    url = path.replace("{" + p["name"] + "}", v)
                    url = fill_path(url, params)
                else:
                    url = f"{base}?{p['name']}={v}"
                status, note = probe(url)
                rows.append([path, p["name"], v, status, note])

        # combinations of params that are each valid but conflict
        names = {p["name"] for p in params}
        for combo, needs in COMBOS:
            if needs <= names:
                url = f"{base}?{combo}"
                status, note = probe(url)
                rows.append([path, "+".join(sorted(needs)), combo, status, note])

    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["endpoint", "param", "bad_value", "result", "note"])
        w.writerows(rows)

    counts = Counter(r[3] for r in rows)
    endpoints = {r[0] for r in rows}
    crash_endpoints = {r[0] for r in rows if r[3] == "500"}
    print(f"{len(rows)} bad requests across {len(endpoints)} v3 endpoints")
    for k, n in counts.most_common():
        print(f"  {k}: {n}")
    print(f"endpoints with at least one 500: {len(crash_endpoints)}")
    print("distinct crash causes:")
    for note, n in Counter(r[4] for r in rows if r[3] == "500").most_common():
        print(f"  {n:4d}  {note}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
