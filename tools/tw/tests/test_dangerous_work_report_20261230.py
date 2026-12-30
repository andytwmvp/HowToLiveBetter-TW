"""核對危險作業新制、現場安全及歷史再審證據。"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT
from retroactive_audit import validate_recheck_history

IDS = ("TW-19-010", "TW-01-046")
DATE = "2026-12-30"
BASE = "b82319d1c15a40e9a0c41164b5cb11193f6f3a0b"
BUNDLE = "localization/tw-edition/sources/dangerous-work-report-20261230.json"


def read(path):
    return json.loads((ROOT / path).read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


class DangerousWorkReportTests(unittest.TestCase):
    def test_scope_and_emergency_guidance(self):
        items = {i["id"]: i for i in read("localization/tw-edition/runtime.json")["items"]}
        general = items[IDS[0]]["body"]
        confined = items[IDS[1]]["body"]
        self.assertLess(general.index("撥119"), general.index("2027年起特定危險作業"))
        self.assertLess(confined.index("立即在安全處撥打119"), confined.index("2027年起部分清理維修"))
        for text in ("2027年1月1日施行", "保存3年", "至少7公尺且面積至少100平方公尺",
                     "至少50公尺", "至少18公尺且面積達500平方公尺", "未達50萬元",
                     "通報不等於施工許可", "死亡74人", "不能推算個人風險"):
            self.assertIn(text, general)
        for text in ("有缺氧、中毒危險", "溫泉儲槽", "不能取代進入許可", "切勿進入救人"):
            self.assertIn(text, confined)

    def test_reviews_are_bound_to_prior_versions_and_sources(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        register = read("localization/retroactive-review-register-20261019.json")
        bundle = read(BUNDLE)
        self.assertEqual(bundle["baseline_main_sha"], BASE)
        for key in IDS:
            with self.subTest(key=key):
                item = items[key]
                record = next(r for r in register["substantive_rechecks"]
                              if r["id"] == key and r["reviewed_at"] == DATE)
                review = read(f"localization/reviews/{key}.json")
                old = json.loads(subprocess.check_output(
                    ["git", "show", f"{BASE}:localization/tw-edition/runtime.json"], cwd=ROOT))
                prior = next(i for i in old["items"] if i["id"] == key)
                self.assertEqual(record["before_sha256"], sha(prior["body"].encode()))
                self.assertEqual(record["after_sha256"], sha(item["body"].encode()))
                self.assertEqual((ROOT / item["target_path"]).read_text(), item["body"])
                self.assertEqual(record["source_bundle_sha256"], sha((ROOT / BUNDLE).read_bytes()))
                self.assertEqual(record["source_checks"], review["source_checks"])
                self.assertEqual({c["url"] for c in review["source_checks"]},
                                 {sources[s]["url"] for s in item["source_ids"]})
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(review["legal_temporal_checks"][0]["effective_at"], "2027-01-01")
                validate_recheck_history(ROOT, record, item)


if __name__ == "__main__":
    unittest.main()
