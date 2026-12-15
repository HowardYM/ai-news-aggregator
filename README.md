# 海外信息鲜刊 · V2.0-alpha.2

GZQ｜公子乾全球观察项目的信息采集、研究和内容生产后台。公众号「公子乾」的品牌口号是“看见世界，发现机会。”

## 本地运行

使用 Node.js ≥ 22.23.4、npm ≥ 9.6.5 和 Python 3.14。页面构建直接读取已提交的快照，无需访问订阅或提供 API 密钥。

```sh
npm ci
npm run build
npm run dev -- --background
```

构建输出在 `dist/`。用 `npm run astro -- dev stop` 停止后台服务。开发版在 npm 中采用语义版本 2.0.0-alpha.2。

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

## V2.0-alpha.2 本地研究工作台

请使用 HTTPS 或 localhost。资讯大厅中可整理中文标题和摘要、手动录入新资讯，并在原筛选条件基础上筛选整理状态。填写非空摘要即为已整理。清除人工整理会恢复公开标题，保留原文、手动资讯备注和已建立的选题。手动发布时间按录入设备当地时区解释，未知时留空。

在卡片上选择「加入选题」并填写拟定标题。工作台也支持直接新建。编辑时每行填写一个研究来源链接。再次加入已有来源可编辑原选题，另建角度需使用不同标题并确认。加入时复制摘要和手动研究备注，此后选题与原资讯分别编辑。选题的发布状态与资讯阅读标记独立，任何评分都不会自动发布。归档后筛选「已归档」，编辑即可改回其他状态。

「信源管理」展示当前 18 个来源的配置及最近快照状态，配置仍由 sources.json 管理。

### 私人备份与导入

资料仅存在当前浏览器、当前站点。不同设备、域名、端口、浏览器配置或无痕会话不共享资料。清理站点存储可能导致丢失。定期点击「导出备份」，在其他设备的相同版本页面通过「导入 JSON」恢复。备份为未加密的 UTF-8 JSON，含私人研究内容，请离线妥善保管，禁止提交到 GitHub 或放入 public 目录。切换设备前先在独立浏览器环境确认恢复结果。避免多窗口同时编辑。

- `gzq-research-v1` 保存 version、topics（选题数组）、articles（手动资讯数组）、notes（按原文 URL 关联的中文资料数组）、reading（阅读记录对象）。沿用 `global-tech-reading-v1`，启动时以旧键已有阅读记录优先，保存时同步阅读变更。完整导出包含两者合并后的阅读记录。
- 单份导入文件及合并后的序列化资料各限 4 MiB，实际可用空间还受浏览器限制。先校验整份文件，预览新增及跳过数量，确认后写入。遇到存储冲突或容量不足会中止。导入采用合并模式，不删除现有数据。重复记录保留本地版本，同批保留先出现的版本。
- 手动资讯和中文资料分别按规范化原文链接去重（忽略片段标识），已有公开链接不再作为手动资讯导入。阅读记录延用浏览器完整 URL。选题按编号或相同标题且有共同来源去重。不同标题代表独立角度。原有进度以导入的 status 为准，重复编号不会更新本机旧进度。

### GZQ-006 标准选题格式

复制 [空模板](examples/topics-template.json) 到仓库外的私人目录。在 topics 数组中按 [独立测试样例](examples/topics-test.json) 的字段填入已有资料，一条选题一个对象。保留原编号和真实进度。测试样例不自动加载，切勿导入经营资料库。仅选题导入顶层只有 version（数字 1）和 topics，无需提供阅读记录。

| 字段 | 规则 |
|---|---|
| topic_id | 唯一字符串，如 T001。首字符为英文字母或数字，允许点、下划线、连字符，最多 100 字符 |
| title、category | 非空拟定标题，最多 1000 字符。主线为全球商业、AI科技、个人创业、消费创新、世界见闻或其他资讯 |
| tags、source_links | 标签字符串数组可为空。研究来源为 1 到 100 个不同的公开 HTTP(S) 链接，无需下载网页 |
| summary_zh、key_facts、business_model、china_insights、research_notes、risk_notes | 中文摘要、事实、商业模式、中国借鉴、笔记、风险。逐项填写字符串，每项最多 30000 字符，未知使用空字符串 |
| score | 未评分填 null。已评分填对象，键名依次为「信息差与新鲜度」「商业价值」「传播潜力」「中国市场借鉴意义」「信息真实性及可验证性」，对应整数范围分别为 0–25、0–25、0–20、0–15、0–15。全部必填 |
| status | 待研究、研究中、待创作、待发布、已发布、已归档之一 |
| created_at、updated_at | 含时区的 ISO 8601 时间戳，精确到秒或毫秒，修改时间不能早于创建时间 |

字段不可省略。无可靠来源或时间信息时先核实，不补造资料。已有其他格式应在私人目录完成字段转换，并先用隔离环境验证。

### 第二阶段检查

在项目根目录执行以下命令。浏览器测试使用安装了 Playwright 的 Python 和 Chromium，每次启动独立上下文，拦截请求并加载 dist，不操作实际站点。

```sh
npm run build
node --test tests/store.test.js
python tests/browser.py
python tests/workspace_browser.py
```

另按上文执行 Python 采集器依赖检查、语法检查及单元测试。
