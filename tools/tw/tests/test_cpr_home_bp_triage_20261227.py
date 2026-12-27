"""核對成人急救及居家血壓分流的正文與來源紀錄。"""
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/tw"))
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class CprHomeBloodPressureTests(unittest.TestCase):
    def test_reviewed_content_and_sources(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        register = read("localization/retroactive-review-register-20261019.json")
        for key, added in (("TW-13-001", "tw_cpr_aha_bls_2025"),
                           ("TW-01-007", "tw_ntuh_bp_urgent_20261227")):
            with self.subTest(key=key):
                item = items[key]
                review = read(f"localization/reviews/{key}.json")
                record = next(r for r in reversed(register["substantive_rechecks"])
                              if r["id"] == key and r["reviewed_at"] == "2026-12-27")
                raw = (ROOT / item["target_path"]).read_bytes()
                self.assertEqual(raw.decode(), item["body"])
                self.assertEqual(digest(raw), review["target_sha256"])
                self.assertEqual(digest(raw), record["after_sha256"])
                self.assertEqual(digest((ROOT / record["review_path"]).read_bytes()), record["review_sha256"])
                self.assertEqual(digest((ROOT / record["source_bundle_path"]).read_bytes()), record["source_bundle_sha256"])
                self.assertIn(added, item["source_ids"])
                self.assertEqual({sources[s]["url"] for s in item["source_ids"]},
                                 {c["url"] for c in review["source_checks"]})
                self.assertFalse(record["professional_review"]["obtained"])
                validate_recheck_history(ROOT, record, item)

    def test_emergency_action_precedes_remeasurement(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        bp = items["TW-01-007"]["body"]
        self.assertLess(bp.index("立即撥119"), bp.index("安靜休息至少1分鐘後再量"))
        self.assertIn("仍很高時立即聯絡醫療院所", bp)
        self.assertIn("不要為了重測而等待", bp)
        self.assertIn("收縮壓高於180或舒張壓高於120", bp)
        cpr = items["TW-13-001"]["body"]
        self.assertIn("持續胸部按壓", cpr)
        self.assertIn("30次按壓、2次人工呼吸", cpr)
        self.assertIn("每2分鐘輪替按壓", cpr)
        self.assertIn("不要花時間摸脈搏", cpr)


if __name__ == "__main__":
    unittest.main()
