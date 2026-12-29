"""核對食品業者登錄、標示、廣告與刑責的來源及版本。"""
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BASE = "dbedaca74b3ac5c9b71c465a407faa52e0526935"
IDS = {f"TW-12-{n:03}" for n in range(8, 12)}


def load(path):
    return json.loads((ROOT / path).read_text())


class FoodBusinessRecheckTests(unittest.TestCase):
    def test_append_only_and_reader_contract(self):
        register_path = "localization/retroactive-review-register-20261019.json"
        previous = json.loads(subprocess.check_output(
            ["git", "show", f"{BASE}:{register_path}"], cwd=ROOT))
        current = load(register_path)
        for field in ("substantive_rechecks", "reader_copy_cleanups", "draft_substantive_rechecks"):
            self.assertEqual(current[field][:len(previous[field])], previous[field])
        rows = {r["id"]: r for r in current["substantive_rechecks"][len(previous["substantive_rechecks"]):]
                if r["id"] in IDS and r["prior_revision"] == BASE}
        self.assertEqual(set(rows), IDS)
        runtime = load("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        for key in IDS:
            item, row = items[key], rows[key]
            review = load(f"localization/reviews/{key}.json")
            body = (ROOT / item["target_path"]).read_text()
            self.assertEqual(body, item["body"])
            self.assertEqual(hashlib.sha256(body.encode()).hexdigest(), review["target_sha256"])
            self.assertEqual(review["target_sha256"], row["after_sha256"])
            self.assertEqual({c["url"] for c in review["source_checks"]},
                             {sources[s]["url"] for s in item["source_ids"]})
            self.assertTrue(row["legal_temporal_checks"])
            self.assertFalse(review["professional_review"]["obtained"])

    def test_legal_boundaries(self):
        items = {i["id"]: i["body"] for i in load("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-12-008": ("30日內", "每年申報", "分別登錄"),
            "TW-12-009": ("第20條", "不得擅自延長", "第25條"),
            "TW-12-010": ("是否成交", "核准範圍", "醫療效能"),
            "TW-12-011": ("先就醫", "第49條", "第1項第3、7、10款"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, items[key])
