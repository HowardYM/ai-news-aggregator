"""Run a local, isolated migration, review, export and publication cycle."""
import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "https://test.invalid/"
OLD = "gzq-research-v1"
KEY = "gzq-research-v2"
READING = "global-tech-reading-v1"
PAYLOAD = '<img src=x onerror="window.injected=1">'


def serve(route):
    if not route.request.url.startswith(URL):
        return route.abort()
    route.fulfill(path=Path("dist") / (route.request.url[len(URL):] or "index.html"))


def check(browser, width):
    errors = []

    def fresh():
        p = browser.new_page(viewport={"width": width, "height": 800},
                             timezone_id="Asia/Shanghai", has_touch=width < 600)
        p.context.grant_permissions(["clipboard-read", "clipboard-write"], origin=URL[:-1])
        p.route("**/*", serve)
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on("dialog", lambda d: d.accept())
        p.set_default_timeout(6000)
        p.goto(URL)
        return p

    page = fresh()

    def press(name):
        page.get_by_role("button", name=name, exact=True).click()

    def label(text):
        return page.get_by_label(text, exact=True)

    def toggle(text):
        page.locator("summary").filter(has_text=text).first.click()

    def fits():
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert page.evaluate("!editor.open || editor.scrollWidth <= editor.clientWidth")

    def data():
        return page.evaluate("(k)=>JSON.parse(localStorage.getItem(k))", KEY)

    old = json.loads(Path("examples/topics-v1-test.json").read_text())
    old.update(articles=[], notes=[], reading={})
    old["topics"][0]["source_links"].append("https://example.net/second")
    old_text = json.dumps(old)
    page.evaluate("([k,v,r])=>{localStorage.setItem(k,v);localStorage.setItem(r,"
                  "JSON.stringify({'https://example.org/test':{saved:true}}))}", [OLD, old_text, READING])
    page.reload()
    assert data() is None
    press("选题工作台")
    assert "核查：未核查" in page.inner_text("#topics")
    press("编辑选题")
    page.fill('[name="key_facts"]', "虚构测试数据")
    label("内容生产进度").select_option("已定时")
    toggle("信源核查")
    for i, host in enumerate(["example.org", "example.net"]):
        toggle(host)
        box = page.locator("#inputs details details[open]").last
        box.get_by_label("来源名称").fill("测试来源" + str(i))
        box.get_by_label("来源类型").select_option("其他资料")
        box.get_by_label("核查日期").fill("2026-01-02")
        box.get_by_label("核查状态").select_option("存在疑问" if i else "已核查")
        box.get_by_text("＋ 添加事实或说法", exact=True).click()
        box.get_by_label("核心事实或数据名称").fill("样例指标")
        box.get_by_label("信息性质").select_option("估算" if i else "事实")
        box.get_by_label("来源说法或相互矛盾的数据").fill("B" if i else "A")
        box.get_by_label("版权及使用限制").fill(PAYLOAD)
        fits()
        box.locator("summary").first.click()
    label("待核实事项").fill("存在矛盾")
    toggle("发布记录 ·")
    for i in range(2):
        press("＋ 添加发布记录")
        pub = page.locator("#inputs .record details[open]").last
        pub.get_by_label("发布平台").fill("测试平台" if i else "微信公众号")
        pub.get_by_label("发布状态").select_option("已入草稿箱" if i else "已定时")
        if not i:
            pub.get_by_label("计划发布时间").fill("2025-01-01T10:00")
            pub.get_by_label("阅读量").fill("0")
        fits()
    press("保存")
    assert page.evaluate("(k)=>localStorage.getItem(k)", OLD) == old_text
    assert data()["reading"]["https://example.org/test"]["saved"]
    t = data()["topics"][0]
    assert t["topic_id"] == old["topics"][0]["topic_id"]
    assert t["production"] == "已定时" and t["status"] == "待研究"
    assert t["publications"][0]["published_at"] == ""
    assert t["publications"][1]["status"] == "已入草稿箱"
    assert "核查：存在疑问" in page.inner_text("#topics")
    toggle("研究详情与发布记录")
    body = page.inner_text("#topics")
    for text in ["阅读量 0", "分享量 未统计", "新增关注数 未统计", "样例指标 · A", "样例指标 · B"]:
        assert text in body
    press("复制研究资料")
    page.wait_for_function("document.body.innerText.includes('研究资料已复制')")
    copied = page.evaluate("navigator.clipboard.readText()")
    with page.expect_download() as download:
        press("下载 Markdown")
    md = download.value.path().read_text()
    assert md == copied and "风险及版权备注" in md and "存在疑问" in md and "补充信源" in md
    assert "待补充" in md and PAYLOAD in md
    page.evaluate("Object.defineProperty(navigator, 'clipboard', {value:undefined})")
    press("复制研究资料")
    assert label("手动复制研究资料").input_value() == md
    fits()
    assert not page.evaluate("window.injected")
    press("编辑选题")
    toggle("信源核查")
    label("整体确认").select_option(index=1)
    press("保存")
    assert "整体确认" in page.inner_text("#form-error")
    toggle("测试来源1")
    page.locator("details[open] > label:visible").filter(has_text="核查状态").locator("select").select_option("已核查")
    label("待核实事项").fill("")
    label("整体确认").select_option(index=1)
    toggle("发布记录 ·")
    toggle("微信公众号 · 已定时")
    page.locator("#inputs .record details[open]").get_by_label("实际发表时间").fill("2025-01-02T11:00")
    page.locator("#inputs .record details[open]").get_by_label("发布状态").select_option("已发表")
    press("保存")
    assert "核查：已核查" in page.inner_text("#topics")
    row = data()["topics"][0]["publications"][0]
    assert row["scheduled_at"] == "2025-01-01T02:00:00.000Z"
    assert row["published_at"] == "2025-01-02T03:00:00.000Z"
    page.select_option("#production","已定时")
    page.select_option("#platform","微信公众号")
    page.fill("#release-day","2025-01-02")
    assert page.locator("#topics article").count() == 1
    page.select_option("#time-field","scheduled_at")
    assert page.locator("#topics article").count() == 0
    page.fill("#release-day","2025-01-01")
    assert page.locator("#topics article").count() == 1
    page.select_option("#platform","测试平台")
    assert page.locator("#topics article").count() == 0
    page.fill("#release-day","")
    for stage in ["尚未制作", "制作中", "成品完成", "已入草稿箱", "已定时", "已发表", "已取消发布"]:
        press("编辑选题")
        label("内容生产进度").select_option(stage)
        press("保存")
        current = data()["topics"][0]
        assert current["production"] == stage and current["publications"][0] == row
        assert current["status"] == "待研究" and current["confirmed"]
    press("编辑选题")
    page.fill('[name="key_facts"]', "测试修订")
    press("保存")
    assert "核查：未核查" in page.inner_text("#topics")
    with page.expect_download() as backup:
        press("导出备份")
    raw = backup.value.path().read_bytes()
    assert json.loads(raw) == data()
    page.close()
    page = fresh()
    with page.expect_navigation():
        page.set_input_files("#backup", {"name":"sample.json", "mimeType":"application/json", "buffer":raw})
    assert data() == json.loads(raw)
    assert not errors, errors
    page.close()
    print(width, "research passed", flush=True)


with sync_playwright() as pw:
    chromium = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for size in (1280, 390, 320):
        check(chromium, size)
    chromium.close()
