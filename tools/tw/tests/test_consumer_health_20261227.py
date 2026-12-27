"""核對彩券、遊戲消費、延保、學名藥及飲水的讀者與來源契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-05-005": ("未滿18歲", "全數花掉", "運動彩券"),
    "TW-05-008": ("定期訂閱", "驗證碼", "165"),
    "TW-05-011": ("書面保證書", "維修上限", "1950"),
    "TW-05-012": ("生體相等性", "不可自行換藥", "許可證"),
    "TW-05-014": ("暫停飲用", "化學汙染", "水塔"),
}


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ConsumerHealthTests(unittest.TestCase):
    def test_publication_sources_and_draft_provenance(self):
        runtime = read("localization/tw-edition/runtime.json")
        items = {x["id"]: x for x in runtime["items"]}
        sources = {x["id"]: x for x in runtime["sources"]}
        entries = {x["id"]: x for x in read("localization/manifest.json")["entries"]}
        drafts = {x[0]: x for x in read("localization/tw-edition/chapters/05.json")["entries"]}
        catalog = (ROOT / "locales/zh-TW/book/ch05/README.md").read_text(encoding="utf-8")
        for key, phrases in CASES.items():
            with self.subTest(id=key):
                item = items[key]
                review = read(f"localization/reviews/{key}.json")
                body = (ROOT / item["target_path"]).read_bytes()
                self.assertEqual(body.decode(), item["body"])
                self.assertEqual(digest(body), review["target_sha256"])
                self.assertEqual(entries[key]["sources"], item["source_ids"])
                self.assertEqual(item["source_ids"], review["source_ids"])
                self.assertEqual(entries[key]["verified_at"], review["reviewed_at"])
                self.assertFalse(review["professional_review"]["obtained"])
                draft = json.dumps(drafts[int(key[-3:])], ensure_ascii=False, separators=(",", ":")).encode()
                self.assertEqual(digest(draft), review["prior_structured_draft_sha256"])
                self.assertEqual(digest((ROOT / review["source_bundle_path"]).read_bytes()), review["source_bundle_sha256"])
                self.assertEqual(catalog.count(key + ".md"), 1)
                for sid in item["source_ids"]:
                    self.assertIn(sources[sid]["url"], item["body"])
                for phrase in phrases:
                    self.assertIn(phrase, item["body"])
