"""健康資訊正文、來源及審閱契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-06-019": ("不需自行服用", "發燒", "不自行停藥"),
    "TW-06-020": ("膽管", "黃疸", "119"),
    "TW-06-029": ("推車", "大小便", "立即急診"),
    "TW-06-031": ("119", "法規", "個資"),
    "TW-06-033": ("關節鏡", "肌力", "外傷"),
    "TW-06-035": ("119", "輸液", "休息"),
}


class MedicalDecisionsTests(unittest.TestCase):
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

    def test_workload_and_ai_recheck_keeps_actionable_limits(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {i["id"]: i for i in runtime["items"]}
        for key, phrases in {
            "TW-06-029": ("推車", "大小便", "立即急診", "工程改善"),
            "TW-06-031": ("119", "法規", "個資", "核對"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, items[key]["body"])
