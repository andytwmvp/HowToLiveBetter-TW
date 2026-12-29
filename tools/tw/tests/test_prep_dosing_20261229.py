"""核對依需求PrEP的適用限制、時程與正文審閱契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]


class PrepDosingTests(unittest.TestCase):
    def test_reader_and_review_contract(self):
        def load(path):
            return json.loads((ROOT / path).read_text())

        key = "TW-01-038"
        item = next(x for x in load("localization/tw-edition/runtime.json")["items"] if x["id"] == key)
        review = load(f"localization/reviews/{key}.json")
        body = (ROOT / item["target_path"]).read_text()
        self.assertEqual(body, item["body"])
        self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["target_sha256"])
        self.assertEqual(item["source_ids"], review["source_ids"])
        for phrase in ("TDF／FTC", "TAF／FTC不採此方式", "2至24小時", "24及48小時", "B肝", "醫師"):
            self.assertIn(phrase, body)
        self.assertFalse(review["professional_review"]["obtained"])
        bundle = ROOT / review["source_bundle_path"]
        self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), review["source_bundle_sha256"])
