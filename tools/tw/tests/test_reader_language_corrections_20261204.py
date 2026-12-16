"""Validate the 2026-12-04 reader-language corrections and their append-only history."""
import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import git_history
import retroactive_audit as audit


ROOT = Path(__file__).resolve().parents[3]
BASE_REVISION = "4ceb78d35988a9034d21fbf60a4c621041ef0662"
# The base of the next append-only reader-copy batch preserves this phase's
# finalized navigation snapshot while allowing later phases to edit it.
SURFACE_SNAPSHOT_REVISION = "4ef360ce64816a92626e7618e65438d7583a80b2"
ITEM_IDS = (
    "TW-01-001",
    "TW-01-003",
    "TW-01-012",
    "TW-13-034",
    "TW-13-047",
    "TW-25-010",
    "TW-26-001",
    "TW-26-004",
    "TW-34-003",
)

# Keep this small batch fixture in Python so the general JSON inventory remains
# limited to project data. The append-only review register remains authoritative.
EXPECTED_CLEANUP_EDITS = {'TW-01-001': [('title', '搭車前全車確認安全帶：臺灣汽車前後座、計程車及接駁車都要辨識規則', '搭車前確認安全帶：臺灣汽車前後座、計程車及接駁車的適用規定', 1),
               ('body', '# 搭車前全車確認安全帶：臺灣汽車前後座、計程車及接駁車都要辨識規則', '# 搭車前確認安全帶：臺灣汽車前後座、計程車及接駁車的適用規定', 1)],
 'TW-01-003': [('question',
                '我知道臺灣住宅住警器安裝要分區選型，火災發生先避難119，且不能用住警器取代CO防護嗎？',
                '我知道臺灣住宅住警器安裝要分區選型，火災發生先避難119，且不能用住警器取代一氧化碳防護嗎？',
                1)],
 'TW-01-012': [('body', '交班時明確交接', '交班時明確說明由誰接手看顧', 1),
               ('body', '電話派遣員指示', '119派遣員的電話指示', 1),
               ('body', '立即119', '立即撥打119', 1),
               ('body', '按調度員指示', '依119派遣員指示', 1)],
 'TW-13-034': [('title', '臺灣草地與林地遇到蜱蟲：細尖鑷子移除、洗淨、留意發燒', '臺灣草地與林地遇到蜱蟲：用細尖鑷子移除、清潔叮咬處並留意發燒', 1),
               ('body', '# 臺灣草地與林地遇到蜱蟲：細尖鑷子移除、洗淨、留意發燒', '# 臺灣草地與林地遇到蜱蟲：用細尖鑷子移除、清潔叮咬處並留意發燒', 1)],
 'TW-13-047': [('title', '手指或腳趾斷離先止血撥119，斷離組織密封隔袋冰水冷藏', '手指或腳趾斷離先止血並撥119；斷離組織包好密封後再以冰水間接冷藏', 1),
               ('body', '# 手指或腳趾斷離先止血撥119，斷離組織密封隔袋冰水冷藏', '# 手指或腳趾斷離先止血並撥119；斷離組織包好密封後再以冰水間接冷藏', 1),
               ('question',
                '我已瞭解「手指或腳趾斷離先止血撥119，斷離組織密封隔袋冰水冷藏」的台灣緊急應變步驟、就醫時機與禁忌嗎？',
                '我已瞭解手指或腳趾斷離時先止血、撥119及保存斷離組織的步驟嗎？',
                1)],
 'TW-25-010': [('title', '亡者數位帳號走官方程序，帳號存取不等於手機解鎖', '亡者數位帳號依各平台程序申請；帳號存取不等於手機解鎖', 1),
               ('body', '# 亡者數位帳號走官方程序，帳號存取不等於手機解鎖', '# 亡者數位帳號依各平台程序申請；帳號存取不等於手機解鎖', 1),
               ('question',
                '已先釐清要保存的數位資料與官方申請資格，避免把解鎖或刪除當作唯一做法嗎？',
                '已先釐清要保存的數位資料與各平台申請條件，避免把解鎖或刪除當作唯一做法嗎？',
                1)],
 'TW-26-001': [('title', '平台替多位賣家收款、結算，先確認支付資格', '平台替多位賣家收款結算，先確認許可與登錄適用範圍', 1),
               ('body', '# 平台替多位賣家收款、結算，先確認支付資格', '# 平台替多位賣家收款結算，先確認許可與登錄適用範圍', 1),
               ('question',
                '已核對「平台替多位賣家收款、結算，先確認支付資格」的法域、適用對象、官方來源與時間條件嗎？',
                '已核對平台金流模式對應的電子支付許可與第三方支付登錄適用範圍嗎？',
                1)],
 'TW-26-004': [('title', '伺服器放哪裡，決定的是風險與適用規範，不是全部法律', '伺服器位置影響資料風險與適用規範，但不決定全部法律責任', 1),
               ('body', '# 伺服器放哪裡，決定的是風險與適用規範，不是全部法律', '# 伺服器位置影響資料風險與適用規範，但不決定全部法律責任', 1),
               ('question',
                '已核對「伺服器放哪裡，決定的是風險與適用規範，不是全部法律」的法域、適用對象、官方來源與時間條件嗎？',
                '已核對伺服器位置、資料風險與適用規範，並瞭解遠端存取及跨境傳輸等因素嗎？',
                1)],
 'TW-34-003': [('title', '使用布洛芬等非類固醇止痛藥前，先核對胃腎風險與其他用藥', '使用布洛芬等非類固醇抗發炎藥前，先確認胃腸、腎臟風險與其他用藥', 1),
               ('body', '# 使用布洛芬等非類固醇止痛藥前，先核對胃腎風險與其他用藥', '# 使用布洛芬等非類固醇抗發炎藥前，先確認胃腸、腎臟風險與其他用藥', 1),
               ('question',
                '使用布洛芬等非類固醇止痛藥前，我是否確認胃腸、腎臟病史和其他藥物的交互作用？',
                '使用布洛芬等非類固醇抗發炎藥前，我是否確認胃腸、腎臟病史和其他藥物的交互作用？',
                1)]}

