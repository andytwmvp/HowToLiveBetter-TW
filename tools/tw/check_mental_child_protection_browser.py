"""Verify the published mental health and child protection articles in each reader."""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_mental_child_protection_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {i['id']: i for i in runtime['items']}
    sources = {s['id']: s for s in runtime['sources']}
    ids = ('TW-33-003', 'TW-30-019', 'TW-30-018', 'TW-27-016')
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({'width': width, 'height': height})
        for target in (url+'index.html', url+'selfcheck.html', (ROOT/'dist/HowToLiveBetter-TW.html').as_uri()):
            page.goto(target, wait_until='domcontentloaded')
            page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
            for key in ids:
                article = page.locator('#'+key)
                assert article.count() == 1, (target, key)
                assert items[key]['title'] in article.inner_text()
                rendered = article.text_content()
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block['text']) in rendered, (target, key, block['text'][:50])
                for sid in items[key]['source_ids']:
                    assert article.locator('a').evaluate_all('(xs,u)=>xs.some(a=>a.href===u)', sources[sid]['url']), (key, sid)
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), target
        page.goto(url+'selfcheck.html#TW-33-003', wait_until='domcontentloaded')
        page.wait_for_function('window.TWRuntime && window.TWRuntime.ready')
        button = page.locator('#TW-33-003 .seg button.yes')
        button.click()
        assert button.get_attribute('aria-pressed') == 'true'
        for key, query in zip(ids, ('緊急安置', '不當碰觸', '封閉管教', '產後安排兩次健康照護')):
            page.locator('#q').fill(query)
            assert page.locator('#'+key).count() == 1, (key, query)
        page.locator('#reset').click()
    page.set_viewport_size({'width': 1440, 'height': 1000})
    return ['四篇精神醫療、兒少保護與產後照護內容於桌機、手機、閱讀、自查及離線全文與來源一致；搜尋及自查互動通過，未驗證專業簽證。']
