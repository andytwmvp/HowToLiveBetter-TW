"""觸電、熱傷害、溺水及蛇咬再審的來源與安全分流。"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
from retroactive_audit import validate_recheck_history


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class FieldEmergencyRecheckTests(unittest.TestCase):
    def test_evidence_and_history(self):
        runtime = validate_runtime()
        items = {i["id"]: i for i in runtime["items"]}
        sources = {s["id"]: s for s in runtime["sources"]}
        entries = {e["id"]: e for e in read("localization/manifest.json")["entries"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-13-018", "TW-13-023", "TW-13-025", "TW-13-029"):
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(rows) if r["id"] == key)
                review = read(f"localization/reviews/{key}.json")
                body = (ROOT / item["target_path"]).read_bytes()
                digest = hashlib.sha256(body).hexdigest()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest, row["after_sha256"])
                self.assertEqual(digest, review["target_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                urls = {sources[s]["url"] for s in item["source_ids"]}
                self.assertEqual(urls, {c["url"] for c in review["source_checks"]})
                self.assertEqual(urls, set(re.findall(r"\]\((https?://[^)]+)\)", item["body"])))
                self.assertFalse(review["professional_review"]["obtained"])
                validate_recheck_history(ROOT, row, item)

    def test_safety_actions(self):
        bodies = {i["id"]: i["body"] for i in validate_runtime()["items"]}
        for key, phrases in {
            "TW-13-018": ("即使電擊看似輕微", "不能只靠插座電壓判斷", "立即撥119"),
            "TW-13-023": ("冷水浸泡頸部以下", "無法確保呼吸道安全", "不要為準備浸泡設備延誤"),
            "TW-13-025": ("不要壓腹部或胸部試圖把水擠出來", "快速擦乾胸部", "不要等AED到場才開始CPR"),
            "TW-13-029": ("即使暫時不痛或沒有明顯症狀", "不要自行使用止血帶或緊密包紮", "不是即時庫存"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, bodies[key], key)


if __name__ == "__main__":
    unittest.main()
