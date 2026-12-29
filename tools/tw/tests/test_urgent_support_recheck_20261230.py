"""勞動給付、欠薪、法律扶助及社會救助的實質再審。"""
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


class UrgentSupportRecheckTests(unittest.TestCase):
    def test_review_and_reader_contracts(self):
        runtime = validate_runtime()
        items = {i['id']: i for i in runtime['items']}
        manifest = {i['id']: i for i in read('localization/manifest.json')['entries']}
        sources = {s['id']: s for s in runtime['sources']}
        rows = read('localization/retroactive-review-register-20261019.json')['substantive_rechecks']
        for key in ('TW-07-001', 'TW-07-002', 'TW-07-003', 'TW-07-007'):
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
                bundle = ROOT / row['source_bundle_path']
                self.assertEqual(hashlib.sha256(bundle.read_bytes()).hexdigest(), row['source_bundle_sha256'])
                audit.validate_recheck_history(ROOT, row, item)

    def test_dates_limits_and_routes(self):
        items = {i['id']: i['body'] for i in validate_runtime()['items']}
        for key, phrases in {
            'TW-07-001': ('2026年12月2日', '2027年1月1日', '第8日', '第15日', '第24條', '第25條', '15日內'),
            'TW-07-002': ('29,714件', '10,049件', '9,669件', '共同推定代表人', '支付命令'),
            'TW-07-003': ('20分鐘', '30分鐘', '7萬元', '300萬元', '2027年1月1日', '專案門檻不適用所有案件'),
            'TW-07-007': ('21,399元', '837萬元', '法定所得基準', '183日', '並非當季新申請數', '季末'),
        }.items():
            for phrase in phrases:
                with self.subTest(key=key, phrase=phrase):
                    self.assertIn(phrase, items[key])
        self.assertFalse(publication_report()['publication_ready'])


if __name__ == '__main__':
    unittest.main()
