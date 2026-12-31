"""動物、廉政與證據的正文及證據契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-08-030": ("十五分鐘", "登記", "管束"),
    "TW-08-036": ("1950", "附帶民事", "起訴"),
    "TW-08-040": ("賄賂", "政風", "職務"),
    "TW-08-041": ("通話", "不法目的", "隱私"),
    "TW-08-042": ("119", "原始", "保全"),
}


class PetEvidenceTests(unittest.TestCase):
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
                for source_id in item["source_ids"]:
                    self.assertIn(sources[source_id]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)

    def test_integrity_recheck_distinguishes_bribery_and_gifts(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        item = next(i for i in runtime["items"] if i["id"] == "TW-08-040")
        for phrase in ("違背職務", "不正利益", "政風", "免責"):
            self.assertIn(phrase, item["body"])
        self.assertIn("integrity_moj_20261231", item["source_ids"])
