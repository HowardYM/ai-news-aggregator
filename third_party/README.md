## 参考来源

对照 [AIHOT 3e1abc0](https://github.com/KKKKhazix/AIHOT/tree/3e1abc0d282622e96f9a1f832d8abc6e8339d699) 及 docs/sources.md、selection.md、architecture.md。附原 MIT 许可及版权声明。以下为独立实现的设计借鉴，未复制其站点素材、品牌、运营数据或提示词。开源许可不涵盖线上数据和第三方文章来源。

| 对照源码 | 本项目已有能力 | V2.1 取舍 |
|---|---|---|
| packages/backend/src/sources 下 collect、config-keys、web-list、json-list | Python RSS 与链接历史 | 扩展统一列表接口，仅静态 HTML 及 JSON，排除动态渲染和脚本 |
| content/materials、ingest/items、events/identity | 保留链接 | 发现时间与原始日期分离，保留有效片段，不合并角度 |
| editorial/analyze、providers/receipts、industry/selection.ts、industry/prompts 下 prefilter、structure、content-understanding | 人工整理和五维评分 | 资料门槛、批处理回执、独立六维商业价值，未使用对方注意力门槛 |
| events/hot、publication/scope、publication/agent、apps/api/src/app、apps/worker/src/schedules | 静态 JSON 与 Actions | 公开读取范围与事件热度留作预研，不引入数据库和常驻服务 |
