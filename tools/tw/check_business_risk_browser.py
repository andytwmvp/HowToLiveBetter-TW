"""核對創業與公司責任文章在閱讀出口的呈現。"""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_business_risk_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item["id"]: item for item in runtime["items"]}
    sources = {source["id"]: source for source in runtime["sources"]}
    queries = {
        "TW-12-015": "收取定金與約定違約金前先寫清楚",
        "TW-12-023": "停止營業後確認解散、清算與稅務申報",
        "TW-12-026": "向親友籌資仍須確認金融法規",
        "TW-12-027": "租店面前查清土地與建物能否營業",
    }
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html", (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in queries:
                article = page.locator("#" + key)
                assert article.count() == 1, (target, key)
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block["text"]) in article.text_content(), (target, key)
                for sid in items[key]["source_ids"]:
                    assert article.locator("a").evaluate_all("(xs,u)=>xs.some(a=>a.href===u)", sources[sid]["url"]), (key, sid)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1"), target
        page.goto(url + "selfcheck.html", wait_until="domcontentloaded")
        page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
        for key, query in queries.items():
            page.locator("#q").fill(query)
            assert page.locator("#" + key).count() == 1, (key, query)
        page.locator("#reset").click()
    page.set_viewport_size({"width": 1440, "height": 1000})
    return ["四篇創業契約、退場、籌資與場所文章已核對桌機、手機、自查及離線正文與來源。"]
