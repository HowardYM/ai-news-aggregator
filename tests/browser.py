"""Run with Python Playwright and system Chromium after npm run build."""
import json
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright

root = Path("dist")
data = json.loads((root / "data/news.json").read_text())
key = "global-tech-reading-v1"


def serve(route):
    path = route.request.url.removeprefix("https://test.invalid/")
    route.fulfill(path=root / (path or "index.html"))


with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in [1280, 390, 320]:
        page = browser.new_page(viewport={"width": width, "height": 844})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.route("https://test.invalid/**", serve)
        page.goto("https://test.invalid/")
        cards = page.locator(".news-card")
        visible = page.locator(".news-card:visible")
        assert cards.count() == data["total"]
        assert page.locator(".news-link").evaluate_all(
            "links=>links.map(a=>a.getAttribute('href'))"
        ) == [item["link"] for item in data["items"]]
        page.locator("summary").click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.locator(".feed-list li").count() == sum(
            s["enabled"] and s["method"] != "manual"
            for s in json.loads(Path("sources.json").read_text())
        )
        for button in page.locator(".category-button").all():
            button.click()
            topic = button.get_attribute("data-category")
            expected = cards.count() if topic == "全部资讯" else page.locator(
                f'.news-card[data-category="{topic}"]'
            ).count()
            assert visible.count() == expected
            assert page.locator("#empty-message").is_visible() == (expected == 0)
        page.locator(".category-button").first.click()
        for tag in ["模型更新", "产品应用", "芯片算力", "政策监管", "行业动态"]:
            page.select_option("#tag-select", tag)
            assert visible.count() == page.locator(f'.news-card[data-tag="{tag}"]').count()
        page.select_option("#tag-select", "all")
        card = cards.first
        link = card.locator("a").evaluate("a=>a.href")
        page.evaluate("([k,l])=>localStorage.setItem(k, JSON.stringify({[l]:{saved:true}}))", [key, link])
        page.reload()
        page.select_option("#reading-filter", "saved")
        assert visible.count() == 1
        page.locator('.category-button[data-category="' + card.get_attribute("data-category") + '"]').click()
        page.select_option("#tag-select", card.get_attribute("data-tag"))
        page.select_option("#source-select", card.get_attribute("data-source"))
        page.fill("#search-input", card.locator("h3").inner_text()[:8])
        assert visible.count() == 1
        page.fill("#search-input", "zz-no-match-zz")
        assert not visible.count()
        page.fill("#search-input", "")
        card.get_by_text("标记已读", exact=True).click()
        card.get_by_text("✓ 已读", exact=True).click()
        card.get_by_text("标记已发布", exact=True).click()
        page.reload()
        for status in ["posted", "read", "saved"]:
            page.select_option("#reading-filter", status)
            assert visible.count() == 1
        card.get_by_text("★ 已收藏", exact=True).click()
        assert visible.count() == 0
        page.select_option("#reading-filter", "unread")
        assert visible.count() == data["total"] - 1
        assert not errors, errors
        print(width, "passed", flush=True)
        page.close()
    browser.close()
