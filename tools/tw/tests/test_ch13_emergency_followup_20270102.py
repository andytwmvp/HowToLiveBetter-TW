"""第13章急症續審的行動分流與來源契約。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text())


class EmergencyFollowupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        cls.rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]

    def test_action_boundaries(self):
        infant = self.items["TW-13-043"]["body"]
        self.assertIn("每次都留意異物是否排出", infant)
        self.assertIn("一旦恢復就停止推擠", infant)
        self.assertIn("仍應尋求醫療評估", infant)
        stroke = self.items["TW-13-004"]["body"]
        self.assertIn("睡前最後正常及發現異常的時間", stroke)
        self.assertIn("即使短暫恢復，也要立即打119", stroke)
        self.assertIn("不要自行取消", stroke)
        heat = self.items["TW-13-022"]["body"]
        self.assertIn("兒童也可考慮浸泡", heat)
        self.assertIn("不要泡水", heat)
        self.assertLess(heat.index("立即打119"), heat.index("熱傷害統計"))
        alcohol = self.items["TW-13-046"]["body"]
        self.assertIn("持續確認患者是否有正常呼吸", alcohol)
        self.assertIn("不要改叫計程車送患者回家", alcohol)

    def test_append_only_review_and_article_hashes(self):
        for key in ("TW-13-004", "TW-13-022", "TW-13-043", "TW-13-046"):
            with self.subTest(key=key):
                item = self.items[key]
                row = next(r for r in reversed(self.rows) if r["id"] == key)
                validate_recheck_history(ROOT, row, item)
                body = (ROOT / item["target_path"]).read_bytes()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(hashlib.sha256(body).hexdigest(), row["after_sha256"])
                self.assertFalse(row["professional_review"]["obtained"])
