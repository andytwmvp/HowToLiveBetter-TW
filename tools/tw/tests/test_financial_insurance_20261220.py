"""金融與保險文章的正文與來源契約。"""
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "007": ("最低應繳金額", "循環信用", "總費用年百分率"),
    "013": ("投保身分", "健保櫃檯", "眷屬"),
    "026": ("財物損失", "300萬元", "2026年7月1日", "第三人責任險"),
    "041": ("二年期以上", "十日內", "解約金"),
    "043": ("三十日內", "六十日內", "金融消費評議中心"),
    "044": ("第65條", "兩年", "受益人"),
}


class FinancialInsuranceTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        manifest = json.loads((ROOT / "localization/manifest.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        entries = {entry["id"]: entry for entry in manifest["entries"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        for suffix, phrases in CASES.items():
            key = "TW-05-" + suffix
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
                self.assertEqual(hashlib.sha256((ROOT / review["source_bundle_path"]).read_bytes()).hexdigest(), review["source_bundle_sha256"])
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], body)
                for phrase in phrases:
                    self.assertIn(phrase, body)
