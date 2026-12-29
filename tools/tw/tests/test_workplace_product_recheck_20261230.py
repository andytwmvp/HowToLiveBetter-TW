"""核對到職投保、工資、商品檢驗與急救責任的再審契約。"""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
BASE = "b9dfc99f65beb26f77662f8e07110d8bce4e91cb"
IDS = {"TW-12-016", "TW-12-017", "TW-12-019", "TW-12-022"}


def load(path):
    return json.loads((ROOT / path).read_text())


class WorkplaceProductRecheckTests(unittest.TestCase):
    def test_append_only_and_reader_contract(self):
        path = "localization/retroactive-review-register-20261019.json"
        previous = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:{path}"], cwd=ROOT))
        current = load(path)
        for field in ("substantive_rechecks", "reader_copy_cleanups", "draft_substantive_rechecks"):
            self.assertEqual(current[field][:len(previous[field])], previous[field])
        rows = {r["id"]: r for r in current["substantive_rechecks"][len(previous["substantive_rechecks"]):]
                if r["id"] in IDS and r["prior_revision"] == BASE}
        self.assertEqual(set(rows), IDS)
        runtime = load("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        for key, row in rows.items():
            item = items[key]
            review = load(f"localization/reviews/{key}.json")
            body = (ROOT / item["target_path"]).read_text()
            self.assertEqual(body, item["body"])
            self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["target_sha256"])
            self.assertEqual(row["after_sha256"], review["target_sha256"])
            self.assertEqual({c["url"] for c in review["source_checks"]},
                             {sources[s]["url"] for s in item["source_ids"]})
            self.assertTrue(row["legal_temporal_checks"])
            self.assertFalse(review["professional_review"]["obtained"])

    def test_risk_boundaries(self):
        items = {i["id"]: i["body"] for i in load("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-12-016": ("就保", "職災保險", "未滿五人", "未申報"),
            "TW-12-017": ("給付性質", "每月至少定期發給兩次", "不得預扣"),
            "TW-12-019": ("不得陳列或銷售", "品目判定"),
            "TW-12-022": ("打119", "直屬主管", "緊急避難", "個案判斷"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, items[key])
