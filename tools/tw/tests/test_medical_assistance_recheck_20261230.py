"""社福與健保權益再審的正文、來源及歷史契約。"""
import hashlib
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from review_contract import ROOT, validate_runtime, publication_report
import retroactive_audit as audit


def read(path):
    return json.loads((ROOT / path).read_text())


class MedicalAssistanceRecheckTests(unittest.TestCase):
    def test_review_and_reader_contracts(self):
        runtime = validate_runtime()
        items = {i['id']: i for i in runtime['items']}
        manifest = {i['id']: i for i in read('localization/manifest.json')['entries']}
        sources = {s['id']: s for s in runtime['sources']}
        rows = read('localization/retroactive-review-register-20261019.json')['substantive_rechecks']
        for key in ('TW-07-004', 'TW-07-006', 'TW-07-009', 'TW-07-010'):
            with self.subTest(key=key):
                row = next(r for r in reversed(rows) if r['id'] == key)
                item = items[key]
                review = read('localization/reviews/' + key + '.json')
                self.assertEqual(item['reviewed_at'], '2026-12-30')
                self.assertEqual(item['body'], (ROOT / item['target_path']).read_text())
                self.assertEqual(hashlib.sha256(item['body'].encode()).hexdigest(), row['after_sha256'])
                self.assertEqual(item['source_ids'], manifest[key]['sources'])
                self.assertEqual(row['source_checks'], review['source_checks'])
                self.assertEqual({sources[s]['url'] for s in item['source_ids']},
                                 {c['url'] for c in review['source_checks']})
                self.assertFalse(review['professional_review']['obtained'])
                self.assertEqual(hashlib.sha256((ROOT / row['source_bundle_path']).read_bytes()).hexdigest(),
                                 row['source_bundle_sha256'])
                audit.validate_recheck_history(ROOT, row, item)

    def test_routes_and_limits(self):
        items = {i['id']: i['body'] for i in validate_runtime()['items']}
        for key, phrases in {
            'TW-07-004': ('不願接受安置', '列冊', '110', '119', '2,991人'),
            'TW-07-006': ('便利商店', '社會工作人員評估', '核定後起算', '預期效益'),
            'TW-07-009': ('無一定雇主', '2,000元', '10日內', '不含例假日', '6個月'),
            'TW-07-010': ('6個月內', '確定診斷', '第18條', '單價', '部分負擔'),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key])
        self.assertFalse(publication_report()['publication_ready'])


if __name__ == '__main__':
    unittest.main()
