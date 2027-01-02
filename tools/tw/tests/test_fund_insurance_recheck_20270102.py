"""基金與保險再審的讀者界線及來源對應。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-05-017": ("主動式ETF", "不一定追蹤指數", "折溢價", "twse_active_etf_20270102"),
    "TW-05-018": ("信託保管費", "遞延銷售手續費", "淨值", "sitca_fund_fees_20270102"),
    "TW-05-019": ("權重", "流動性", "分散無法消除", "twse_stock_etf_risks_20270102"),
    "TW-05-039": ("等待期間", "除外責任", "保障空窗", "tii_ageing_insurance_20270102"),
}


class FundInsuranceRecheckTests(unittest.TestCase):
    def test_reader_claims_and_review_provenance(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        for key, (*phrases, source_id) in CASES.items():
            with self.subTest(id=key):
                item = items[key]
                body = (ROOT / item["target_path"]).read_bytes()
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(hashlib.sha256(body).hexdigest(), review["after_sha256"])
                self.assertIn(source_id, item["source_ids"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertIn(sources[source_id]["url"], item["body"])
                for phrase in phrases:
                    self.assertIn(phrase, item["body"])
                self.assertFalse(review["professional_review"]["obtained"])
