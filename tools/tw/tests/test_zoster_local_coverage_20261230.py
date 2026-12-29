"""核對帶狀疱疹疫苗地方補助與中央接種建議的界線。"""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = "2bae5f64d18cd38334708f6541c763f2c332c6ab"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class ZosterLocalCoverageTests(unittest.TestCase):
    def test_local_eligibility_and_source_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        item = next(x for x in runtime["items"] if x["id"] == "TW-01-021")
        sources = {s["id"]: s for s in runtime["sources"]}
        review_path = ROOT / "localization/reviews/TW-01-021.json"
        review = json.loads(review_path.read_bytes())
        record = next(x for x in read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
                      if x["id"] == item["id"] and x["reviewed_at"] == "2026-12-30")
        manifest = next(x for x in read("localization/manifest.json")["entries"] if x["id"] == item["id"])
        raw = (ROOT / item["target_path"]).read_bytes()
        self.assertEqual(raw.decode(), item["body"])
        self.assertEqual(sha(raw), review["target_sha256"])
        self.assertEqual(sha(review_path.read_bytes()), record["review_sha256"])
        self.assertEqual(sha((ROOT / review["source_bundle_path"]).read_bytes()), review["source_bundle_sha256"])
        self.assertEqual(item["source_ids"], manifest["sources"])
        self.assertEqual(item["source_ids"], review["source_ids"])
        self.assertEqual({sources[s]["url"] for s in item["source_ids"]},
                         {c["url"] for c in review["source_checks"]})
        for sid in item["source_ids"]:
            self.assertIn(sources[sid]["url"], item["body"])
        old = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"], cwd=ROOT))
        before = next(x for x in old["items"] if x["id"] == item["id"])
        self.assertEqual(sha(before["body"].encode()), record["before_sha256"])
        self.assertFalse(review["professional_review"]["obtained"])
        for phrase in ("臺北市", "桃園市116年", "2027年12月31日", "自費第一劑",
                       "低收入戶", "中低收入戶", "指定期間", "不能套用到其他縣市",
                       "每千人年7.82例"):
            self.assertIn(phrase, item["body"])
