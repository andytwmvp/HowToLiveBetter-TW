"""兒少保護與法律權益指引的來源、正文及適用界線。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-09-015": ("110", "第302條", "第304、305條", "支付命令"),
    "TW-09-016": ("第75條", "戶政事務所", "冒用", "授權範圍"),
    "TW-09-018": ("113", "第227條", "第227條之1", "第228條"),
    "TW-09-019": ("119", "第277條", "113", "告訴期間"),
    "TW-09-020": ("113", "社會福利中心", "第1079條", "合法媒合"),
    "TW-09-029": ("第137條", "考試法", "未遂", "主辦機關"),
}


class ChildProtectionRightsTests(unittest.TestCase):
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
                self.assertEqual(review["target_sha256"], review["source_reviewed_sha256"])
                self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["source_reviewed_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                bundle = ROOT / review["source_bundle_path"]
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