# Reader surfaces are pinned to exact input/output hashes and exact replacements.
EXPECTED_SURFACE_EDITS = {'locales/zh-TW/book/ch01/README.md': ('cdeced6c7b95b01bebe296b6cc9b7e23fbf15f44a770397e215731e2f7454d2c',
                                       '9d01af48cad2364024d38ff3ca586f35c9fe9b8c9e5501a4fc9a2e5016157f46',
                                       [('全車安全帶：臺灣汽車、計程車與接駁車', '搭車前確認安全帶：臺灣汽車前後座、計程車及接駁車的適用規定', 1),
                                        ('公寓透天與租屋住警器、CO防護分流', '公寓、透天厝與租屋：住宅用火災警報器和一氧化碳警報器不能互相取代', 1),
                                        ('臺灣雨後野菇不採食與中毒急診分流', '雨後野菇不採不食：臺灣公園山區毒菇與中毒急救分流', 1),
                                        ('浴盆、溪海水域幼童防溺與叫叫伸拋划', '浴缸、澡盆及戶外水域幼童防溺：指定成人看顧與叫叫伸拋划', 1),
                                        ('器官不能用來交易換錢，合法活體捐贈須自主評估與長期照護', '器官不可買賣；活體腎臟捐贈須自由決定並經核定醫院評估', 1)]),
 'locales/zh-TW/book/ch13/README.md': ('424fd4167e8373c93cbb4d3506f5178dc5cc4418415e9176fdbf7d0ebab1bff4',
                                       '59441833e7f43f20d17b0185b753007547c8dcdba1ff80e54e85710defbc7536',
                                       [('手指或腳趾斷離先止血119，組織密封隔袋冰水冷藏', '手指或腳趾斷離先止血並撥119；斷離組織包好密封後再以冰水間接冷藏', 1),
                                        ('在臺灣遭遇性侵害：安全、113保護專線與醫療驗傷優先', '在臺灣遭遇性侵害：先確保安全，再尋求醫療與保護協助', 1),
                                        ('臺灣高山及高山旅遊：高山症惡化要安全下撤、立即求援', '臺灣登山與高山旅遊：高山症惡化要安全下撤、立即求援', 1),
                                        ('臺灣草地與林地遇到蜱蟲：細尖鑷子移除、洗淨、留意發燒', '臺灣草地與林地遇到蜱蟲：用細尖鑷子移除、清潔叮咬處並留意發燒', 1)]),
 'locales/zh-TW/book/ch21/README.md': ('859cd67df7d4b95211d2027a4ea86bc3829c7d3e369eb6efdb11a8e86ccc5d9b',
                                       '53cac1f2ef7572a6aceb5492c5766eeb97d5697b3ae927d2d38c5b442860ad70',
                                       [('境外醫療、後送與旅遊不便險分開核對，健保核退不是海外帳單全額支付',
                                         '境外醫療、後送與旅平險分開核對，健保核退不是海外帳單全額支付',
                                         1)]),
 'locales/zh-TW/book/ch25/README.md': ('b46904329dbdcb6fc480809cb4b17ae3a816bf4a4a44c94ff86405fa3c096597',
                                       'b2dfac635aebc0b58420108c616a0af8dc5a7f34409ebc69f546e91eb1b1398c',
                                       [('遺屬給付、勞退、商業保險與遺產分開申請及分配', '勞保、國保、勞退、保險金與遺產分開確認資格及期限', 1),
                                        ('亡者數位帳號走官方程序，帳號存取不等於手機解鎖', '亡者數位帳號依各平台程序申請；帳號存取不等於手機解鎖', 1)]),
 'locales/zh-TW/book/ch26/README.md': ('fccb1c0ac63df84eb2d616baa3f9806b109f97bfcf08309d0cbab6fdf04377da',
                                       '7e86e863ab468c3f68f76964aa8c511965520901d16514c1dfac053c24b3cf72',
                                       [('替他人收款再撥款，先確認支付業務資格', '平台替多位賣家收款結算，先確認許可與登錄適用範圍', 1),
                                        ('伺服器放哪裡，決定的是風險與適用規範，不是全部法律', '伺服器位置影響資料風險與適用規範，但不決定全部法律責任', 1)]),
 'locales/zh-TW/book/ch34/README.md': ('a63e788b97feefb83e6ea5450f708f405bcee1b052fa9bde754713257286c371',
                                       '229a08845b0b2e6423e9ef7690e2af9bff5b6dcd6f702ee8e077be7a74ab87ea',
                                       [('使用布洛芬等非類固醇止痛藥前，先核對胃腎風險與其他用藥',
                                         '使用布洛芬等非類固醇抗發炎藥前，先確認胃腸、腎臟風險與其他用藥',
                                         1)])}

