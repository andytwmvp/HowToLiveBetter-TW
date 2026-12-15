"""嬰幼兒安全再審的正文、來源與歷史契約。"""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit
from review_contract import validate_runtime

BASE = "8b6c7a585b54e5af3f20743bb10cb5e0678e10a9"
DATE = "2026-12-15"
IDS = {"TW-20-001", "TW-20-002", "TW-20-003", "TW-20-006", "TW-20-013"}
REGISTER = "localization/retroactive-review-register-20261019.json"
BATCH = "localization/ch20-infant-safety-recheck-20261215.json"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def prior(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class InfantSafetyRecheckTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = validate_runtime()
        cls.items = {r["id"]: r for r in cls.runtime["items"]}
        cls.sources = {r["id"]: r for r in cls.runtime["sources"]}
        cls.manifest = {r["id"]: r for r in read("localization/manifest.json")["entries"]}
        cls.history = read(REGISTER)["substantive_rechecks"]
        cls.old_history = json.loads(prior(REGISTER))["substantive_rechecks"]
        cls.batch = read(BATCH)

    def test_review_edges_and_sources(self):
        self.assertEqual(self.history[:len(self.old_history)], self.old_history)
        rows = [r for r in self.history[len(self.old_history):]
                if r["id"] in IDS and r["reviewed_at"] == DATE]
        self.assertEqual({r["id"] for r in rows}, IDS)
        for row in rows:
            with self.subTest(id=row["id"]):
                key = row["id"]
                item = self.items[key]
                review_path = f"localization/reviews/{key}.json"
                review = read(review_path)
                body = (ROOT / item["target_path"]).read_bytes()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest(body), row["after_sha256"])
                self.assertEqual(digest(body), review["target_sha256"])
                self.assertEqual(digest(prior(item["target_path"])), row["before_sha256"])
                self.assertEqual(digest(prior(review_path)), row["prior_review_sha256"])
                self.assertEqual(digest((ROOT / review_path).read_bytes()), row["review_sha256"])
                self.assertEqual(self.manifest[key]["sources"], item["source_ids"])
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {self.sources[s]["url"] for s in item["source_ids"]})
                self.assertEqual(item["reviewed_at"], DATE)
                self.assertFalse(row["professional_review"]["obtained"])
                retroactive_audit.validate_recheck_history(ROOT, row, item)

    def test_safety_and_effective_dates(self):
        bodies = {k: self.items[k]["body"] for k in IDS}
        for text in ("自行", "翻回仰躺", "停止包巾"):
            self.assertIn(text, bodies["TW-20-001"])
        for text in ("滿12個月", "表面抗體", "600公克"):
            self.assertIn(text, bodies["TW-20-002"])
        for text in ("2027年1月1日", "2026年6月1日", "8個月", "腸套疊", "不能追溯退費"):
            self.assertIn(text, bodies["TW-20-003"])
        self.assertIn("不必等到多種症狀", bodies["TW-20-006"])
        self.assertIn("不易叫醒", bodies["TW-20-013"])
        self.assertIn("119", bodies["TW-20-013"])

    def test_bundle_integrity(self):
        self.assertEqual({r["id"] for r in self.batch["items"]}, IDS)
        self.assertEqual(digest((ROOT / self.batch["source_bundle_path"]).read_bytes()),
                         self.batch["source_bundle_sha256"])
        for row in self.batch["items"]:
            self.assertIn(row, self.history)
