import { names } from "./scoring.js";
import {
  blankReview, blankPublication, canConfirm, checks, extraFields, kinds,
  metrics, sourceTypes, stages, upgrade
} from "./research.js";

export const previousKey = "gzq-research-v1";
export const secondKey = "gzq-research-v2";
export const key = "gzq-research-v3";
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
// Preserve article IDs and hash routes. Reading keys always retain the complete href.
export function identity(link) {
  const u = new URL(url(link));
  if (!((u.hostname === "techmeme.com" || u.hostname === "www.techmeme.com")
        && /^#a\d+p\d+/i.test(u.hash)) && !/^#(!?\/|article[-=:])/.test(u.hash)) u.hash = "";
  return u.href;
}
function date(value) {
  check(typeof value === "string" && value.slice(11,13) < "24" && /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(\.\d{1,3})?(Z|[+-]\d\d:\d\d)$/.test(value)
    && Number.isFinite(Date.parse(value)) && new Date(value.slice(0,10)).toISOString().slice(0,10) === value.slice(0,10), "日期格式无效");
}
function day(value) {
  if (value === "") return;
  check(typeof value === "string" && /^\d{4}-\d\d-\d\d$/.test(value), "日期应为 YYYY-MM-DD");
  date(value + "T00:00:00Z");
}
function research(t) {
  for (const k of ["background","opinion","pending","copyright"]) text(t[k]);
  check(t.production === "" || stages.includes(t.production), "内容生产进度无效");
  check(Array.isArray(t.reviews) && t.reviews.length === t.source_links.length, "信源核查记录与链接不匹配");
  t.reviews.forEach((r,i) => {
    shape(r,Object.keys(blankReview("")));
    check(r.link === t.source_links[i], "核查链接或顺序与原始来源不一致");
    for (const k of ["name","author","rights","notes"]) text(r[k]);
    check((r.type === "" || sourceTypes.includes(r.type)) && checks.includes(r.status), "来源类型或核查状态无效");
    day(r.published_on);
    day(r.checked_on);
    check(Array.isArray(r.claims) && r.claims.length <= 100, "每个来源最多 100 条事实记录");
    for (const c of r.claims) {
      shape(c,["kind","fact","statement"]);
      check(kinds.includes(c.kind), "请区分事实、观点、预测、估算或创业者自报数据");
      text(c.fact,1000,true);
      text(c.statement,30000,true);
    }
    check(r.status !== "已核查" || (r.checked_on && r.claims.length), "已核查来源须记录核查日期及对应事实或说法");
  });
  check(typeof t.confirmed === "boolean" && (!t.confirmed || canConfirm(t)),
    "整体确认需填写主要事实、完成各来源核查、记录事实类证据并处理待核实事项");
  check(Array.isArray(t.publications) && t.publications.length <= 100, "每个选题最多 100 条发布记录");
  for (const pub of t.publications) {
    shape(pub,Object.keys(blankPublication()));
    text(pub.platform,100,true);
    text(pub.title,1000);
    text(pub.notes);
    check(stages.includes(pub.status), "发布状态无效");
    day(pub.completed_on);
    day(pub.measured_on);
    for (const field of ["scheduled_at","published_at"]) {
      if (pub[field] !== "") date(pub[field]);
    }
    if (pub.link !== "") url(pub.link);
    for (const field in metrics) {
      const n = pub[field];
      check(n === null || (Number.isSafeInteger(n) && n >= 0), "统计数据应为非负整数或留空");
    }
  }
}
function topic(t,version) {
  shape(t, ["topic_id","title","category","tags","source_links",...Object.keys(fields),"score","status","created_at","updated_at",...(version >= 2 ? extraFields : [])]);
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
  if (version >= 2) research(t);
  date(t.created_at);
  date(t.updated_at);
  check(Date.parse(t.updated_at) >= Date.parse(t.created_at),"修改时间早于创建时间");
}
function opportunity(record) {
  shape(record,["link","ai","history"]);
  url(record.link);
  check(Array.isArray(record.history) && (record.ai || record.history.length > 0));
  function analysis(a,ai) {
    const common = ["title_zh","summary_zh","company","product","theme","reason","dimensions","score_version"];
    const extra = ai ? ["content_hash","prompt_hash","prompt_version","model","facts"] :
      ["at","kind","fact_notes"];
    shape(a,[...common,...extra]);
    for (const k of common.filter(k => k !== "dimensions")) text(a[k],k === "summary_zh" ? 30000 : 2000,
      k === "score_version" || (ai && ["title_zh","summary_zh","reason"].includes(k)));
    if (ai) {
      text(a.model,100,true);
      text(a.prompt_version,100,true);
      for (const k of ["content_hash","prompt_hash"]) {
        text(a[k],64,true);
        check(/^[a-f0-9]{64}$/.test(a[k]));
      }
      check(Array.isArray(a.facts) && a.facts.length >= 1 && a.facts.length <= 12);
      for (const f of a.facts) {
        shape(f,["link","kind","statement","quote","offset"]);
        check(f.link === record.link && kinds.includes(f.kind) && Number.isSafeInteger(f.offset) && f.offset >= 0);
        text(f.quote,500,true);
        text(f.statement,1500,true);
        check(f.quote.trim().length >= 8 && f.offset + [...f.quote].length <= 24000);
      }
    } else {
      date(a.at);
      text(a.fact_notes);
      check(["最新资讯","长期商业案例","时间待核","往期资讯","历史回采"].includes(a.kind));
      if (a.dimensions === null) return;
    }
    shape(a.dimensions,names);
    for (const d of Object.values(a.dimensions)) {
      shape(d,["score","basis","evidence"]);
      check(Number.isInteger(d.score) && d.score >= 0 && d.score <= 100,"六项分数均须为 0–100 整数");
      text(d.basis,2000,true);
      text(d.evidence,2000,true);
      if (ai) check(a.facts.some(f => f.quote === d.evidence));
    }
  }
  if (record.ai !== null) analysis(record.ai,true);
  for (const edit of record.history) analysis(edit,false);
}
function validate(data,version = 3) {
  object(data);
  check(data.version === version,"不支持此版本");
  shape(data,["version","topics","articles","notes","reading",...(version === 3 ? ["opportunities"] : [])]);
  if (version === 3) {
    check(Array.isArray(data.opportunities));
    data.opportunities.forEach(opportunity);
  }
  check(Array.isArray(data.topics) && Array.isArray(data.articles) && Array.isArray(data.notes));
  data.topics.forEach(t => topic(t,version));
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
const empty = () => ({version:3, topics:[], articles:[], notes:[], reading:{}, opportunities:[]});
export function parseBackup(raw) {
  check(new Blob([raw]).size <= limit,"文件超过 4 MiB");
  let incoming = JSON.parse(raw);
  object(incoming);
  if (Object.keys(incoming).length === 2) {
    shape(incoming,["version","topics"]);
    incoming = {articles:[],notes:[],reading:{},...incoming};
    if (incoming.version === 3) incoming.opportunities = [];
  }
  if (incoming.version === 1) {
    validate(incoming,1);
    incoming = {...incoming,version:2,topics:incoming.topics.map(upgrade)};
  }
  if (incoming.version === 2) {
    validate(incoming,2);
    incoming = {...incoming,version:3,opportunities:[]};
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
  for (const group of ["articles","notes","opportunities"]) {
    const seen = new Set(next[group].map(x => identity(x.link)));
    if (group === "articles") publicLinks.forEach(l => seen.add(identity(l)));
    for (const x of incoming[group]) {
      const k = identity(x.link);
      if (seen.has(k)) {
        // Fill a missing machine assessment only. Never replace existing corrections.
        const existing = group === "opportunities" && next.opportunities.find(y => identity(y.link) === k);
        if (existing && !existing.ai && x.ai && !x.history.length && x.link === existing.link) {
          existing.ai = x.ai;
          added++;
        } else skipped++;
        continue;
      }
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

let snapshot, second, previous, oldReading, ready = false;
export function load() {
  ready = false;
  second = localStorage.getItem(secondKey);
  previous = localStorage.getItem(previousKey);
  snapshot = localStorage.getItem(key);
  oldReading = localStorage.getItem(legacy);
  // Upgrade in memory first. Save to a separate key only after a successful user write.
  const data = snapshot !== null ? validate(JSON.parse(snapshot))
    : second !== null ? parseBackup(second)
    : previous === null ? empty() : parseBackup(previous);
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
  check(ready && localStorage.getItem(secondKey) === second && localStorage.getItem(previousKey) === previous && localStorage.getItem(key) === snapshot && localStorage.getItem(legacy) === oldReading,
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
