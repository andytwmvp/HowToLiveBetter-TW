"""核對幼兒流感疫苗劑次、校園接種與監測資料的適用範圍。"""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = "1c35bdcf2db72dedea69ee049781e14743a9fd2b"


def read(path):
    return json.loads((ROOT / path).read_bytes())


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class FluChildDoseTests(unittest.TestCase):
    def test_review_sources_and_prior_version(self):
        runtime = read("localization/tw-edition/runtime.json")
        item = next(i for i in runtime["items"] if i["id"] == "TW-01-020")
        sources = {s["id"]: s for s in runtime["sources"]}
        manifest = next(e for e in read("localization/manifest.json")["entries"] if e["id"] == item["id"])
        review_path = "localization/reviews/TW-01-020.json"
        review = read(review_path)
        record = next(r for r in read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
                      if r["id"] == item["id"] and r["reviewed_at"] == "2026-12-30")
        body = (ROOT / item["target_path"]).read_bytes()
        prior = subprocess.check_output(["git", "show", f"{BASE}:{item['target_path']}"], cwd=ROOT)
        self.assertEqual(body.decode(), item["body"])
        self.assertEqual(sha(prior), record["before_sha256"])
        self.assertEqual(sha(body), record["after_sha256"])
        self.assertEqual(sha(body), review["target_sha256"])
        self.assertEqual(sha((ROOT / review_path).read_bytes()), record["review_sha256"])
        self.assertEqual(sha((ROOT / review["source_bundle_path"]).read_bytes()), review["source_bundle_sha256"])
        self.assertEqual(manifest["sources"], item["source_ids"])
        self.assertEqual(review["source_ids"], item["source_ids"])
        self.assertEqual({sources[s]["url"] for s in item["source_ids"]}, {c["url"] for c in review["source_checks"]})
        self.assertFalse(review["professional_review"]["obtained"])

    def test_age_history_school_and_monitoring_boundaries(self):
        item = next(i for i in read("localization/tw-edition/runtime.json")["items"] if i["id"] == "TW-01-020")
        for phrase in ("未滿3歲", "零或一劑", "季前已累計兩劑", "3歲至未滿9歲", "至少4週",
                       "學校集中接種提供一劑公費", "自費接種", "88,263人次", "1,125例", "281例",
                       "不能換算成個人感染機率", "2027年1月5日"):
            self.assertIn(phrase, item["body"])
