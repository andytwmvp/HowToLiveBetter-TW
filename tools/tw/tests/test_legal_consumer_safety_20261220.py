"""生活法律與財產風險指引的來源、正文及適用界線。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-09-005": ("第22條", "五年內", "165", "正當理由"),
    "TW-09-006": ("第339條", "還款義務", "銀行", "意圖"),
    "TW-09-007": ("第803條", "第337條", "第339條之2", "交存"),
    "TW-09-012": ("110", "第315條之1", "第319條之1", "性影像處理中心"),
    "TW-09-021": ("第339條", "偽造文書", "舊損", "更正"),
    "TW-09-022": ("第12條", "第16條", "第18條", "倫理審查"),
}


class LegalConsumerSafetyTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item = items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entries[key]["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["after_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
