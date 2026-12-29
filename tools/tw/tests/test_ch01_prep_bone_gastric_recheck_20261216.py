"""PrEP、骨鬆與胃幽門螺旋桿菌再審的歷史、來源及讀者安全契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from review_contract import validate_runtime

BASE = "0f38aeac565533c189afc31deee79e8997e7d5dd"
REGISTER = "localization/retroactive-review-register-20261019.json"
STAGE = "localization/ch01-prep-bone-gastric-recheck-20261216.json"
STAGE_REVISION = "ffd4945c7bddecc61f71be3be2f847d23aa56f87"
IDS = {"TW-01-038", "TW-01-039", "TW-01-040", "TW-01-047"}


def read(path):
    return json.loads((ROOT / path).read_text())


def prior(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class MedicalFollowupTests(unittest.TestCase):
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
        old_sources = {s["id"]: s for s in json.loads(prior("localization/tw-edition/runtime.json"))["sources"]}
        stage_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{STAGE_REVISION}:localization/tw-edition/runtime.json"], cwd=ROOT))
        stage_items = {item["id"]: item for item in stage_runtime["items"]}
        for row in self.stage["items"]:
            with self.subTest(id=row["id"]):
                item = self.items[row["id"]]
                self.assertIn(row, history)
                self.assertEqual(sha(prior(item["target_path"])), row["before_sha256"])
                self.assertEqual(sha(prior(row["review_path"])), row["prior_review_sha256"])
                self.assertEqual(sha(stage_items[row["id"]]["body"].encode()), row["after_sha256"])
                self.assertFalse(row["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {self.sources[s]["url"] for s in stage_items[row["id"]]["source_ids"]})
                for retired in row["retired_sources"]:
                    self.assertEqual(self.sources[retired["id"]], old_sources[retired["id"]])
                stage_review = subprocess.check_output(
                    ["git", "show", f'{STAGE_REVISION}:{row["review_path"]}'], cwd=ROOT)
                self.assertEqual(sha(stage_review), row["review_sha256"])
                self.assertEqual(json.loads(stage_review)["target_sha256"], row["after_sha256"])

    def test_reader_safety_and_scope(self):
        required = {
            "TW-01-038": ("2026-11-20", "2026-11-26", "72小時", "35歲（含）以下", "名額"),
            "TW-01-039": ("65歲以上女性", "70歲以上男性", "篩檢性檢查不在給付範圍", "成骨不全症", "14.1%"),
            "TW-01-040": ("denosumab", "儘速聯絡開藥醫師", "接續治療", "2026-08-01"),
            "TW-01-047": ("立即急診", "撥119", "就醫年減出生年介於45至75", "確認是否除菌成功", "不得另收"),
        }
        for key, phrases in required.items():
            for phrase in phrases:
                with self.subTest(id=key, phrase=phrase):
                    self.assertIn(phrase, self.items[key]["body"])


if __name__ == "__main__":
    unittest.main()
