"""核對就業保險新制與四篇文章的版本、來源及適用日期。"""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from reader_copy_test_support import snapshot_before_later_review

IDS = ("TW-07-018", "TW-19-019", "TW-19-021", "TW-29-003")
BASE = "3ebc7ac947698370f431628c558d173694583ae9"


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class EmploymentInsuranceCoverageTests(unittest.TestCase):
    def test_review_and_source_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {row["id"]: row for row in runtime["items"]}
        sources = {row["id"]: row for row in runtime["sources"]}
        manifest = {row["id"]: row for row in read("localization/manifest.json")["entries"]}
        register = read("localization/retroactive-review-register-20261019.json")
        old_runtime = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"], cwd=ROOT
        ))
        old_items = {row["id"]: row for row in old_runtime["items"]}
        for ident in IDS:
            with self.subTest(id=ident):
                item = items[ident]
                review_path = ROOT / f"localization/reviews/{ident}.json"
                record = next(row for row in register["substantive_rechecks"]
                              if row["id"] == ident and row["reviewed_at"] == "2026-12-30")
                if item["reviewed_at"] == "2026-12-30":
                    review = json.loads(review_path.read_bytes())
                    body = (ROOT / item["target_path"]).read_bytes()
                    entry = manifest[ident]
                    self.assertEqual(digest(review_path.read_bytes()), record["review_sha256"])
                else:
                    snapshot = snapshot_before_later_review(self, ident, "2026-12-30")
                    item, review, entry = snapshot["item"], snapshot["review"], snapshot["manifest"]
                    body = item["body"].encode()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest(body), review["target_sha256"])
                self.assertEqual(digest(body), record["after_sha256"])
                self.assertEqual(digest(old_items[ident]["body"].encode()), record["before_sha256"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertEqual({sources[s]["url"] for s in item["source_ids"]},
                                 {c["url"] for c in review["source_checks"]})
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], item["body"])
                self.assertEqual(review["source_checks"], record["source_checks"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(item["reviewed_at"], "2026-12-30")
                self.assertEqual(item["review_due_at"], "2027-03-30")
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(digest(bundle.read_bytes()), review["source_bundle_sha256"])
                self.assertTrue(any(c["effective_at"] == "2027-01-01"
                                    for c in record["legal_temporal_checks"]))

    def test_distinguishes_eligibility_salary_and_benefit_dates(self):
        rows = {r["id"]: r for r in read("localization/tw-edition/runtime.json")["items"]}
        items = {
            ident: (rows[ident] if rows[ident]["reviewed_at"] == "2026-12-30" else
                    snapshot_before_later_review(self, ident, "2026-12-30")["item"])["body"]
            for ident in IDS
        }
        for ident in IDS:
            self.assertIn("65歲", items[ident])
            self.assertIn("已領", items[ident])
        self.assertIn("50,600元", items["TW-19-021"])
        self.assertIn("45,800元", items["TW-19-021"])
        self.assertIn("如高於45,800元", items["TW-19-021"])
        for phrase in ("2026年底", "2027年1月1日", "50%", "60%", "14日", "7日", "3個月"):
            self.assertIn(phrase, items["TW-29-003"])
