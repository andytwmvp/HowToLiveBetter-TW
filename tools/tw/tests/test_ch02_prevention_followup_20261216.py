"""核對第2章預防保健再審的來源、歷史與讀者安全界線。"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime

BASE = "355f2425ef139c092d012cdd2976a3f4e9fac8b3"
STAGE = "localization/ch02-prevention-followup-20261216.json"
IDS = {"TW-02-008", "TW-02-009", "TW-02-019", "TW-02-045"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def previous(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class PreventionFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.stage = read(STAGE)
        cls.register = read("localization/retroactive-review-register-20261019.json")

    def test_review_edges_and_source_bundle(self):
        stage = self.stage
        self.assertEqual({row["id"] for row in stage["items"]}, IDS)
        bundle = (ROOT / stage["source_bundle_path"]).read_bytes()
        self.assertEqual(sha(bundle), stage["source_bundle_sha256"])
        self.assertEqual({s[0] for s in json.loads(bundle)["sources"]}, set(stage["new_source_ids"]))
        before = json.loads(previous("localization/retroactive-review-register-20261019.json"))["substantive_rechecks"]
        self.assertEqual(self.register["substantive_rechecks"][:len(before)], before)
        for row in stage["items"]:
            with self.subTest(id=row["id"]):
                item = self.items[row["id"]]
                self.assertIn(row, self.register["substantive_rechecks"])
                self.assertEqual(sha(previous(item["target_path"])), row["before_sha256"])
                self.assertEqual(sha(previous(row["review_path"])), row["prior_review_sha256"])
                self.assertEqual(sha(item["body"].encode()), row["after_sha256"])
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertFalse(row["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                for retired in row["retired_sources"]:
                    old = self.sources[retired["id"]]
                    self.assertEqual(sha(json.dumps(old, ensure_ascii=False, sort_keys=True).encode()),
                                     retired["prior_source_sha256"])
                audit.validate_recheck_history(ROOT, row, item)

    def test_reader_safety_boundaries(self):
        phrases = {
            "TW-02-008": ("疑似癌前病變", "口腔顎面外科", "不是檳榔可歸因病例數"),
            "TW-02-009": ("有條件建議", "孕婦及兒童", "每千人年3.35及3.30件", "不能據此保證高風險者安全"),
            "TW-02-019": ("立即撥119", "加權估計的飲酒盛行率為24.4%", "115年度方案"),
            "TW-02-045": ("至少8小時未攝取熱量", "產後4至12週", "並非糖尿病前期"),
        }
        for key, values in phrases.items():
            for value in values:
                with self.subTest(id=key, phrase=value):
                    self.assertIn(value, self.items[key]["body"])


if __name__ == "__main__":
    unittest.main()
