"""保留原題研究問題，核對台灣安全界線與來源。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-02-033": ("沒有看到隨攝取次數逐級變化", "不能把每週四次當成門檻"),
    "TW-02-034": ("不同乳品", "每 100 毫升", "乳糖不耐"),
    "TW-02-035": ("心衰竭", "證據品質極低", "充分加熱"),
    "TW-02-036": ("健康老化", "睡前約1至2小時", "先諮詢醫師", "119"),
}


class BathingNutritionRecheckTests(unittest.TestCase):
    def test_reader_content_and_evidence(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        items = {item["id"]: item for item in runtime["items"]}
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item = items[key]
                body = (ROOT / item["target_path"]).read_bytes()
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(hashlib.sha256(body).hexdigest(), review["target_sha256"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                for phrase in phrases:
                    self.assertIn(phrase, item["body"])
