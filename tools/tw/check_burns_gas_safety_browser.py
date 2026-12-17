"""核對燒燙傷與燃氣安全內容的閱讀及自我檢視出口。"""
from review_contract import ROOT, validate_runtime


def check_burns_gas_safety_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item["id"]: item for item in runtime["items"]}
    sources = {source["id"]: source for source in runtime["sources"]}
    ids = ("TW-02-029", "TW-02-030", "TW-02-042")
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html",
                       (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in ids:
                article = page.locator("#" + key)
                assert article.count() == 1 and items[key]["title"] in article.inner_text(), (target, key)
                for source_id in items[key]["source_ids"]:
                    assert article.locator("a").evaluate_all(
                        "(xs, u) => xs.some(a => a.href === u)", sources[source_id]["url"]
                    ), (target, key, source_id)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), target
        page.goto(url + "selfcheck.html#TW-02-030", wait_until="domcontentloaded")
        page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
        button = page.locator("#TW-02-030 .seg button.yes")
        button.click()
        assert button.get_attribute("aria-pressed") == "true"
        page.locator("#q").fill("熱飲")
        assert page.locator("#TW-02-030").count() == 1
        page.locator("#reset").click()
        page.locator("#q").fill("一氧化碳")
        assert page.locator("#TW-02-029").count() == 1
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["燒燙傷與燃氣安全三篇在桌機、手機、自查與離線的標題、來源及搜尋一致。"]
