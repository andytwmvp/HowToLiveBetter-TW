"""求職、輔具及證件再審的來源、程序與歷史契約。"""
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


class JobAccessRecheckTests(unittest.TestCase):
    def test_history_sources_and_reader(self):
        runtime = validate_runtime()
        items = {i['id']: i for i in runtime['items']}
        sources = {s['id']: s for s in runtime['sources']}
        manifest = {i['id']: i for i in read('localization/manifest.json')['entries']}
        rows = read('localization/retroactive-review-register-20261019.json')['substantive_rechecks']
        for key in ('TW-07-005', 'TW-07-008', 'TW-07-011', 'TW-07-012'):
            with self.subTest(key=key):
                row = next(r for r in reversed(rows) if r['id'] == key)
                item = items[key]
                review = read('localization/reviews/' + key + '.json')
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
        self.assertFalse(publication_report()['publication_ready'])

    def test_procedures_and_denominators(self):
        items = {i['id']: i['body'] for i in validate_runtime()['items']}
        for key, phrases in {
            'TW-07-005': ('5%', '八成', '1,911名', '54,996名', '3.47%', '個人受害機率'),
            'TW-07-008': ('183日', '75%', '50%', '9個工作日', '10日', '6個月', '15日', '自行請款'),
            'TW-07-011': ('未滿14歲', '當事人仍須到場', '1996', '200元', '新證補發後才失效'),
            'TW-07-012': ('2024年12月17日', '列冊輔導', '約3,000名', '雇主', '失業率'),
        }.items():
            for phrase in phrases:
                self.assertIn(phrase, items[key])


if __name__ == '__main__':
    unittest.main()
