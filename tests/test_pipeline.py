import io
import math
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
from build import build, checked_archive, ROOT, NAME, SHA

HEADER = "ride_id,started_at,ended_at,start_station_id,end_station_id,start_station_name,end_station_name"
FIXTURE = [
    "same,2025-01-02 08:59:00,2025-01-02 09:01:00,A,A,Alpha,Alpha",
    "same,2025-01-02 08:59:00,2025-01-02 09:01:00,A,A,Alpha,Alpha",
    "partial,2025-01-02 09:59:00,2025-01-02 10:05:00,,A,,Alpha",
    "invalid,2025-01-02 09:59:00,2025-01-02 09:20:00,A,A,Alpha,Alpha",
    "test-only,2025-01-25 08:00:00,2025-01-25 08:10:00,X,X,Late,Late",
    "boundary,2025-01-01 23:59:00,2025-01-02 00:03:00,A,A,Alpha,Alpha",
]

class Pipeline(unittest.TestCase):
    def test_fixture(self):
        buf = io.BytesIO()
        with ZipFile(buf,"w") as z:
            z.writestr(NAME,"\n".join([HEADER,*FIXTURE]))
        out = build(buf.getvalue())
        self.assertEqual(out["ingestion"],{"source_rows":6, "accepted_rows":4, "duplicate_rows":1, "invalid_rows":1, "missing_station_endpoints":1})
        self.assertEqual([s["id"] for s in out["stations"]], ["A"])
        grid = {h:(a,d,n) for h,a,d,n in out["stations"][0]["data"]}
        self.assertEqual(grid["2025-01-02 00:00:00"], (1, 0, 1))
        self.assertEqual(grid["2025-01-02 08:00:00"], (0, 1, -1))
        self.assertEqual(grid["2025-01-02 09:00:00"], (1, 0, 1))
        self.assertEqual(grid["2025-01-02 10:00:00"], (1, 0, 1))
        self.assertEqual(grid["2025-01-02 11:00:00"], (0, 0, 0))
        self.assertEqual(out["test"]["station_hours"],216)

    def test_reject_wrong_hash(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t)/"archive.zip"
            p.write_bytes(b"not source")
            with self.assertRaisesRegex(ValueError,"hash mismatch"):
                checked_archive(p)

    def test_pinned_real_replay(self):
        p = ROOT/"data/jc-202501.zip"
        if not p.exists(): self.skipTest("Download the verified archive to run source-backed check.")
        out=build(checked_archive(p))
        self.assertEqual(out["source"]["sha256"],SHA)
        self.assertEqual(out["ingestion"]["source_rows"],50611)
        self.assertEqual(out["test"]["station_hours"],2592)
        self.assertEqual(out["test"]["nonzero_net_hours"],1706)
        self.assertEqual(len({s["id"] for s in out["stations"]}),12)
        self.assertTrue(all(len(s["data"])==720 for s in out["stations"]))
        self.assertTrue(all(n==a-d for s in out["stations"] for _,a,d,n in s["data"]))
        absolute = []
        for station in out["stations"]:
            by_hour = {row[0]:row[3] for row in station["data"]}
            from datetime import datetime,timedelta
            for hour,_,_,net in station["data"]:
                if hour >= "2025-01-23":
                    historical = (datetime.fromisoformat(hour)-timedelta(days=7)).isoformat(sep=" ")
                    absolute.append(abs(net-by_hour[historical]))
        self.assertTrue(math.isclose(sum(absolute)/len(absolute),out["test"]["metrics"]["previous_week"]["mae"],abs_tol=5e-7))
