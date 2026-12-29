"""職災失能診斷、申請流程與不同期限。"""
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


class OccupationalDisabilityProcessTests(unittest.TestCase):
    def test_evidence_and_history(self):
        key = "TW-19-014"
        runtime = validate_runtime()
        item = next(i for i in runtime["items"] if i["id"] == key)
        sources = {s["id"]: s for s in runtime["sources"]}
        entry = next(e for e in read("localization/manifest.json")["entries"] if e["id"] == key)
        row = next(r for r in reversed(read("localization/retroactive-review-register-20261019.json")["substantive_rechecks"]) if r["id"] == key)
        review = read(f"localization/reviews/{key}.json")
        body = (ROOT / item["target_path"]).read_bytes()
        digest = hashlib.sha256(body).hexdigest()
        self.assertEqual(body.decode(), item["body"])
        self.assertEqual(digest, row["after_sha256"])
        self.assertEqual(digest, review["target_sha256"])
        self.assertEqual(item["source_ids"], entry["sources"])
        urls = {sources[s]["url"] for s in item["source_ids"]}
        self.assertEqual(urls, {c["url"] for c in review["source_checks"]})
        self.assertEqual(urls, set(re.findall(r"\]\((https?://[^)]+)\)", item["body"])))
        self.assertFalse(review["professional_review"]["obtained"])
        validate_recheck_history(ROOT, row, item)

    def test_distinct_deadlines_and_application(self):
        item = next(i for i in validate_runtime()["items"] if i["id"] == "TW-19-014")
        for phrase in ("醫療院所層級", "院所逕寄勞保局", "已退保者可自行申請",
                       "停保後同一傷病", "翌日起算1年", "退保後1年內經診斷遺存", "5年的請求權時效",
                       "個別化工作能力評估", "不要為了提早領款中斷"):
            self.assertIn(phrase, item["body"])


if __name__ == "__main__":
    unittest.main()
