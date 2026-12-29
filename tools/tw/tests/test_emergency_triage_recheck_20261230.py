"""急症分流再審的正文、來源與歷史契約。"""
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


class EmergencyTriageRecheckTests(unittest.TestCase):
    def test_current_review_and_history(self):
        runtime = validate_runtime()
        items = {i['id']: i for i in runtime['items']}
        sources = {s['id']: s for s in runtime['sources']}
        manifest = {e['id']: e for e in read('localization/manifest.json')['entries']}
        rows = read('localization/retroactive-review-register-20261019.json')['substantive_rechecks']
        for key in ('TW-13-003', 'TW-13-007', 'TW-13-019', 'TW-13-020'):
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
                audit.validate_recheck_history(ROOT, row, item)
        self.assertFalse(publication_report()['publication_ready'])

    def test_urgent_actions_and_evidence_limits(self):
        bodies = {i['id']: i['body'] for i in validate_runtime()['items']}
        for key, terms in {
            'TW-13-003': ('症狀就算很快消失', '最後一次確認', '抗凝血藥', '立即打119', '不要自行給阿斯匹靈'),
            'TW-13-007': ('沒有明顯胸痛', '不要等症狀持續滿十五分鐘', '持續已久的疲倦', 'AED', '胃藥'),
            'TW-13-019': ('撤離優先', '不要折返', '可能懷孕', '血氧機的讀數正常不能排除', '22件'),
            'TW-13-020': ('禁止自行催吐', '不要自行服用活性碳', '02-2871-7121', '2,470名', '不能當成2026年全國發生率'),
        }.items():
            for term in terms:
                self.assertIn(term, bodies[key], key)


if __name__ == '__main__':
    unittest.main()
