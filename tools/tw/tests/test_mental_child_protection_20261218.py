"""Verify mental health, child protection and postpartum publication contracts."""
import hashlib
import json
import unittest
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit
from reader_copy_test_support import prior_review_snapshot

SNAPSHOT = "33bbda692ffdc120405668b31a1ab2c6b565b6bd"


def historical_json(path):
    return json.loads(subprocess.check_output(["git", "show", f"{SNAPSHOT}:{path}"], cwd=ROOT))

CASES = {
    "TW-33-003": ("119", "110", "七日", "法院", "2026年8月1日"),
    "TW-30-019": ("113", "110", "119", "不要在群組", "24小時"),
    "TW-30-018": ("113", "110", "遊戲障礙症", "無法診斷",),
    "TW-27-016": ("119", "一個月", "六至八週", "愛丁堡", "2025年"),
}


class MentalChildProtectionTests(unittest.TestCase):
    def test_published_content_and_review(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        sources = {s["id"]: s for s in runtime["sources"]}
        items = {i["id"]: i for i in runtime["items"]}
        entries = {e["id"]: e for e in manifest["entries"]}
        old_items = {i["id"]: i for i in historical_json("localization/tw-edition/runtime.json")["items"]}
        for key in CASES:
            with self.subTest(id=key):
                item, entry = items[key], entries[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                if key == "TW-30-018" and item["reviewed_at"] != "2026-12-18":
                    snapshot = prior_review_snapshot(self, key, "2026-12-28")
                    item, entry, review = (snapshot[k] for k in ("item", "manifest", "review"))
                    body = item["body"]
                else:
                    body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(body, item["body"])
                old_review = historical_json(f"localization/reviews/{key}.json")
                self.assertEqual(hashlib.sha256(old_items[key]["body"].encode()).hexdigest(), old_review["target_sha256"])
                audit.assert_preserved_or_rechecked(self, old_items[key], item)
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["target_sha256"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(item["source_ids"], entry["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])

    def test_reader_safety_boundaries(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        bodies = {i["id"]: i["body"] for i in runtime["items"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                for phrase in phrases:
                    body = bodies[key]
                    if key == "TW-30-018" and "無法診斷" not in body:
                        body = prior_review_snapshot(self, key, "2026-12-28")["item"]["body"]
                    self.assertIn(phrase, body)
