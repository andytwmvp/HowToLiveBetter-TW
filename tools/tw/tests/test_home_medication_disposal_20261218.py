"""家用剩藥與廢針具的來源、正文及發布契約。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from review_contract import validate_runtime


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class HomeMedicationDisposalTests(unittest.TestCase):
    def test_publication_binds_body_sources_and_pending_professional_review(self):
        id = "TW-34-010"
        runtime = validate_runtime(ROOT)
        item = next(row for row in runtime["items"] if row["id"] == id)
        entry = next(row for row in read("localization/manifest.json")["entries"] if row["id"] == id)
        review = read(f"localization/reviews/{id}.json")
        body = (ROOT / entry["target_path"]).read_bytes()
        self.assertEqual(entry["status"], "verified")
        self.assertEqual(item["body"].encode(), body)
        self.assertEqual(item["source_ids"], entry["sources"])
        self.assertEqual(review["source_ids"], entry["sources"])
        self.assertEqual(review["source_reviewed_sha256"], digest(body))
        self.assertEqual(review["target_sha256"], digest(body))
        self.assertEqual(review["source_bundle_sha256"], digest((ROOT / review["source_bundle_path"]).read_bytes()))
        self.assertFalse(review["professional_review"]["obtained"])
        sources = {row["id"]: row for row in runtime["sources"]}
        for check in review["source_checks"]:
            self.assertEqual(check["url"], sources[check["source_id"]]["url"])
        self.assertIn("不要催吐", item["body"])
        self.assertIn("不易穿透", item["body"])
        self.assertIn("並非全臺兒童誤食剩藥的發生率", item["body"])
        self.assertIn("](TW-34-010.md)", (ROOT / "locales/zh-TW/book/ch34/README.md").read_text())
