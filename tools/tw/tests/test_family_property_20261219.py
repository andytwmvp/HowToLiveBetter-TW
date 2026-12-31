"""婚姻財產與維修的正文及證據契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-08-023": ("贈與", "撤銷", "公證"),
    "TW-08-024": ("婚約", "聘金", "返還"),
    "TW-08-025": ("登記", "父母", "剩餘財產"),
    "TW-08-026": ("戶籍", "六個月", "詐欺"),
    "TW-08-027": ("估價", "追加", "保固"),
}


class FamilyPropertyTests(unittest.TestCase):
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

    def test_marriage_recheck_keeps_deadlines_and_distinct_evidence(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        expected = {
            "TW-08-023": (("一年", "宥恕", "附負擔"), {"family_gift416", "family_gift412"}),
            "TW-08-024": (("婚約無效、解除或撤銷", "不當然"), {"family_engage979"}),
            "TW-08-025": (("二年", "五年", "起訴時", "無償取得"), {"family_property1030", "family_property10304"}),
            "TW-08-026": (("結婚登記完成後", "六個月", "165"), {"family_household", "family_marriage997"}),
        }
        for key, (phrases, sources) in expected.items():
            with self.subTest(id=key):
                for phrase in phrases:
                    self.assertIn(phrase, items[key]["body"])
                self.assertTrue(sources.issubset(items[key]["source_ids"]))
