"""核對預防保健、結石、性傾向與冷水澡的再審紀錄。"""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
BASE = "734687dbc6711d86b518e607569f08e708eb6600"
IDS = {"TW-06-012", "TW-06-018", "TW-06-021", "TW-06-028"}


def load(path):
    return json.loads((ROOT / path).read_text())


class PreventionCareRecheckTests(unittest.TestCase):
    def test_history_and_reader_contract(self):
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
            self.assertFalse(review["professional_review"]["obtained"])

    def test_safety_and_evidence_boundaries(self):
        items = {i["id"]: i["body"] for i in load("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-06-012": ("免疫", "冷熱", "119", "日常淋浴"),
            "TW-06-018": ("公費", "異常", "自費", "大腸鏡"),
            "TW-06-021": ("草酸鈣", "限水", "立即就醫", "發燒"),
            "TW-06-028": ("不是疾病", "113", "具體事實", "不應歸屬醫療行為"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, items[key])