def load_json(relative_path):
    return json.loads((ROOT / relative_path).read_text(encoding="utf-8"))


def git_bytes(revision, path):
    return subprocess.check_output(["git", "show", git_history.rewritten_git_object_spec(f"{revision}:{path}")], cwd=ROOT)


class ReaderLanguageCorrections20261204Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runtime = load_json("localization/tw-edition/runtime.json")
        cls.items = {item["id"]: item for item in cls.runtime["items"]}
        cls.register = load_json("localization/retroactive-review-register-20261019.json")

    def test_reader_copy_cleanups_replay_from_the_exact_prior_version(self):
        records = {
            row["id"]: row
            for row in self.register["reader_copy_cleanups"]
            if git_history.rewritten_revision(row.get("prior_revision")) == BASE_REVISION
            and row.get("transform") == "reader_copy_cleanup_v6"
        }
        self.assertEqual(set(records), set(ITEM_IDS))
        base_runtime = json.loads(git_bytes(
            BASE_REVISION, "localization/tw-edition/runtime.json"
        ))
        base_items = {item["id"]: item for item in base_runtime["items"]}
        for item_id in ITEM_IDS:
            with self.subTest(item_id=item_id):
                record = records[item_id]
                self.assertEqual(
                    record["edits"],
                    [
                        {"field": field, "from": old, "to": new, "occurrences": count}
                        for field, old, new, count in EXPECTED_CLEANUP_EDITS[item_id]
                    ],
                )
                previous = base_items[item_id]
                current = self.items[item_id]
                historical = [
                    (old, new, edge_record)
                    for old, new, edge_record in audit._historical_reader_copy_edges(ROOT, item_id)
                    if edge_record == record
                ]
                self.assertEqual(len(historical), 1)
                historical_previous, historical_current, _ = historical[0]
                self.assertEqual(historical_previous, previous)
                self.assertTrue(
                    audit.documented_reader_item_cleanup(
                        historical_previous, historical_current, record
                    )
                )
                self.assertEqual(
                    hashlib.sha256(historical_current["body"].encode("utf-8")).hexdigest(),
                    record["after_sha256"],
                )
                self.assertEqual(
                    audit._reader_fields_sha256(historical_current),
                    record["after_reader_sha256"],
                )
                self.assertEqual(
                    (ROOT / current["target_path"]).read_text(encoding="utf-8"),
                    current["body"],
                )
                body_sha = hashlib.sha256(current["body"].encode("utf-8")).hexdigest()
                review = load_json(f"localization/reviews/{item_id}.json")
                self.assertEqual(review["target_sha256"], body_sha)
                latest_cleanup = next(
                    row
                    for row in reversed(self.register["reader_copy_cleanups"])
                    if row["id"] == item_id
                )
                expected_cleanup = {
                    key: latest_cleanup[key]
                    for key in (
                        "transform", "before_sha256", "after_sha256",
                        "before_reader_sha256", "after_reader_sha256",
                    )
                }
                if review.get("reader_copy_cleanup") is not None:
                    self.assertEqual(review["reader_copy_cleanup"], expected_cleanup)
                else:
                    # A later substantive review supersedes the copy-only
                    # pointer. Its append-only record must preserve the exact
                    # prior review hash, while this cleanup remains verifiable
                    # from its immutable historical revision above.
                    current_review_sha = hashlib.sha256(
                        (ROOT / f"localization/reviews/{item_id}.json")
                        .read_bytes()
                    ).hexdigest()
                    latest_recheck = next(
                        row for row in reversed(self.register["substantive_rechecks"])
                        if row["id"] == item_id and row.get("after_sha256") == body_sha
                    )
                    self.assertEqual(latest_recheck["review_sha256"], current_review_sha)

    def test_navigation_edits_match_the_recorded_base_and_current_files(self):
        self.assertEqual(
            set(EXPECTED_SURFACE_EDITS),
            {
                "locales/zh-TW/book/ch01/README.md",
                "locales/zh-TW/book/ch13/README.md",
                "locales/zh-TW/book/ch21/README.md",
                "locales/zh-TW/book/ch25/README.md",
                "locales/zh-TW/book/ch26/README.md",
                "locales/zh-TW/book/ch34/README.md",
            },
        )
        for path, (before_sha256, after_sha256, edits) in EXPECTED_SURFACE_EDITS.items():
            with self.subTest(path=path):
                before = git_bytes(BASE_REVISION, path)
                after = git_bytes(SURFACE_SNAPSHOT_REVISION, path)
                self.assertEqual(hashlib.sha256(before).hexdigest(), before_sha256)
                self.assertEqual(hashlib.sha256(after).hexdigest(), after_sha256)
                before_text = before.decode("utf-8")
                expected = before_text
                for old, new, occurrences in edits:
                    self.assertEqual(occurrences, before_text.count(old))
                    expected = expected.replace(old, new, occurrences)
                    self.assertEqual(after.decode("utf-8").count(new), occurrences)
                self.assertEqual(after.decode("utf-8"), expected)

    def test_high_risk_and_updated_chapter_labels_match_taiwan_reader_language(self):
        expected = {
            "TW-01-001": "搭車前確認安全帶：臺灣汽車前後座、計程車及接駁車的適用規定",
            "TW-01-035": "器官不可買賣；活體腎臟捐贈須自由決定並經核定醫院評估",
            "TW-13-034": "臺灣草地與林地遇到蜱蟲：用細尖鑷子移除、清潔叮咬處並留意發燒",
            "TW-13-042": "在臺灣遭遇性侵害：先確保安全，再尋求醫療與保護協助",
            "TW-13-047": "手指或腳趾斷離先止血並撥119；斷離組織包好密封後再以冰水間接冷藏",
            "TW-21-004": "境外醫療、後送與旅平險分開核對，健保核退不是海外帳單全額支付",
            "TW-25-009": "勞保、國保、勞退、保險金與遺產分開確認資格及期限",
            "TW-25-010": "亡者數位帳號依各平台程序申請；帳號存取不等於手機解鎖",
            "TW-26-001": "平台替多位賣家收款結算，先確認許可與登錄適用範圍",
            "TW-26-004": "伺服器位置影響資料風險與適用規範，但不決定全部法律責任",
            "TW-34-003": "使用布洛芬等非類固醇抗發炎藥前，先確認胃腸、腎臟風險與其他用藥",
        }
        for item_id, title in expected.items():
            with self.subTest(item_id=item_id):
                self.assertEqual(self.items[item_id]["title"], title)


if __name__ == "__main__":
    unittest.main()
