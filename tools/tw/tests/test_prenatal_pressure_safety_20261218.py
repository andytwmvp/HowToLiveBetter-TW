"""Verify prenatal and pressure-care publications and their source contracts."""
import hashlib
import json
import unittest
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit

SNAPSHOT = "1834e469c087147a07bbb771f664db5b11472991"


def historical_json(path):
    return json.loads(subprocess.check_output(["git", "show", f"{SNAPSHOT}:{path}"], cwd=ROOT))

CASES = {
    "TW-27-003": ("愛滋", ("初步篩檢異常", "24小時", "確認")),
    "TW-27-005": ("子癲前症", ("119", "不自行", "阿斯匹靈")),
    "TW-27-006": ("妊娠糖尿病", ("24至28週", "6至12週", "92")),
    "TW-33-005": ("壓力性損傷", ("119", "減壓", "不要按摩")),
}


class PrenatalPressureSafety(unittest.TestCase):
    def test_published_content_and_sources(self):
        def load(path):
            return json.loads((ROOT / path).read_text(encoding="utf-8"))

        manifest = {e["id"]: e for e in load("localization/manifest.json")["entries"]}
        runtime = load("localization/tw-edition/runtime.json")
        items = {e["id"]: e for e in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        old_items = {i["id"]: i for i in historical_json("localization/tw-edition/runtime.json")["items"]}
        for key, (topic, actions) in CASES.items():
            with self.subTest(key=key):
                entry, item = manifest[key], items[key]
                review = load(f"localization/reviews/{key}.json")
                raw = (ROOT / entry["target_path"]).read_bytes()
                self.assertEqual(entry["status"], "verified")
                self.assertEqual(raw.decode(), item["body"])
                old_review = historical_json(f"localization/reviews/{key}.json")
                self.assertEqual(hashlib.sha256(old_items[key]["body"].encode()).hexdigest(), old_review["target_sha256"])
                audit.assert_preserved_or_rechecked(self, old_items[key], item)
                self.assertEqual(hashlib.sha256(raw).hexdigest(), review["target_sha256"])
                self.assertEqual(entry["sources"], item["source_ids"])
                self.assertEqual(review["source_ids"], item["source_ids"])
                self.assertEqual({sources[s]["url"] for s in item["source_ids"]},
                                 {s["url"] for s in review["source_checks"]})
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertIn(topic, item["title"])
                for action in actions:
                    self.assertIn(action, item["body"])
