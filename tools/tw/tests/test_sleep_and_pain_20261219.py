"""衝突求援與勞動權益的正文及證據契約。"""
import hashlib
import json
import unittest
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit

SNAPSHOT = "564d5fd5a9c1841cd86f0a17b2dd86ca3457707f"


def historical_json(path):
    return json.loads(subprocess.check_output(["git", "show", f"{SNAPSHOT}:{path}"], cwd=ROOT))

CASES = {
    "TW-03-025": ("119", "婦產科", "止痛藥"),
    "TW-03-026": ("三個月", "認知行為", "醫師"),
    "TW-03-027": ("駕駛", "睡眠", "呼吸"),
}


class CrisisRightsTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        old_runtime = historical_json("localization/tw-edition/runtime.json")
        old_items = {item["id"]: item for item in old_runtime["items"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item = items[key]
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                body = (ROOT / item["target_path"]).read_text()
                self.assertEqual(entries[key]["status"], "verified")
                self.assertEqual(body, item["body"])
                historical = old_items[key]
                old_review = historical_json(f"localization/reviews/{key}.json")
                self.assertEqual(hashlib.sha256(historical["body"].encode()).hexdigest(),
                                 old_review.get("after_sha256", old_review["target_sha256"]))
                audit.assert_preserved_or_rechecked(self, historical, item)
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["target_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for source_id in item["source_ids"]:
                    self.assertIn(sources[source_id]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
