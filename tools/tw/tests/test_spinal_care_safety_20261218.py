import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
IDS = ("TW-33-002", "TW-33-004", "TW-33-006", "TW-33-021")


class SpinalCareSafetyTests(unittest.TestCase):
    def test_published_content_and_review_match(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        sources = {s["id"]: s for s in runtime["sources"]}
        items = {i["id"]: i for i in runtime["items"]}
        entries = {e["id"]: e for e in manifest["entries"]}
        for key in IDS:
            with self.subTest(id=key):
                item, entry = items[key], entries[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(review["target_sha256"], review["source_reviewed_sha256"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["source_reviewed_sha256"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(set(item["source_ids"]), set(entry["sources"]))
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])

    def test_reader_safety_and_study_boundaries(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        bodies = {i["id"]: i["body"] for i in runtime["items"]}
        for key, phrases in {
            "TW-33-002": ("119", "1925", "十年後", "無法推算"),
            "TW-33-004": ("1966", "0800-507-272", "1.63", "無法證明"),
            "TW-33-006": ("165", "許可證", "不要付款"),
            "TW-33-021": ("119", "自主神經異常反射", "不要自行拔管", "腎功能"),
        }.items():
            with self.subTest(id=key):
                for phrase in phrases:
                    self.assertIn(phrase, bodies[key])
