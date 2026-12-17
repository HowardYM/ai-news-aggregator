export const sourceTypes = ["企业官方及机构官方资料","专业媒体及行业研究资料","创业者访谈及自述","社交媒体及社区线索","其他资料"];
export const kinds = ["事实","观点","预测","估算","创业者自报数据"];
export const checks = ["未核查","已核查","存在疑问","无法验证"];
export const stages = ["尚未制作","制作中","成品完成","已入草稿箱","已定时","已发表","已取消发布"];
export const metrics = {reads:"阅读量",shares:"分享量",followers:"新增关注数"};
export const extraFields = ["background","opinion","pending","copyright","confirmed","reviews","production","publications"];

export function blankReview(link) {
  return {
    link, name:"", type:"", author:"", published_on:"", checked_on:"",
    claims:[], status:"未核查", rights:"", notes:""
  };
}
export function blankPublication() {
  return {
    platform:"微信公众号", title:"", completed_on:"", scheduled_at:"", published_at:"",
    link:"", status:"尚未制作", reads:null, shares:null, followers:null, measured_on:"", notes:""
  };
}
export function upgrade(t) {
  return {...t, background:"", opinion:"", pending:"", copyright:"", confirmed:false,
    reviews:t.source_links.map(blankReview), production:"", publications:[]};
}

export function canConfirm(t) {
  return Boolean(t.key_facts.trim() && !t.pending.trim() && t.reviews.length &&
    t.reviews.every(r => r.status === "已核查" && r.checked_on && r.claims.length) &&
    t.reviews.some(r => r.claims.some(c => c.kind === "事实")));
}
export function overall(t) {
  if (t.reviews.some(r => r.status === "存在疑问")) return "存在疑问";
  if (t.reviews.some(r => r.status === "无法验证")) return "无法验证";
  return t.confirmed && canConfirm(t) ? "已核查" : "未核查";
}

export function localTime(value) {
  if (!value) return "";
  const d = new Date(value);
  return new Date(d.getTime() - d.getTimezoneOffset()*60000).toISOString().slice(0,23);
}
export function matchesRelease(t, stage, platform, timeField, day) {
  if (stage && t.production !== stage) return false;
  if (!platform && !day) return true;
  return t.publications.some(p => (!platform || p.platform === platform) &&
    (!day || localTime(p[timeField]).slice(0,10) === day));
}

// Indented blocks keep user text literal even when it contains HTML or Markdown.
export function markdown(t) {
  const lines = ["# GZQ｜公子乾 · 选题研究资料",""];
  function section(name, value, level = 2) {
    lines.push("#".repeat(level) + " " + name, "");
    if (value === undefined) return;
    const literal = String(value).trim() || "待补充";
    lines.push(...literal.split(/\r\n?|\n/).map(s => "    " + s), "");
  }
  const val = s => s?.trim() || "待补充";
  section("原始选题编号",t.topic_id);
  section("拟定中文标题",t.title);
  section("内容分类及标签",t.category + " · " + val(t.tags.join("、")));
  section("中文摘要",t.summary_zh);
  section("原始信息及背景",t.background);
  section("核心事实及关键数据",t.key_facts);
  section("商业模式及价值分析",t.business_model);
  section("中国市场借鉴意义",t.china_insights);
  section("独立研究观点",t.opinion);
  section("研究笔记",t.research_notes);
  section("原始信源及补充信源","整体核查状态：" + overall(t));
  t.reviews.forEach((r,i) => {
    const details = [
      "来源：" + val(r.name), "原始链接：" + r.link, "类型：" + val(r.type),
      "作者或发布机构：" + val(r.author), "原文发布日期：" + val(r.published_on),
      "核查日期：" + val(r.checked_on), "核查状态：" + r.status,
      ...r.claims.map(c => "【" + c.kind + "】" + c.fact + " — " + c.statement),
      "版权及使用限制：" + val(r.rights), "备注：" + val(r.notes)
    ];
    if (!r.claims.length) details.push("对应事实：待补充");
    section((i ? "补充信源 " : "原始信源 ") + (i+1),details.join("\n"),3);
  });
  section("未核实问题",t.pending);
  section("风险及版权备注","风险：" + val(t.risk_notes) + "\n版权：" + val(t.copyright));
  section("选题评分",t.score ? Object.entries(t.score).map(([k,v]) => k + "：" + v).join("\n")
    + "\n合计：" + Object.values(t.score).reduce((sum,v) => sum+v,0) + " / 100" : "未评分 · 待补充");
  section("当前内容生产状态","研究：" + t.status + "\n制作：" + val(t.production));
  lines.push("## 创作要求","","遵循GZQ现行内容标准，保留必要事实出处、版权署名及AI生成标识，不直接翻译搬运海外文章，不虚构事实或收入数据。","");
  return lines.join("\n");
}
