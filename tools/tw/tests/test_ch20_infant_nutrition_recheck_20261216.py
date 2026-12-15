"""嬰幼兒營養再審的正文、來源與歷史契約。"""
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

BASE = "019d90089129b8cd20df78c7377c898966434961"
DATE = "2026-12-16"
IDS = {"TW-20-007", "TW-20-012", "TW-20-014", "TW-20-016"}
REGISTER = "localization/retroactive-review-register-20261019.json"
BATCH = "localization/ch20-infant-nutrition-recheck-20261216.json"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def prior(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def digest(data):
    return hashlib.sha256(data).hexdigest()


class InfantNutritionRecheckTests(unittest.TestCase):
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

    def test_clinical_boundaries_and_statistics(self):
        bodies = {k: self.items[k]["body"] for k in IDS}
        for text in ("皮下注射不可行", "口服方案需多次", "嚴重過敏"):
            self.assertIn(text, bodies["TW-20-007"])
        for text in ("119", "沒有皮膚紅疹", "13.7%", "1.9%", "不是台灣嬰兒"):
            self.assertIn(text, bodies["TW-20-012"])
        for text in ("媽媽沒有明顯不舒服", "119", "不等同嬰兒配方奶"):
            self.assertIn(text, bodies["TW-20-014"])
        for text in ("Chen 等", "2,804", "212 名", "兩種門檻不可混為一談"):
            self.assertIn(text, bodies["TW-20-016"])

    def test_retired_sources_preserved_and_replacements_registered(self):
        original = json.loads(prior("localization/tw-edition/runtime.json"))
        old_sources = {s["id"]: s for s in original["sources"]}
        self.assertEqual(self.runtime["sources"][:len(original["sources"])], original["sources"])
        for row in self.batch["items"]:
            for retired in row["retired_sources"]:
                source = old_sources[retired["id"]]
                self.assertEqual(self.sources[retired["id"]], source)
                self.assertEqual(digest(json.dumps(source, ensure_ascii=False, sort_keys=True).encode()),
                                 retired["prior_source_sha256"])
                self.assertTrue(set(retired["replacement_ids"]).issubset(row["source_ids"]))

    def test_bundle_integrity(self):
        self.assertEqual({r["id"] for r in self.batch["items"]}, IDS)
        self.assertEqual(digest((ROOT / self.batch["source_bundle_path"]).read_bytes()),
                         self.batch["source_bundle_sha256"])
        for row in self.batch["items"]:
            self.assertIn(row, self.history)
