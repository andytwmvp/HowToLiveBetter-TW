"""核對車輛買賣與遙控無人機的權益及安全界線。"""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
BASE = "4f420ac1c692d9387244031d6cf1dc1ffdc9fea5"
REGISTER = "localization/retroactive-review-register-20261019.json"
IDS = {"TW-09-011", "TW-05-047", "TW-05-048", "TW-05-049"}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class CarDroneRightsRecheckTests(unittest.TestCase):
    def test_history_and_sources(self):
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
                self.assertTrue(row["legal_temporal_checks"])

    def test_safety_and_legal_boundaries(self):
        items = {i["id"]: i["body"] for i in read("localization/tw-edition/runtime.json")["items"]}
        for key, phrases in {
            "TW-09-011": ("250公克", "2公斤", "15公斤", "400呎", "一般個人不能自行排除限制"),
            "TW-05-047": ("180日", "12,000公里", "四次以上", "不要為了蒐證"),
            "TW-05-048": ("兩日", "六個月", "五年", "私人間交易", "無法保證"),
            "TW-05-049": ("第三人", "自由投保", "提前清償", "空白貸款文件"),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key])
