"""Pinned January bike-share build. Standard library only; no original ride data in site."""
import argparse
from collections import Counter
import csv
from datetime import datetime
from hashlib import sha256
import io
import json
from pathlib import Path
import sqlite3
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
NAME = "JC-202501-citibike-tripdata.csv"
URL = f"https://s3.amazonaws.com/tripdata/{NAME}.zip"
SHA = "85c2011b564d7b76653f464380ac1d61a93cd6e2abe1a46d103b58c447bb0ed4"
DEV_START, TEST_START, END = "2025-01-16", "2025-01-23", "2025-02-01"
MODELS = {"zero": 0, "previous_day": 24, "previous_week": 168}


def checked_archive(path, fetch=False):
    if fetch and not path.exists():
        with urlopen(URL, timeout=35) as response:
            raw = response.read(3_000_000)
        if sha256(raw).hexdigest() != SHA:
            raise ValueError("Source archive hash mismatch")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != SHA:
        raise ValueError("Source archive hash mismatch")
    return raw


def build(raw):
    counts = Counter()
    names = {}
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE rides(ride_id TEXT PRIMARY KEY, started_at TEXT, ended_at TEXT, start_station TEXT, end_station TEXT)")
    with ZipFile(io.BytesIO(raw)) as zipf, zipf.open(NAME) as infile:
        reader = csv.DictReader(io.TextIOWrapper(infile, encoding="utf-8-sig", newline=""))
        required = {"ride_id","started_at","ended_at","start_station_id","end_station_id","start_station_name","end_station_name"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Unexpected trip schema")
        for row in reader:
            counts["source_rows"] += 1
            ride, started, ended = (row[key].strip() for key in ("ride_id","started_at","ended_at"))
            try:
                if not ride or datetime.fromisoformat(ended) <= datetime.fromisoformat(started):
                    raise ValueError()
            except ValueError:
                counts["invalid_rows"] += 1
                continue
            start, end = (row[key].strip() for key in ("start_station_id","end_station_id"))
            cur = db.execute("INSERT OR IGNORE INTO rides VALUES(?,?,?,?,?)",(ride,started,ended,start,end))
            if cur.rowcount != 1:
                counts["duplicate_rows"] += 1
                continue
            counts["accepted_rows"] += 1
            counts["missing_station_endpoints"] += int(not start) + int(not end)
            for station, column, event in ((start,"start_station_name",started),(end,"end_station_name",ended)):
                name = row[column].strip()
                if station and name and "2025-01-02" <= event < DEV_START:
                    names.setdefault(station, Counter())[name] += 1
    db.executescript((ROOT / "station_hours.sql").read_text())
    selected = db.execute("SELECT station,training_events FROM selected ORDER BY training_events DESC,station").fetchall()
    stations = []
    for station, training_events in selected:
        labels = names.get(station, {})
        label = min(labels, key=lambda key: (-labels[key], key)) if labels else station
        data = db.execute("SELECT hour,arrivals,departures,net FROM station_hours WHERE station=? ORDER BY hour",(station,)).fetchall()
        if len(data) != 720:
            raise ValueError("Unexpected station-hour coverage")
        stations.append({"name":label, "id":station, "training_events":training_events, "data":data})
    config = {"archive":URL,"sha256":SHA,"dev_start":DEV_START,"test_start":TEST_START,"end":END}
    return {"source":config,"ingestion":dict(counts),"stations":stations,
            "dev":evaluate(stations,DEV_START,TEST_START),"test":evaluate(stations,TEST_START,END)}


def evaluate(stations, first, last):
    rows = []
    hours = set()
    for station in stations:
        data = station["data"]
        for i,(hour,_,_,actual) in enumerate(data):
            if first <= hour < last:
                if i < 168:
                    raise ValueError("Evaluation starts before complete history")
                hours.add(hour)
                rows.append([actual]+[data[i-lag][3] if lag else 0 for lag in MODELS.values()])
    metrics = {}
    for j,model in enumerate(MODELS,1):
        errors = [abs(row[0]-row[j]) for row in rows]
        metrics[model] = {"mae": round(sum(errors)/len(errors), 6),
                          "bias": round(sum(row[j]-row[0] for row in rows)/len(rows),6),
                          "active_hour_mae": round(sum(e for e,row in zip(errors,rows) if row[0]!=0)/max(1,sum(row[0]!=0 for row in rows)),6)}
    return {"station_hours":len(rows),"hours":len(hours),"nonzero_net_hours":sum(row[0]!=0 for row in rows),"metrics":metrics}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch",action="store_true",help="Get the verified local-only archive from the operator")
    ap.add_argument("--archive",type=Path,default=ROOT / "data/jc-202501.zip")
    args = ap.parse_args()
    payload = build(checked_archive(args.archive,args.fetch))
    encoded = json.dumps(payload, separators=(",",":"),sort_keys=True,ensure_ascii=True).replace("<","\\u003c")
    text = (ROOT / "dashboard.html").read_text().replace("%%BIKESHIFT_DATA%%",encoded)
    (ROOT / "site/index.html").write_text(text)
    print(json.dumps({k:payload[k] for k in ("ingestion","dev","test")},indent=2))


if __name__ == "__main__":
    main()
