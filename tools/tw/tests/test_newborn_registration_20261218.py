"""Verify newborn screening, registration and insurance publication contracts."""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-27-012": ("出生證明書", "戶政事務所", "不要自行塗改"),
    "TW-27-013": ("48小時", "22項", "750元", "700元", "疑似陽性不等於確診", "119"),
    "TW-27-014": ("60天", "14日", "首次申請免製卡費", "119"),
    "TW-27-015": ("60日內", "出生通報不等於", "戶政事務所"),
}


class NewbornRegistrationTests(unittest.TestCase):
    def test_publication_and_evidence(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        sources = {s["id"]: s for s in runtime["sources"]}
        items = {i["id"]: i for i in runtime["items"]}
        entries = {e["id"]: e for e in manifest["entries"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item, entry = items[key], entries[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(body, item["body"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["after_sha256"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for phrase in phrases:
                    self.assertIn(phrase, body)
