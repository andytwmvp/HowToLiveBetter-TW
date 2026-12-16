"""幼童乘車、住宅防墜、破傷風與火災避難的再審契約。"""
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

BASE = "b416141342587e5b5d0a4f361ece206b81b83529"
REGISTER = "localization/retroactive-review-register-20261019.json"
STAGE = "localization/ch01-child-home-safety-recheck-20261216.json"
IDS = {"TW-01-010", "TW-01-011", "TW-01-015", "TW-01-026"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def prior(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class ChildHomeSafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.stage = read(STAGE)

    def test_history_and_source_edges(self):
        before = json.loads(prior(REGISTER))["substantive_rechecks"]
        history = read(REGISTER)["substantive_rechecks"]
        self.assertEqual(history[:len(before)], before)
        self.assertEqual({r["id"] for r in self.stage["items"]}, IDS)
        for row in self.stage["items"]:
            with self.subTest(id=row["id"]):
                item = self.items[row["id"]]
                self.assertIn(row, history)
                self.assertEqual(sha(prior(item["target_path"])), row["before_sha256"])
                self.assertEqual(sha(prior(row["review_path"])), row["prior_review_sha256"])
                self.assertEqual(sha(item["body"].encode()), row["after_sha256"])
                self.assertFalse(row["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                audit.validate_recheck_history(ROOT, row, item)

    def test_source_bundle_and_retired_snapshot(self):
        self.assertEqual(sha((ROOT / self.stage["source_bundle_path"]).read_bytes()),
                         self.stage["source_bundle_sha256"])
        old = {s["id"]: s for s in json.loads(prior("localization/tw-edition/runtime.json"))["sources"]}
        for row in self.stage["items"]:
            for source in row["retired_sources"]:
                key = source["id"]
                self.assertEqual(self.sources[key], old[key])
                self.assertEqual(sha(json.dumps(old[key], ensure_ascii=False, sort_keys=True).encode()),
                                 source["prior_source_sha256"])

    def test_safety_and_statistical_boundaries(self):
        for key, phrases in {
            "TW-01-010": ("2歲以下兒童", "超過2歲至4歲以下", "美國兒科學會", "安全建議"),
            "TW-01-011": ("65歲以上長者", "回復原狀", "不妨礙逃生"),
            "TW-01-015": ("2025年全年3例", "2026年當年累計5例", "2026-11-20", "沒有傷口暴露人次分母"),
            "TW-01-026": ("25,895次", "沒有家戶", "安全可通行的路線", "撥119告知所在位置"),
        }.items():
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, self.items[key]["body"])
