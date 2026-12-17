"""Cross the Python mock -> browser backup boundary, offline, without real research."""
import json
import shutil
from pathlib import Path
import os
import subprocess
from playwright.sync_api import sync_playwright

URL = "https://test.invalid/"


def serve(route):
    if route.request.url.startswith(URL):
        route.fulfill(path=Path("dist") / (route.request.url[len(URL):] or "index.html"))
    else:
        route.abort()


def backup():
    return json.loads(subprocess.check_output([os.getenv("GZQ_PYTHON", ".venv/app/bin/python"), "-m", "tests.mock_analysis"]))


def run(browser,width):
    p = browser.new_page(viewport={"width":width,"height":820},has_touch=width<600)
    p.set_default_timeout(8000)
    errors=[]
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("dialog",lambda d:d.accept())
    p.route("**/*",serve)
    p.goto(URL)

    def tap(name):
        p.get_by_role("button",name=name,exact=True).first.click()

    def stored():
        return p.evaluate("JSON.parse(localStorage.getItem('gzq-research-v3'))")

    def fits():
        assert p.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert p.evaluate("!editor.open || editor.scrollWidth <= editor.clientWidth")

    assert p.locator("#views button").count()==4
    tap("商业机会")
    assert "未评分" in p.locator("#opportunity-results article").first.inner_text()
    fits()
    incoming = backup()
    with p.expect_navigation():
        p.set_input_files("#backup",{"name":"mock.json","mimeType":"application/json",
                                      "buffer":json.dumps(incoming).encode()})
    tap("商业机会")
    p.select_option("#op-level","优先研究")
    card = p.locator("#opportunity-results article")
    assert card.count()==1 and "80 分" in card.inner_text()
    card.locator("summary").first.click()
    assert "创业者自报数据" in card.inner_text()
    fits()
    tap("评估与修正")
    p.select_option('[name="kind"]',"长期商业案例")
    p.fill('[name="fact_notes"]',"待向原作者复核")
    p.fill('[name="d0"]',"0")
    fits()
    tap("保存")
    assert card.count()==0
    p.select_option("#op-level","观察")
    p.select_option("#op-kind","长期商业案例")
    assert "60 分" in card.inner_text()
    p.select_option("#op-category",p.locator(".news-card").first.get_attribute("data-category"))
    p.select_option("#op-source",p.locator(".news-card").first.get_attribute("data-source"))
    tap("加入选题")
    assert p.input_value('[name="title"]')=="测试商店"
    tap("保存")
    assert p.locator("#desk").is_visible()
    t=stored()["topics"][0]
    assert t["status"]=="待研究" and t["score"] is None and t["production"]=="尚未制作"
    tap("商业机会")
    p.select_option("#op-state","待研究")
    p.select_option("#op-repeat","历史选题")
    assert card.count()==1
    tap("打开 "+t["topic_id"]+" · 待研究")
    p.select_option('[name="status"]',"待创作")
    tap("保存")
    tap("＋ 新建选题")
    p.fill('[name="title"]',"测试商店！")
    p.fill('[name="source_links"]',"https://example.net/another")
    tap("保存")
    assert "正式选题" in p.inner_text("#form-error")
    tap("取消")
    p.reload()
    tap("商业机会")
    r=stored()["opportunities"][0]
    assert r["ai"]==incoming["opportunities"][0]["ai"] and len(r["history"])==1
    assert r["history"][0]["fact_notes"]=="待向原作者复核"
    assert len(stored()["topics"])==1
    with p.expect_download() as d:
        tap("导出备份")
    assert json.loads(d.value.path().read_text())==stored()
    fits()
    assert not errors,errors
    p.close()
    print(width,"opportunities passed",flush=True)


with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path=shutil.which("chromium"))
    for size in (1280,390,320):
        run(browser,size)
    browser.close()
