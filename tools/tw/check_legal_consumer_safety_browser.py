"""生活法律與財產風險的閱讀呈現。"""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_legal_consumer_safety_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item["id"]: item for item in runtime["items"]}
    sources = {source["id"]: source for source in runtime["sources"]}
    keys = ('TW-09-005', 'TW-09-006', 'TW-09-007', 'TW-09-012', 'TW-09-021', 'TW-09-022')
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html", (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in keys:
                article = page.locator("#" + key)
                assert article.count() == 1, (target, key)
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block["text"]) in article.text_content(), (target, key)
                for sid in items[key]["source_ids"]:
                    assert article.locator("a").evaluate_all("(xs,u)=>xs.some(a=>a.href===u)", sources[sid]["url"]), (key, sid)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), target
        page.goto(url + "selfcheck.html", wait_until="domcontentloaded")
        page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
        for key in keys:
            page.locator("#q").fill(items[key]["title"])
            assert page.locator("#" + key).count() == 1, key
        page.locator("#reset").click()
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["生活法律與財產風險六篇已核對桌機、手機、自查與離線正文及來源。"]
