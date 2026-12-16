"""Isolated production-build tests. Never navigate to external sources."""
import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

KEY = "gzq-research-v3"
OLD = "global-tech-reading-v1"
PAYLOAD = '<img src=x onerror="window.injected=1"><script>window.injected=1</script>'
LINK = "https://example.org/manual"


def serve(route):
    if route.request.url.startswith("https://test.invalid/"):
        name = route.request.url.removeprefix("https://test.invalid/")
        route.fulfill(path=Path("dist") / (name or "index.html"))
    else:
        route.abort()


def check(browser, width):
    errors, dialogs = [], []

    def fresh():
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.set_default_timeout(6000)
        page.route("**/*", serve)
        page.on("pageerror", lambda err: errors.append(str(err)))
        page.on("dialog", lambda d: (dialogs.append(d.message), d.accept()))
        page.goto("https://test.invalid/")
        return page

    page = fresh()

    def click(name):
        page.get_by_role("button", name=name, exact=True).first.click()

    def fill(**values):
        for field, value in values.items():
            page.fill(f'#inputs [name="{field}"]', value)

    def data():
        return page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))", KEY)

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.evaluate("!editor.open || editor.scrollWidth<=editor.clientWidth")

    def upload(content):
        page.set_input_files("#backup", {
            "name": "test.json", "mimeType": "application/json", "buffer": content
        })

    def restore(content):
        with page.expect_navigation():
            upload(content)
        page.wait_for_selector("#manual")

    def invalid(content):
        before = page.evaluate("JSON.stringify(localStorage)")
        count = len(dialogs)
        upload(content)
        for _ in range(60):
            if len(dialogs) > count:
                break
            page.wait_for_timeout(50)
        assert len(dialogs) > count
        assert before == page.evaluate("JSON.stringify(localStorage)")

    fits()
    click("信源管理")
    assert page.locator(".source-grid article").count() == len(json.loads(Path("sources.json").read_text()))
    fits()
    click("资讯大厅")
    click("＋ 手动录入资讯")
    fits()
    fill(title="Test Original", source="Test source", notes=PAYLOAD, link="javascript:alert(1)")
    click("保存")
    assert page.inner_text("#form-error")
    fill(link=page.locator(".news-link").first.evaluate("a=>a.href"))
    click("保存")
    assert "已存在" in page.inner_text("#form-error")
    fill(link=LINK)
    with page.expect_navigation():
        click("保存")
    card = page.locator(".news-card").first
    assert card.locator(".news-title").inner_text() == "Test Original"
    assert data()["articles"][0]["published"] == ""
    assert PAYLOAD in card.inner_text()
    click("整理中文")
    fill(title_zh="本地资料")
    click("保存")
    assert "待整理" in card.inner_text()
    click("整理中文")
    fill(title_zh="中文测试", summary_zh="隔离样本")
    click("保存")
    click("☆ 收藏")
    page.reload()
    assert "隔离样本" in card.inner_text()
    for term in ["中文测试", "Test Original", "隔离样本"]:
        page.fill("#search-input", term)
        assert page.locator(".news-card:visible").count() == 1
    page.select_option("#organized", "pending")
    assert not card.is_visible()
    page.select_option("#organized", "done")
    assert card.is_visible()
    click("加入选题")
    fits()
    assert page.input_value('[name="research_notes"]') == PAYLOAD
    fill(source_links=LINK+"\nhttps://example.org/second", risk_notes=PAYLOAD)
    click("保存")
    assert "未评分" in page.inner_text("#topics")
    assert len(data()["topics"][0]["source_links"]) == 2
    assert data()["topics"][0]["status"] == "待研究"
    click("资讯大厅")
    click("加入选题")
    assert "已关联" in page.inner_text("#editor-title")
    page.select_option('[name="choice"]', "new")
    click("保存")
    click("保存")
    assert "同名" in page.inner_text("#form-error")
    fill(title="不同角度")
    click("保存")
    assert len(data()["topics"]) == 2
    click("＋ 新建选题")
    fill(title="人工测试", source_links="https://example.org/new", key_facts="事实测试")
    nums = page.locator('#inputs input[type=number]')
    nums.first.fill("25")
    click("保存")
    assert page.inner_text("#form-error")
    for i, val in enumerate([25, 25, 20, 15, 15]):
        nums.nth(i).fill(str(val))
    click("保存")
    page.select_option("#sort", "score")
    assert "100 / 100" in page.locator("#topics article").first.inner_text()
    assert data()["topics"][-1]["status"] == "待研究"
    for status in ["研究中", "待创作", "待发布", "已发布", "已归档", "待研究"]:
        click("编辑选题")
        page.select_option('[name="status"]', status)
        fill(business_model="更新记录")
        click("保存")
        assert data()["topics"][-1]["status"] == status
        page.select_option("#topic-status", status)
        assert "人工测试" in page.inner_text("#topics")
    page.fill("#topic-search", "事实测试")
    assert page.locator("#topics article").count() == 1
    click("归档")
    assert page.locator("#topics article").count() == 0
    page.select_option("#topic-status", "已归档")
    assert page.locator("#topics article").count() == 1
    fits()
    with page.expect_download() as download:
        click("导出备份")
    backup = download.value.path().read_bytes()
    assert json.loads(backup) == data()
    assert not page.evaluate("window.injected")
    assert not page.locator("article img, article script").count()
    page.close()

    page = fresh()
    restore(backup)
    assert data() == json.loads(backup)
    assert page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))", OLD)[LINK]["saved"]
    invalid(backup)
    assert "跳过重复" in dialogs[-1]
    for bad in [b"not json", b'{"version":4,"topics":[]}', b" " * (4194304+1)]:
        invalid(bad)
    sample = json.loads(Path("examples/topics-test.json").read_text())
    item = sample["topics"][0]
    item.update(topic_id="T001", title=PAYLOAD, status="待发布")
    restore(json.dumps(sample).encode())
    assert data()["topics"][-1] == item
    item["title"] = "冲突记录"
    invalid(json.dumps(sample).encode())
    assert data()["topics"][-1]["title"] == PAYLOAD
    item.update(topic_id="T002", source_links=["javascript:alert(1)"])
    invalid(json.dumps(sample).encode())
    click("选题工作台")
    page.fill("#topic-search", "T001")
    assert PAYLOAD in page.inner_text("#topics")
    assert not page.evaluate("window.injected")
    click("删除")
    assert "确认删除" in dialogs[-1] and len(data()["topics"]) == 3
    click("资讯大厅")
    click("整理中文")
    click("清除人工整理")
    assert not data()["notes"] and "Test Original" in page.locator(".news-card").first.inner_text()
    assert not errors, errors
    page.close()
    print(width, "workspace passed", flush=True)


with sync_playwright() as pw:
    chromium = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in (1280, 390, 320):
        check(chromium, width)
    chromium.close()
