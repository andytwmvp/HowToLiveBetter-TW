"""職業促發腦心血管疾病的求援與評估期間。"""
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


class OccupationalCardiovascularTests(unittest.TestCase):
    def test_evidence_and_history(self):
        key = "TW-19-012"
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

    def test_emergency_precedes_work_assessment(self):
        item = next(i for i in validate_runtime()["items"] if i["id"] == "TW-19-012")
        body = item["body"]
        self.assertLess(body.index("立即撥119"), body.index("異常事件通常著重"))
        for phrase in ("負荷後24小時內", "發病前1週", "前6個月", "並非超過時間就不能就醫或申請", "輪班、環境及精神負荷", "未達加班時數參考值"):
            self.assertIn(phrase, body)


if __name__ == "__main__":
    unittest.main()
