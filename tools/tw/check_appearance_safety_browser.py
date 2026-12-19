"""Verify appearance safety articles in online and offline readers."""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_appearance_safety_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item['id']: item for item in runtime['items']}
    sources = {source['id']: source for source in runtime['sources']}
    ids = ('TW-28-004', 'TW-28-005', 'TW-28-008', 'TW-28-009', 'TW-28-010')
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({'width': width, 'height': height})
        for target in (url + 'index.html', url + 'selfcheck.html', (ROOT / 'dist/HowToLiveBetter-TW.html').as_uri()):
            page.goto(target, wait_until='domcontentloaded')
            page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
            for key in ids:
                article = page.locator('#' + key)
                assert article.count() == 1, (target, key)
                assert items[key]['title'] in article.inner_text()
                rendered = article.text_content()
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block['text']) in rendered, (target, key, block['text'][:50])
                for sid in items[key]['source_ids']:
                    assert article.locator('a').evaluate_all('(xs,u)=>xs.some(a=>a.href===u)', sources[sid]['url']), (key, sid)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), target
        page.goto(url + 'selfcheck.html#TW-28-004', wait_until='domcontentloaded')
        page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
        button = page.locator('#TW-28-004 .seg button.yes')
        button.click()
        assert button.get_attribute('aria-pressed') == 'true'
        for key, query in zip(ids, ('減重食品', '增肌類固醇', '外貌困擾', '齒顎矯正', '美白化粧品')):
            page.locator('#q').fill(query)
            assert page.locator('#' + key).count() == 1, (key, query)
        page.locator('#reset').click()
    page.set_viewport_size({'width': 1440, 'height': 1000})
    return ['五篇體重管理與外貌安全文章已核對桌機、手機、自查及離線正文、來源與搜尋互動。']
