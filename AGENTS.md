# 海外信息鲜刊 · V2.0-alpha.2

- 保留 Astro 静态站、Python 采集器与 GitHub Actions 自动更新架构。界面沿用深海蓝与香槟金。公众号名称为「公子乾」。
- 修改信源时先核对官网、访问限制和有效条目，更新 sources.json 与 SOURCES.md。只为核验过的 HTTPS 主机添加精确白名单，保留重定向、响应大小、超时和原文链接检查。不要从配置自动生成白名单。
- 实测用 fetch_source 或临时目录中的 DATA_FILE。直接运行 scripts/fetch_feeds.py 会替换正式快照。保留历史条目、原文 URL、旧标签和 global-tech-reading-v1 键，禁止清空浏览器记录。
- 提交前按 README 执行构建、Python 检查和相关浏览器测试。核对 git diff，排除测试数据、虚拟环境、构建产物和凭据。
- 未获授权时不推送、不合并、不部署。

## Development

When starting the dev server, use background mode:

```
astro dev --background
```

Manage the background server with `astro dev stop`, `astro dev status`, and `astro dev logs`.

## Documentation

Full documentation: https://docs.astro.build

Consult these guides before working on related tasks:

- [Adding pages, dynamic routes, or middleware](https://docs.astro.build/en/guides/routing/)
- [Working with Astro components](https://docs.astro.build/en/basics/astro-components/)
- [Using React, Vue, Svelte, or other framework components](https://docs.astro.build/en/guides/framework-components/)
- [Adding or managing content](https://docs.astro.build/en/guides/content-collections/)
- [Adding styles or using Tailwind](https://docs.astro.build/en/guides/styling/)
- [Supporting multiple languages](https://docs.astro.build/en/guides/internationalization/)

## 本地研究资料

- 公开仓库只保留空模板、虚构样例和自动化测试。禁止提交浏览器导出、私人研究资料和真实经营选题。
- 数据结构变更时同时检查 src/store.js 的版本、校验、兼容性和重复合并策略。保留阅读键与选题编号，不以生成内容或分数改变发布状态。
- 新增浏览器交互使用文本节点或表单值，外链经过 URL 校验。运行 README 的存储与工作台回归测试。
