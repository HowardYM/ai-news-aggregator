// Both exports use schema v1. A topics-only file omits all three private collections.
export const key = "gzq-research-v1";
export const legacy = "global-tech-reading-v1";
export const limit = 4 * 1024 * 1024;
export const statuses = ["待研究", "研究中", "待创作", "待发布", "已发布", "已归档"];
export const categories = ["全球商业", "AI科技", "个人创业", "消费创新", "世界见闻", "其他资讯"];
export const weights = {
  信息差与新鲜度: 25, 商业价值: 25, 传播潜力: 20,
  中国市场借鉴意义: 15, 信息真实性及可验证性: 15
};
export const fields = {
  summary_zh: "中文摘要", key_facts: "主要事实及数据", business_model: "商业模式",
  china_insights: "中国市场借鉴意义", research_notes: "研究笔记", risk_notes: "风险及版权备注"
};
export const total = t => t.score === null ? null : Object.values(t.score).reduce((a,b) => a+b, 0);

function check(ok, message = "字段或数据格式无效") {
  if (!ok) throw new Error(message);
}
function object(x) {
  check(x && typeof x === "object" && !Array.isArray(x));
}
function shape(x, names) {
  object(x);
  check(Object.keys(x).length === names.length && names.every(k => Object.hasOwn(x,k)),
    "字段缺失或包含未知字段");
}
function text(value, max = 30000, required = false) {
  check(typeof value === "string" && value.length <= max && (!required || value.trim()), "文本为空、超长或格式错误");
}
export function url(value) {
  text(value,4096,true);
  const message = "请使用完整的 HTTP(S) 公网链接";
  check(/^https?:\/\/[^/]/i.test(value) && !/[\s\\\x00-\x1f\x7f]/.test(value),message);
  const u = new URL(value);
  const host = u.hostname.replace(/\.$/, "");
  check(!u.username && !u.password && !u.port && host.includes(".") &&
    !/\.(\d+|local|localhost|internal|lan|home\.arpa)$/i.test(host),message);
  return u.href;
}
// Only deduplication ignores fragments. Reading keys retain the exact browser href.
export const identity = link => url(link).split("#")[0];
function date(value) {
  check(typeof value === "string" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,3})?(Z|[+-]\d\d:\d\d)$/.test(value)
    && Number.isFinite(Date.parse(value)) && new Date(value.slice(0,10)).toISOString().slice(0,10) === value.slice(0,10), "日期格式无效");
}
function topic(t) {
  shape(t, ["topic_id","title","category","tags","source_links",...Object.keys(fields),"score","status","created_at","updated_at"]);
  text(t.topic_id,100,true);
  check(/^[a-z0-9][a-z0-9._-]*$/i.test(t.topic_id),"选题编号无效");
  text(t.title,1000,true);
  check(categories.includes(t.category) && statuses.includes(t.status),"分类或状态无效");
  check(Array.isArray(t.tags) && t.tags.length <= 100);
  t.tags.forEach(tag => text(tag,100,true));
  check(Array.isArray(t.source_links) && t.source_links.length && t.source_links.length <= 100,"请填写 1 至 100 个研究来源");
  check(new Set(t.source_links.map(identity)).size === t.source_links.length,"研究来源重复");
  for (const name in fields) text(t[name]);
  if (t.score !== null) {
    shape(t.score,Object.keys(weights));
    for (const [name,max] of Object.entries(weights)) {
      const n = t.score[name];
      check(Number.isInteger(n) && n >= 0 && n <= max,"请完整填写五项整数评分，或全部留空");
    }
  }
  date(t.created_at);
  date(t.updated_at);
  check(Date.parse(t.updated_at) >= Date.parse(t.created_at),"修改时间早于创建时间");
}
function validate(data) {
  object(data);
  check(data.version === 1,"不支持此版本");
  shape(data,["version","topics","articles","notes","reading"]);
  check(Array.isArray(data.topics) && Array.isArray(data.articles) && Array.isArray(data.notes));
  data.topics.forEach(topic);
  for (const a of data.articles) {
    shape(a,["link","title","source","published","category","notes"]);
    url(a.link);
    text(a.title,1000,true);
    text(a.source,200,true);
    check(categories.includes(a.category));
    if (a.published !== "") date(a.published);
    text(a.notes);
  }
  for (const n of data.notes) {
    shape(n,["link","title_zh","summary_zh"]);
    url(n.link);
    text(n.title_zh,1000);
    text(n.summary_zh);
  }
  object(data.reading);
  for (const [link,state] of Object.entries(data.reading)) {
    url(link);
    object(state);
    check(Object.entries(state).every(([k,v]) => ["read","saved","posted"].includes(k) && typeof v === "boolean"));
  }
  check(new Blob([JSON.stringify(data)]).size <= limit,"本地资料超过 4 MiB 上限");
  return data;
}
const empty = () => ({version:1, topics:[], articles:[], notes:[], reading:{}});
export function parseBackup(raw) {
  check(new Blob([raw]).size <= limit,"文件超过 4 MiB");
  const incoming = JSON.parse(raw);
  object(incoming);
  if (Object.keys(incoming).length === 2) {
    shape(incoming,["version","topics"]);
    return validate({...empty(),...incoming});
  }
  return validate(incoming);
}

