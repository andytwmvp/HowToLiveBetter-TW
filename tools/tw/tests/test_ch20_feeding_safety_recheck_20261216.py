"""嬰兒餵養、用品及沐浴安全的再審歷史與讀者契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from review_contract import validate_runtime

BASE = "49797aabdac60ba30f28bb8a3507727f75753d82"
REGISTER = "localization/retroactive-review-register-20261019.json"
STAGE = "localization/ch20-feeding-safety-recheck-20261216.json"
IDS = {"TW-20-004", "TW-20-011", "TW-20-015", "TW-20-017"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def prior(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class FeedingSafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.history = read(REGISTER)["substantive_rechecks"]
        cls.before = json.loads(prior(REGISTER))["substantive_rechecks"]
        cls.stage = read(STAGE)

    def test_history_and_review_edges(self):
        self.assertEqual(self.history[:len(self.before)], self.before)
        rows = self.stage["items"]
        self.assertEqual({r["id"] for r in rows}, IDS)
        for row in rows:
            with self.subTest(id=row["id"]):
                item = self.items[row["id"]]
                self.assertIn(row, self.history)
                self.assertEqual(sha(prior(item["target_path"])), row["before_sha256"])
                self.assertEqual(sha(prior(row["review_path"])), row["prior_review_sha256"])
                self.assertEqual(sha(item["body"].encode()), row["after_sha256"])
                self.assertFalse(row["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                audit.validate_recheck_history(ROOT, row, item)

    def test_safety_boundaries(self):
        for key, phrases in {
            "TW-20-004": ("119", "濕尿布減少", "不要自行稀釋"),
            "TW-20-011": ("碰撞史不明", "查不到召回紀錄"),
            "TW-20-015": ("法律全面禁用", "2025-01-17", "依產品說明固定"),
            "TW-20-017": ("37至38度", "40度", "支撐頭頸"),
        }.items():
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, self.items[key]["body"])

    def test_source_bundle_and_retired_records(self):
        self.assertEqual(sha((ROOT / self.stage["source_bundle_path"]).read_bytes()),
                         self.stage["source_bundle_sha256"])
        old = {s["id"]: s for s in json.loads(prior("localization/tw-edition/runtime.json"))["sources"]}
        for row in self.stage["items"]:
            for source in row["retired_sources"]:
                key = source["id"]
                self.assertEqual(self.sources[key], old[key])
                self.assertEqual(sha(json.dumps(old[key], ensure_ascii=False, sort_keys=True).encode()),
                                 source["prior_source_sha256"])
