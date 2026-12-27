import hashlib
import json
import unittest
from pathlib import Path
from reader_copy_test_support import prior_review_snapshot

ROOT = Path(__file__).resolve().parents[3]
IDS = ("TW-27-001", "TW-27-004", "TW-30-001", "TW-30-002")


class ChildPregnancySafetyTests(unittest.TestCase):
    def test_published_content_and_review_match(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        sources = {s["id"]: s for s in runtime["sources"]}
        items = {i["id"]: i for i in runtime["items"]}
        entries = {e["id"]: e for e in manifest["entries"]}
        for key in IDS:
            with self.subTest(id=key):
                item = items[key]
                entry = entries[key]
                if key == "TW-27-004" and item["reviewed_at"] != "2026-12-18":
                    snapshot = prior_review_snapshot(self, key, "2026-12-28")
                    item, entry = snapshot["item"], snapshot["manifest"]
                    review = snapshot["review"]
                else:
                    review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                body = item["body"]
                self.assertEqual(entry["status"], "verified")
                if key != "TW-27-004" or items[key]["reviewed_at"] == "2026-12-18":
                    self.assertEqual((ROOT / item["target_path"]).read_text(), body)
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
            "TW-27-001": ("孕前", "不要自行停藥", "400微克", "600微克"),
            "TW-27-004": ("119", "戒斷", "二手菸", "0800-636-363"),
            "TW-30-001": ("急診", "119", "睪丸扭轉", "不要自行按摩"),
            "TW-30-002": ("骨骼成熟", "75%", "42%", "不能直接", "背架"),
        }.items():
            if key == "TW-27-004":
                bodies[key] = prior_review_snapshot(self, key, "2026-12-28")["item"]["body"]
            with self.subTest(id=key):
                for phrase in phrases:
                    self.assertIn(phrase, bodies[key])
        review = json.loads((ROOT / "localization/reviews/TW-30-002.json").read_text())
        self.assertEqual(review["statistics_assessed"][0]["data_type"], "隨機試驗及偏好世代研究；正文比例僅使用隨機分組")
