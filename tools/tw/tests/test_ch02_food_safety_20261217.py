"""食品保存與疑似中毒分流的來源、歷史與讀者內容契約。"""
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

BASE = "c194fcf542bca5260833af3a8f1dbafd1e6015b4"
STAGE = "localization/ch02-food-safety-20261217.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
IDS = {"TW-02-046", "TW-02-047"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def previous(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class FoodSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.stage = read(STAGE)

    def test_history_and_sources(self):
        self.assertEqual({r["id"] for r in self.stage["items"]}, IDS)
        bundle = (ROOT / self.stage["source_bundle_path"]).read_bytes()
        self.assertEqual(sha(bundle), self.stage["source_bundle_sha256"])
        self.assertEqual({s[0] for s in json.loads(bundle)["sources"]},
                         set(self.stage["new_source_ids"]))
        prior = json.loads(previous(REGISTER))["substantive_rechecks"]
        register = read(REGISTER)["substantive_rechecks"]
        self.assertEqual(register[:len(prior)], prior)
        for row in self.stage["items"]:
            with self.subTest(id=row["id"]):
                item = self.items[row["id"]]
                self.assertIn(row, register)
                self.assertEqual(sha(previous(item["target_path"])), row["before_sha256"])
                self.assertEqual(sha(previous(row["review_path"])), row["prior_review_sha256"])
                self.assertEqual(sha(item["body"].encode()), row["after_sha256"])
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertFalse(row["professional_review"]["obtained"])
                self.assertEqual({c["url"] for c in row["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                audit.validate_recheck_history(ROOT, row, item)

    def test_food_safety_actions_and_boundaries(self):
        mold = self.items["TW-02-046"]["body"]
        for phrase in ("不要試吃", "吐掉", "25件", "38件", "不能代表全臺", "烘焙及沖泡"):
            self.assertIn(phrase, mold)
        poisoning = self.items["TW-02-047"]["body"]
        for phrase in ("不必等其他人", "血便", "撥119", "1,212件", "5,650人",
                       "單人案件", "淡水魚", "交叉", "不要自行服用"):
            self.assertIn(phrase, poisoning)


if __name__ == "__main__":
    unittest.main()
