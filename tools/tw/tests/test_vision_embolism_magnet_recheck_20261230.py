"""突發視力異常、肺栓塞及磁鐵誤吞的來源與歷史契約。"""
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime
import retroactive_audit as audit


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


class VisionEmbolismMagnetTests(unittest.TestCase):
    def test_current_review_and_append_only_history(self):
        runtime = validate_runtime()
        items = {item["id"]: item for item in runtime["items"]}
        sources = {source["id"]: source for source in runtime["sources"]}
        entries = {entry["id"]: entry for entry in read("localization/manifest.json")["entries"]}
        rows = read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]
        for key in ("TW-13-005", "TW-13-006", "TW-13-011", "TW-13-045"):
            with self.subTest(key=key):
                item = items[key]
                row = next(r for r in reversed(rows) if r["id"] == key)
                review = read(f"localization/reviews/{key}.json")
                digest = hashlib.sha256(item["body"].encode()).hexdigest()
                self.assertEqual(item["body"], (ROOT / item["target_path"]).read_text())
                self.assertEqual(digest, row["after_sha256"])
                self.assertEqual(digest, review["target_sha256"])
                self.assertEqual(item["source_ids"], entries[key]["sources"])
                urls = {sources[s]["url"] for s in item["source_ids"]}
                self.assertEqual(urls, {c["url"] for c in review["source_checks"]})
                self.assertEqual(urls, set(re.findall(r"\]\((https?://[^)]+)\)", item["body"])))
                self.assertFalse(review["professional_review"]["obtained"])
                audit.validate_recheck_history(ROOT, row, item)

    def test_urgent_actions_and_uncertainty(self):
        bodies = {item["id"]: item["body"] for item in validate_runtime()["items"]}
        for key, phrases in {
            "TW-13-005": ("即使完全不痛", "症狀恢復不代表", "撥119"),
            "TW-13-006": ("立即撥119", "不要等眼科門診", "眼科急診"),
            "TW-13-011": ("肺栓塞也可能沒有明顯腿腫痛", "撥打119", "不要自行服用抗凝血藥"),
            "TW-13-045": ("即使以為只有一顆", "單張X光上可能重疊", "不要等到疼痛", "不能為了準備蜂蜜而延誤出發"),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, bodies[key], key)


if __name__ == "__main__":
    unittest.main()
