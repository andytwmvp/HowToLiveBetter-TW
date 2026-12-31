"""睡眠、補充品及飲水再審的正文與歷史契約。"""
import hashlib
import json
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[3]
PHRASES = {
    "TW-03-002": ("睡眠日誌", "輪班", "遮光", "停止騎車或開車"),
    "TW-03-003": ("安全處停車", "7至9小時", "打鼾本身不能確診", "睡眠門診"),
    "TW-03-004": ("預定睡眠時間", "200毫克", "胸痛", "立即求救"),
    "TW-06-010": ("健康食品管理法", "許可證字號", "不要自行停用處方藥", "立即就醫"),
    "TW-06-014": ("透析", "醫療團隊", "低血鈉", "119", "不要再強迫餵水"),
}


class SleepSupplementsWaterTests(unittest.TestCase):
    def test_reader_and_history(self):
        runtime = json.loads((ROOT / "localization/tw-edition/runtime.json").read_text())
        register = json.loads((ROOT / "localization/retroactive-review-register-20261019.json").read_text())
        items = {i["id"]: i for i in runtime["items"]}
        for key, phrases in PHRASES.items():
            with self.subTest(id=key):
                record = next(r for r in reversed(register["substantive_rechecks"]) if r["id"] == key)
                review = json.loads((ROOT / f"localization/reviews/{key}.json").read_text())
                prior = json.loads(subprocess.check_output(
                    ["git", "show", record["prior_revision"] + ":localization/tw-edition/runtime.json"], cwd=ROOT))
                old = next(i for i in prior["items"] if i["id"] == key)
                self.assertEqual(hashlib.sha256(old["body"].encode()).hexdigest(), record["before_sha256"])
                self.assertEqual(hashlib.sha256(items[key]["body"].encode()).hexdigest(), record["after_sha256"])
                self.assertEqual(review["source_ids"], record["source_ids"])
                self.assertFalse(review["professional_review"]["obtained"])
                for phrase in phrases:
                    self.assertIn(phrase, items[key]["body"])
