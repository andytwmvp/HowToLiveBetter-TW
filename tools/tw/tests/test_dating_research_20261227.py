"""認識伴侶、關係界線與遠距重聚的閱讀及來源契約。"""
import hashlib
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    1: ("公共場所", "不能保證"),
    3: ("停止追求", "任何訊號都不能取代同意"),
    4: ("110", "113", "無須忍受暴力"),
    5: ("跳過問題", "不能保證長期戀愛"),
    6: ("交通費", "沒有足夠台灣資料"),
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class DatingResearchTests(unittest.TestCase):
    def test_reader_and_evidence_contract(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {row["id"]: row for row in runtime["items"]}
        sources = {row["id"]: row for row in runtime["sources"]}
        manifest = {row["id"]: row for row in read("localization/manifest.json")["entries"]}
        catalog = (ROOT / "locales/zh-TW/book/ch10/README.md").read_text(encoding="utf-8")
        chapter = (ROOT / "book/10-戀愛和結婚劃不划算.md").read_text(encoding="utf-8")
        for number, phrases in CASES.items():
            key = f"TW-10-{number:03}"
            with self.subTest(id=key):
                item = items[key]
                review = read(f"localization/reviews/{key}.json")
                body = (ROOT / item["target_path"]).read_bytes()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest(body), review["target_sha256"])
                self.assertEqual(manifest[key]["sources"], item["source_ids"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertEqual(item["source_ids"], [row["source_id"] for row in review["source_checks"]])
                self.assertEqual(manifest[key]["verified_at"], review["reviewed_at"])
                section = re.search(rf"^### {number}\. .*?(?=^### |\Z)", chapter, re.M | re.S).group().strip()
                self.assertEqual(digest(section.encode()), review["prior_chapter_draft_sha256"])
                self.assertEqual(digest((ROOT / review["source_bundle_path"]).read_bytes()), review["source_bundle_sha256"])
                self.assertFalse(review["professional_review"]["obtained"])
                self.assertEqual(catalog.count(key + ".md"), 1)
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], item["body"])
                for phrase in phrases:
                    self.assertIn(phrase, item["body"])
