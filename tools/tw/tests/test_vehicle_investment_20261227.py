"""核對彩券、遊戲消費、延保、學名藥及飲水的讀者與來源契約。"""
import hashlib
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
CASES = {
    "TW-05-037": ("買入理由", "未成交", "稅負"),
    "TW-05-039": ("除外事項", "免賠額", "預備金"),
    "TW-05-045": ("存款保險", "洗錢防制登記", "165"),
    "TW-05-047": ("車身號碼", "屢修不復", "安全停車"),
    "TW-05-048": ("書面通知", "懲罰性賠償", "事故紀錄"),
    "TW-05-049": ("分期總價", "自由投保", "空白貸款"),
    "TW-05-050": ("一個月", "協助", "境外店家"),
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
