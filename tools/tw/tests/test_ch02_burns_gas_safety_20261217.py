"""燒燙傷與燃氣安全的閱讀順序、來源及歷史契約。"""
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

BASE = "19ffa022919bed13bb6ec7a478fd87189f2de573"
STAGE = "localization/ch02-burns-gas-safety-20261217.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
IDS = {"TW-02-029", "TW-02-030", "TW-02-042"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def previous(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class BurnsGasSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.stage = read(STAGE)

    def test_history_and_sources(self):
        stage = self.stage
        self.assertEqual({r["id"] for r in stage["items"]}, IDS)
        bundle = (ROOT / stage["source_bundle_path"]).read_bytes()
        self.assertEqual(sha(bundle), stage["source_bundle_sha256"])
        self.assertEqual({s[0] for s in json.loads(bundle)["sources"]}, set(stage["new_source_ids"]))
        prior = json.loads(previous(REGISTER))["substantive_rechecks"]
        register = read(REGISTER)["substantive_rechecks"]
        self.assertEqual(register[:len(prior)], prior)
        for row in stage["items"]:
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

    def test_emergency_guidance_precedes_research(self):
        burns = self.items["TW-02-030"]["body"]
        self.assertLess(burns.index("打119"), burns.index("## 研究結果"))
        for phrase in ("不要為了沖水而延誤求援", "不要用冰塊", "不要硬扯", "注意全身保暖"):
            self.assertIn(phrase, burns)
        gas = self.items["TW-02-042"]["body"]
        for phrase in ("不要點火", "安全可行", "再打119", "不要留在現場", "一氧化碳無色無味"):
            self.assertIn(phrase, gas)
        co = self.items["TW-02-029"]["body"]
        for phrase in ("警報器響起", "戶外安全處", "打119", "不要返回"):
            self.assertIn(phrase, co)


if __name__ == "__main__":
    unittest.main()