export function overlap(a,b) {
  const links = new Set(a.source_links.map(identity));
  return b.source_links.some(l => links.has(identity(l)));
}
export const sameTitle = (a,b) => a.title.trim().toLowerCase() === b.title.trim().toLowerCase();

export function merge(current, incoming, publicLinks) {
  const next = structuredClone(current);
  let added = 0, skipped = 0;
  const ids = new Set(next.topics.map(t => t.topic_id));
  const angles = new Set();
  function signatures(t) {
    return t.source_links.map(l => JSON.stringify([identity(l), t.title.trim().toLowerCase()]));
  }
  for (const t of next.topics) signatures(t).forEach(k => angles.add(k));
  for (const t of incoming.topics) {
    const keys = signatures(t);
    if (ids.has(t.topic_id) || keys.some(k => angles.has(k))) { skipped++; continue; }
    ids.add(t.topic_id);
    keys.forEach(k => angles.add(k));
    next.topics.push(t);
    added++;
  }
  for (const group of ["articles","notes"]) {
    const seen = new Set(next[group].map(x => identity(x.link)));
    if (group === "articles") publicLinks.forEach(l => seen.add(identity(l)));
    for (const x of incoming[group]) {
      const k = identity(x.link);
      if (seen.has(k)) { skipped++; continue; }
      next[group].push(x);
      seen.add(k);
      added++;
    }
  }
  for (const [k,v] of Object.entries(incoming.reading)) {
    const link = url(k);
    if (Object.hasOwn(next.reading,link)) { skipped++; continue; }
    next.reading[link] = v;
    added++;
  }
  return {next:validate(next), added, skipped};
}

let snapshot, oldReading, ready = false;
export function load() {
  snapshot = localStorage.getItem(key);
  oldReading = localStorage.getItem(legacy);
  const data = snapshot === null ? empty() : validate(JSON.parse(snapshot));
  if (oldReading !== null) {
    const records = JSON.parse(oldReading);
    object(records);
    data.reading = {...data.reading,...records};
  }
  validate(data);
  ready = true;
  return data;
}

export function save(next) {
  check(ready && localStorage.getItem(key) === snapshot && localStorage.getItem(legacy) === oldReading,
    "存储不可用或其他页面已修改资料，请刷新后重试");
  const serialized = JSON.stringify(validate(next));
  const reading = JSON.stringify(next.reading);
  // A failed setItem leaves the target intact. Restore the smaller legacy key
  // if the second write hits quota. Never remove or truncate research data.
  const changed = reading !== oldReading && (oldReading !== null || reading !== "{}");
  if (changed) localStorage.setItem(legacy, reading);
  try {
    localStorage.setItem(key, serialized);
  } catch (error) {
    if (changed) {
      if (oldReading === null) localStorage.removeItem(legacy);
      else localStorage.setItem(legacy, oldReading);
    }
    throw error;
  }
  snapshot = serialized;
  if (changed) oldReading = reading;
}
