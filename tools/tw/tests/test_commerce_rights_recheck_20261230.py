"""核對試賣、商標、著作權及網店代營運的再審資料。"""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
BASE = "c3caf70327f071c322c9b26235098e9370c58f46"
IDS = {"TW-12-018", "TW-12-020", "TW-12-021", "TW-12-024"}


def load(path):
    return json.loads((ROOT / path).read_text())


class CommerceRightsRecheckTests(unittest.TestCase):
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

    def test_legal_and_research_boundaries(self):
        items = {i["id"]: i["body"] for i in load("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-12-018": ("告知消費者", "116家", "無法據此推算"),
            "TW-12-020": ("明知", "尚待施行", "連帶賠償"),
            "TW-12-021": ("受雇人", "契約目的", "推定未授權"),
            "TW-12-024": ("165", "一年內", "十年", "善意第三人"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, items[key])
