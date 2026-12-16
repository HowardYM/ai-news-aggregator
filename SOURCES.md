# V2.0-alpha.1 信源核验

2026-12-15 UTC 在云端匿名访问官网与候选订阅。下表的 HTTP 状态仅对应当次请求。404 表示该路径不可用，无法据此排除其他订阅入口。未尝试绕过登录或访问限制。

## 启用自动采集

四个官网和四个订阅均返回 HTTP 200。先用 feedparser 探测，再使用项目 fetch_source 复测。探测条数是接口响应中的条目数，采集条数受每源 20 条上限限制。

| 官网 | 订阅 | 探测 / 采集 | 采集样本最新日期（UTC） | 备注 |
|---|---|---:|---|---|
| [TechCrunch Startups](https://techcrunch.com/category/startups/) | [RSS](https://techcrunch.com/category/startups/feed/) | 20 / 20 | 2026-12-14 | 官网声明分类订阅，与现有 AI 频道独立 |
| [Product Hunt](https://www.producthunt.com/) | [Atom](https://www.producthunt.com/feed) | 50 / 20 | 2026-12-15 | 官网声明 Atom，沿用 feedparser |
| [Designboom](https://www.designboom.com/) | [RSS](https://www.designboom.com/feed/) | 10 / 10 | 2026-12-15 | 综合设计内容，含建筑和艺术 |
| [TrendWatching](https://www.trendwatching.com/) | [Innovations](https://www.trendwatching.com/innovations/rss.xml) | 10 / 10 | 2026-06-10 | /blog/rss.xml 返回 404。有效订阅已半年未见新条目，需观察更新频率 |

60 条原文链接互不重复，其中 6 条已在 620d645 快照中。结果仅用于隔离测试。未检验长期可用性或全文转载授权。

## 人工研究

| 官网 | 访问结果与判断 |
|---|---|
| [Starter Story](https://www.starterstory.com/) | 首页 200，/feed、/feed.xml、/rss 均为 404 |
| [Indie Hackers](https://www.indiehackers.com/) | 首页 200，/feed、/feed.xml、/rss 均为 404 |
| [Shopify Founder Stories](https://www.shopify.com/blog/topics/founder-stories) | 专栏 200，专栏地址追加 .atom 返回 404，/blog.atom 跳转至 HTML 博客页 |
| [Anthropic News](https://www.anthropic.com/news) | 新闻页 200，/news/rss.xml、/rss.xml 均为 404 |
| [Crafts Council](https://www.craftscouncil.org.uk/) | 首页与 /rss.xml 均为 403，内容及订阅待验证 |
| [UNESCO 非遗名录](https://ich.unesco.org/en/lists) | 名录页 200，/en/rss 跳转至 HTML。页面声明的[新闻 RSS](https://ich.unesco.org/cron_rss.php?flux-rss=news&lang=en) 返回 200，解析到 644 条机构新闻，未确认名录专用订阅 |

## 独立复测

在已安装采集依赖的环境中运行。仅输出汇总，不调用写库入口。

```sh
python - <<'PY'
from scripts.fetch_feeds import FEEDS, fetch_source
for source in FEEDS:
    if source["name"] in {"TechCrunch Startups", "Product Hunt", "Designboom", "TrendWatching"}:
        rows = fetch_source(source)
        print(source["name"], len(rows), max(item["published"] for item in rows))
PY
```

## V2.1 候选核验 · 2026-12-16 UTC

以 [逐项台账](source-audit.csv) 和 sources.json 为准。50 个候选包含原 18 个。官网返回 200 且其目标订阅或列表解析出有效链接才算入口技术核验通过，非名录专用的 UNESCO 新闻不计入。样本为当次代理 GET 返回的原始内容经统一解析器过滤后的数量，每源最多 20，未写入正式库。未请求表示 robots 限制或其访问受阻；不跟随核验时的跳转、验证码或登录。URLError 表示网络未验证。日期、地区及等级用于编辑观察，地区按主要市场，A 为机构或一手，B 为媒体，C 为社区，不代表真实性。

候选入口可达不等于授权。条款列仅列相关同域线索，关键词提示不等于法律结论。尤其复核 TechCrunch、Product Hunt 等自动提取限制。legacy 仅表示原有启用基线，approved 为运维开关。新增来源须核实许可并记录 license_reference、更新独立精确域名白名单、技术核验具体 URL、设置 approved 及 enabled 后才会调度。禁止将 legacy 用于新来源。未取得许可不转载正文。

采集器默认不走代理，逐跳检查全部解析地址、固定数字 IP、复核对端、按原域验证 TLS。当前云端直连受限，真实内容通过独立匿名探测后使用同一解析器验证，未宣称直连成功。间隔按上次成功时间判定，最小粒度受 Actions 计划限制；快照只记最近批次，各次记录见 Actions 日志。日期未知或历史发现延迟超过 48 小时不标最新。
