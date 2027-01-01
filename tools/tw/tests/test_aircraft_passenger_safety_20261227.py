"""Check passenger guidance, evidence and publication boundaries."""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime


class AircraftPassengerSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        runtime = validate_runtime(ROOT)
        cls.item = next(i for i in runtime["items"] if i["id"] == "TW-NAV-014")
        cls.sources = {s["id"]: s for s in runtime["sources"]}
        cls.review = json.loads((ROOT / "localization/reviews/TW-NAV-014.json").read_text())
        cls.bundle = ROOT / cls.review["source_bundle_path"]
        cls.body = (ROOT / cls.item["target_path"]).read_text()

    def test_evidence_and_reader_content_are_bound(self):
        self.assertEqual(self.item["body"], self.body)
        digest = hashlib.sha256(self.body.encode()).hexdigest()
        self.assertEqual(self.review["target_sha256"], digest)
        self.assertEqual(self.review["source_reviewed_sha256"], digest)
        self.assertEqual(self.review["source_bundle_sha256"], hashlib.sha256(self.bundle.read_bytes()).hexdigest())
        ids = set(self.item["source_ids"])
        self.assertEqual(ids, {s["source_id"] for s in self.review["source_checks"]})
        self.assertEqual({self.sources[i]["url"] for i in ids}, set(re.findall(r"\]\((https?://[^)]+)\)", self.body)))
        self.assertFalse(self.review["professional_review"]["obtained"])
        self.assertNotIn("TW-NAV-014", {e["id"] for e in json.loads((ROOT / "localization/manifest.json").read_text())["entries"]})

    def test_actions_and_statistical_limits(self):
        for phrase in ("就座時把安全帶扣緊", "先戴好自己的面罩", "不要拿行李", "依組員指引", "無法據此估算"):
            self.assertIn(phrase, self.body)
        stat = self.review["statistics_assessed"][0]
        self.assertEqual(stat["numerator"]["turbulence_investigations"], 4)
        self.assertEqual(stat["total_investigations"], 33)
        self.assertIsNone(stat["denominator"])
        self.assertLess(self.body.index("## 客艙失壓或需要撤離"), self.body.index("## 發生頻率與資料限制"))

    def test_reader_catalogs(self):
        for path, link in (("README.md", "locales/zh-TW/guides/"), ("locales/zh-TW/README.md", "guides/")):
            self.assertIn(f"[搭機亂流與緊急撤離安全]({link}搭機亂流與緊急撤離安全.md)", (ROOT / path).read_text())
