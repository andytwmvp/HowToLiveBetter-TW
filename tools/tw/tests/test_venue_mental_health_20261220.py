"""公共場所與心理健康指引的正文、來源及適用界線。"""
import hashlib
import json
import unittest
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
import retroactive_audit as audit

# Preserve the original review contract at its immutable pre-follow-up snapshot.
SNAPSHOT = "564d5fd5a9c1841cd86f0a17b2dd86ca3457707f"


def historical_json(path):
    return json.loads(subprocess.check_output(["git", "show", f"{SNAPSHOT}:{path}"], cwd=ROOT))

CASES = {
    "TW-22-001": ("兩個不同方向", "濃煙", "119", "勿躲進浴室"),
    "TW-22-005": ("D-1", "300平方公尺", "不能只憑", "緊急停止"),
    "TW-22-006": ("兩週", "不用等滿", "218項", "低至極低", "1925"),
    "TW-22-007": ("276名", "208人", "escitalopram", "不要自行減量或停藥"),
    "TW-22-008": ("五分鐘", "一個月", "立即打119", "不要用力", "不能保證當場"),
}


class VenueMentalHealthTests(unittest.TestCase):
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
                self.assertEqual(hashlib.sha256(historical["body"].encode()).hexdigest(), old_review.get("after_sha256", old_review["target_sha256"]))
                audit.assert_preserved_or_rechecked(self, historical, item)
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["target_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
