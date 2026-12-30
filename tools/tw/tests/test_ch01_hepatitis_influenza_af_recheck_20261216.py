"""肝炎、流感與心房顫動的再審來源、歷史及讀者安全契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from review_contract import validate_runtime
from retroactive_audit import validate_recheck_history
from reader_copy_test_support import snapshot_before_later_review

BASE = "ffd4945c7bddecc61f71be3be2f847d23aa56f87"
REGISTER = "localization/retroactive-review-register-20261019.json"
STAGE = "localization/ch01-hepatitis-influenza-af-recheck-20261216.json"
IDS = {"TW-01-014", "TW-01-020", "TW-01-023", "TW-01-044"}


def read(path):
    return json.loads((ROOT / path).read_text())


def prior(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class PreventionFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {x["id"]: x for x in runtime["items"]}
        cls.sources = {x["id"]: x for x in runtime["sources"]}
        cls.stage = read(STAGE)

    def test_history_and_sources(self):
        previous = json.loads(prior(REGISTER))["substantive_rechecks"]
        history = read(REGISTER)["substantive_rechecks"]
        self.assertEqual(history[:len(previous)], previous)
        self.assertEqual({r["id"] for r in self.stage["items"]}, IDS)
        self.assertEqual(sha((ROOT / self.stage["source_bundle_path"]).read_bytes()),
                         self.stage["source_bundle_sha256"])
        for row in self.stage["items"]:
            with self.subTest(id=row["id"]):
                item = self.items[row["id"]]
                self.assertIn(row, history)
                self.assertEqual(sha(prior(item["target_path"])), row["before_sha256"])
                self.assertEqual(sha(prior(row["review_path"])), row["prior_review_sha256"])
                if row["id"] == "TW-01-020":
                    item = snapshot_before_later_review(self, row["id"], "2026-12-16")["item"]
                self.assertEqual(sha(item["body"].encode()), row["after_sha256"])
                self.assertFalse(row["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                if row["id"] != "TW-01-020":
                    validate_recheck_history(ROOT, row, item)

    def test_reader_safety_and_scope(self):
        required = {
            "TW-01-014": ("823萬", "2025年8月1日", "抗體陰性"),
            "TW-01-020": ("2027年1月5日", "尚未接種本季", "88,122", "無須等待快篩"),
            "TW-01-023": ("就醫年減出生年介於45至75", "除菌", "至少4週"),
            "TW-01-044": ("32,817", "112.38", "2000年世界標準人口", "直接119"),
        }
        for key, phrases in required.items():
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    body = (snapshot_before_later_review(self, key, "2026-12-16")["item"]["body"]
                            if key == "TW-01-020" else self.items[key]["body"])
                    self.assertIn(phrase, body)


if __name__ == "__main__":
    unittest.main()
