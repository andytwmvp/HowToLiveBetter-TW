"""睡眠與更年期內容的研究範圍、警訊及版本契約。"""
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

BASE = "d51ed38fd4f3fae3551455473f46532efdcad6db"
STAGE = "localization/ch02-sleep-menopause-20261217.json"
REGISTER = "localization/retroactive-review-register-20261019.json"
IDS = {"TW-02-037", "TW-02-038", "TW-02-043"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def previous(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def sha(data):
    return hashlib.sha256(data).hexdigest()


class SleepMenopauseTests(unittest.TestCase):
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

    def test_study_boundaries_and_actions(self):
        nap = self.items["TW-02-037"]["body"]
        for phrase in ("51.2%", "0.56", "0.81", "研討會摘要", "睡醒", "家醫科"):
            self.assertIn(phrase, nap)
        sleep = self.items["TW-02-038"]["body"]
        for phrase in ("73,993", "50.45%", "至少9小時", "10.99%", "不能代表全台"):
            self.assertIn(phrase, sleep)
        mht = self.items["TW-02-043"]["body"]
        for phrase in ("打119", "不要自行開車", "停經後出血", "局部治療", "全身性治療"):
            self.assertIn(phrase, mht)


if __name__ == "__main__":
    unittest.main()
