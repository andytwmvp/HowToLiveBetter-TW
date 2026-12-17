"""核對血脂用藥及活動急症再審在各閱讀出口的呈現。"""
from review_contract import ROOT, validate_runtime


def check_lipid_exercise_safety_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item['id']: item for item in runtime['items']}
    sources = {source['id']: source for source in runtime['sources']}
    ids = ('TW-02-012', 'TW-02-014', 'TW-02-015', 'TW-02-016')
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({'width': width, 'height': height})
        for target in (url + 'index.html', url + 'selfcheck.html',
                       (ROOT / 'dist/HowToLiveBetter-TW.html').as_uri()):
            page.goto(target, wait_until='domcontentloaded')
            page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
            for key in ids:
                article = page.locator('#' + key)
                assert article.count() == 1 and items[key]['title'] in article.inner_text(), (target, key)
                for source_id in items[key]['source_ids']:
                    assert article.locator('a').evaluate_all(
                        '(xs, u) => xs.some(a => a.href === u)', sources[source_id]['url']
                    ), (target, key, source_id)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), target
        page.goto(url + 'selfcheck.html#TW-02-012', wait_until='domcontentloaded')
        page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
        button = page.locator('#TW-02-012 .seg button.yes')
        button.click()
        assert button.get_attribute('aria-pressed') == 'true'
        page.locator('#q').fill('茶色尿')
        assert page.locator('#TW-02-012').count() == 1
        page.locator('#reset').click()
        page.locator('#q').fill('胸口壓迫')
        for key in ids[1:]:
            assert page.locator('#' + key).count() == 1
        page.screenshot(path=str(review / f'lipid-exercise-safety-{width}.png'), animations='disabled')
    page.set_viewport_size({'width': 1440, 'height': 1000})
    return ['血脂用藥及活動急症四篇於桌機、手機、閱讀、自查與離線的正文標題及來源一致；搜尋、自查及無水平溢出通過。']
