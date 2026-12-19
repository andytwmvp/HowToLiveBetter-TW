"""Verify weight and aesthetics articles in online and offline readers."""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_weight_aesthetics_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item['id']: item for item in runtime['items']}
    sources = {source['id']: source for source in runtime['sources']}
    ids = ('TW-28-001', 'TW-28-002', 'TW-28-003', 'TW-28-006')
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
        page.goto(url + 'selfcheck.html#TW-28-002', wait_until='domcontentloaded')
        page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
        button = page.locator('#TW-28-002 .seg button.yes')
        button.click()
        assert button.get_attribute('aria-pressed') == 'true'
        for key, query in zip(ids, ('極端節食', '美容醫學查詢', '臉部填充', '減重藥物')):
            page.locator('#q').fill(query)
            assert page.locator('#' + key).count() == 1, (key, query)
        page.locator('#reset').click()
    page.set_viewport_size({'width': 1440, 'height': 1000})
    return ['四篇體重管理與美容醫學文章已核對桌機、手機、自查及離線正文、來源與搜尋互動。']
