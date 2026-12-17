"""血脂用藥與運動急症分流的來源、歷史及閱讀契約。"""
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

BASE = "94d0c7d5278798b07c09fffc4e655d1c0ce8301b"
STAGE = "localization/ch02-lipid-exercise-safety-20261217.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
IDS = {"TW-02-012", "TW-02-014", "TW-02-015", "TW-02-016"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def previous(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class LipidExerciseSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime()
        cls.items = {i["id"]: i for i in runtime["items"]}
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.stage = read(STAGE)
        cls.register = read(REGISTER)

    def test_history_and_sources(self):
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
                audit.validate_recheck_history(ROOT, row, item)

    def test_reader_safety_and_effective_date(self):
        lipid = self.items["TW-02-012"]["body"]
        for phrase in ("茶色尿", "立即就醫", "最後一次服藥時間", "2026年10月29日",
                       "12月1日生效", "6至8週", "3個月", "不是所有同年齡"):
            self.assertIn(phrase, lipid)
        for key in IDS - {"TW-02-012"}:
            with self.subTest(id=key):
                body = self.items[key]["body"]
                for phrase in ("胸口壓迫", "打119", "不要自行開車或騎車"):
                    self.assertIn(phrase, body)


if __name__ == "__main__":
    unittest.main()
