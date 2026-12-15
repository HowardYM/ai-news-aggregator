# 海外信息鲜刊 · V2.0-alpha.1

GZQ｜公子乾全球观察项目的信息采集、研究和内容生产后台。公众号「公子乾」的品牌口号是“看见世界，发现机会。”

## 本地运行

使用 Node.js ≥ 22.23.4、npm ≥ 9.6.5 和 Python 3.14。页面构建直接读取已提交的快照，无需访问订阅或提供 API 密钥。

```sh
npm ci
npm run build
npm run dev -- --background
```

构建输出在 `dist/`。用 `npm run astro -- dev stop` 停止后台服务。开发版在 npm 中采用语义版本 2.0.0-alpha.1。

## 数据与页面

- `sources.json` 统一维护自动与人工信源。name 是关联历史数据的稳定名称，website 为官网，url 为订阅地址，fallback 为可选备用地址。topic 是默认主线，category 为默认细分标签，type 描述信源类型。仅启用 enabled 为 true 且 method 为 rss 的配置，按 priority 从小到大采集。人工来源使用 manual，未确认订阅时 url 为空值。
- `scripts/fetch_feeds.py` 对 RSS 和 Atom 每源最多读取 20 条，按原文链接去重，保留旧记录。GitHub Actions 在 main 每三小时的第 17 分钟（UTC）计划执行，也支持手动触发。发布数据前检查链接、历史正文、启用信源名单及成功数。全部失败时保留原快照。
- `public/data/news.json` 是历史快照。页面中的成功比例取自该次采集。配置新增但快照中没有的来源显示为待首次采集。
- `src/pages/index.astro` 在构建时按英文标题关键词匹配个人创业、世界见闻、AI科技、消费创新和全球商业，未命中时采用信源默认主线，未知来源归其他资讯。主线与原有 category 标签、关键词、来源、阅读状态可以组合筛选。规则可能误分，未对历史记录回写。
- 阅读、收藏和已发布标记以原文绝对链接为键，存于当前浏览器同源 localStorage 的 `global-tech-reading-v1`。已发布为人工标记，选中时同时设为已读。

## 检查

```sh
python3.14 -m venv .venv/app
. .venv/app/bin/activate
python -m pip install --no-deps --only-binary=:all: -r requirements.txt
python -m pip check
python -m py_compile scripts/fetch_feeds.py
python -m unittest discover -s tests
```

已用 uv 创建的无 pip 环境可用 `uv pip check --python .venv/app/bin/python`。浏览器回归测试另需 Python Playwright 和系统 Chromium。构建后在安装了 Playwright 的环境运行 `python tests/browser.py`。测试在独立浏览器上下文中加载本地文件。

[候选入口、实测结果和复测方法](SOURCES.md)
