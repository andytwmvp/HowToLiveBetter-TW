"""戒菸與二手菸再審的歷史、來源及讀者安全契約。"""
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

BASE = "d6f44637a2dace9b3925a2a1ea6c3e1ef6d57b9a"
STAGE = "localization/ch02-smoking-support-20261216.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
IDS = {f"TW-02-{n:03}" for n in range(1, 6)}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def previous(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class SmokingSupportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.stage = read(STAGE)
        cls.register = read(REGISTER)

    def test_append_only_history_and_source_bundle(self):
        stage = self.stage
        self.assertEqual({r["id"] for r in stage["items"]}, IDS)
        bundle = (ROOT / stage["source_bundle_path"]).read_bytes()
        self.assertEqual(sha(bundle), stage["source_bundle_sha256"])
        self.assertEqual({s[0] for s in json.loads(bundle)["sources"]}, set(stage["new_source_ids"]))
        prior = json.loads(previous(REGISTER))["substantive_rechecks"]
        self.assertEqual(self.register["substantive_rechecks"][:len(prior)], prior)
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

    def test_reader_evidence_and_service_boundaries(self):
        phrases = {
            "TW-02-001": ("超額風險", "不能保證個人多活幾年", "12.8%", "不是戒菸成功率"),
            "TW-02-002": ("第20條", "未滿3歲", "35.6%", "不是全台有二手菸的家庭比例", "個案判斷"),
            "TW-02-003": ("第三療程", "90天", "2026年12月1日", "嚴重不良事件"),
            "TW-02-004": ("53/342", "78/355", "22項試驗", "未顯示", "未納入孕婦"),
            "TW-02-005": ("0800-636-363", "掛號費", "第三療程", "行為支持"),
        }
        for key, values in phrases.items():
            for value in values:
                with self.subTest(id=key, phrase=value):
                    self.assertIn(value, self.items[key]["body"])


if __name__ == "__main__":
    unittest.main()
