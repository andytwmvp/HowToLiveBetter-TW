"""核對身心障礙就業、稅務與教育文章在各閱讀出口的正文、來源與搜尋。"""
from review_contract import ROOT, validate_runtime
from body_renderer import body_blocks, reader_visible_text


def check_disability_employment_education_browser(page, context, url, review):
    runtime = validate_runtime()
    items = {item["id"]: item for item in runtime["items"]}
    sources = {source["id"]: source for source in runtime["sources"]}
    queries = {
        "TW-33-010": "求職或工作遇到障礙，可以提出合理調整需求",
        "TW-33-011": "申報身心障礙特別扣除額先確認所得年度",
        "TW-33-013": "身心障礙考生依簡章申請考試服務",
        "TW-33-014": "身心障礙學生入學與在家教育先洽學校",
    }
    for width, height in ((1440, 1000), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for target in (url + "index.html", url + "selfcheck.html", (ROOT / "dist/HowToLiveBetter-TW.html").as_uri()):
            page.goto(target, wait_until="domcontentloaded")
            page.wait_for_function("window.TWRuntime && window.TWRuntime.ready")
            for key in queries:
                article = page.locator("#" + key)
                assert article.count() == 1, (target, key)
                assert items[key]["title"] in article.inner_text()
                rendered = article.text_content()
                for block in body_blocks(items[key]):
                    assert reader_visible_text(block["text"]) in rendered, (target, key, block["text"][:50])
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
    return ["四篇身心障礙就業、稅務與教育文章已核對桌機、手機、自查與離線正文及來源。"]
