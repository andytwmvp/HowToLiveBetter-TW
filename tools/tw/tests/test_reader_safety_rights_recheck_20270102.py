"""核對航空、運動、警察查證與虛擬資產的再審證據及行動界線。"""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
BASE = "ad0f9b05b1e3425d53efe2412f9349afca876e36"
REGISTER = "localization/retroactive-review-register-20261019.json"
IDS = {"TW-NAV-014", "TW-22-012", "TW-09-017", "TW-05-045"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class ReaderSafetyRightsRecheckTests(unittest.TestCase):
    def test_append_only_and_source_alignment(self):
        old = json.loads(subprocess.check_output(["git", "show", f"{BASE}:{REGISTER}"], cwd=ROOT))
        current = read(REGISTER)
        for field in ("substantive_rechecks", "reader_copy_cleanups", "draft_substantive_rechecks"):
            self.assertEqual(current[field][:len(old[field])], old[field])
        rows = {r["id"]: r for r in current["substantive_rechecks"][len(old["substantive_rechecks"]):]
                if r["prior_revision"] == BASE}
        self.assertEqual(set(rows), IDS)
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        for key, row in rows.items():
            with self.subTest(key=key):
                item = items[key]
                review = read(f"localization/reviews/{key}.json")
                body = (ROOT / item["target_path"]).read_bytes()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(hashlib.sha256(body).hexdigest(), row["after_sha256"])
                self.assertEqual(review["target_sha256"], row["after_sha256"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(review["professional_review"]["obtained"])

    def test_action_and_evidence_boundaries(self):
        items = {i["id"]: i["body"] for i in read("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-NAV-014": ("自己的面罩", "儲氣袋", "不要拿行李", "沒有同期乘客搭乘人次分母"),
            "TW-22-012": ("受過撞擊", "雪地登山", "打119", "無法據此推算"),
            "TW-09-017": ("明顯事實", "自攔停起", "三小時", "異議", "刑事逮捕"),
            "TW-05-045": ("公司或分公司", "不代表政府保證", "165", "沒有保證"),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key])
