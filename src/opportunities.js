import { identity, statuses } from "./store.js";
import { policy, names, tier, score } from "./scoring.js";
import { labels, timeline, flagRepeats, normalize } from "./signals.js";

const byId = id => document.getElementById(id);
function describe(parent, name, text) {
  const p = document.createElement("p");
  p.className = name;
  p.textContent = text;
  parent.append(p);
}
function breakdown(parent, record, label) {
  if (!record) return;
  const block = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = label + " · " + record.score_version;
  block.append(summary);
  describe(block,"", [record.title_zh,record.summary_zh,record.company,record.product,record.theme,
    record.reason,record.fact_notes].filter(Boolean).join(" · ") || "待补充");
  for (const f of record.facts || []) {
    describe(block,"",f.kind+" · "+f.statement+"\n"+f.link+" · 原文位置 "+f.offset+"\n"+f.quote);
  }
  if (record.dimensions) for (const n of names) {
    const d = record.dimensions[n];
    describe(block,"",n+" "+d.score+" · "+d.basis+"\n证据："+d.evidence);
  }
  parent.append(block);
}

export function opportunities({get,commit,edit,field,el,button,openTopic}) {
  const panel = byId("opportunities");
  const filters = [...panel.querySelectorAll("select")];
  const list = byId("opportunity-results");
  const sources = byId("op-source");
  const controls = byId("op-state");
  for (const s of statuses) controls.add(new Option(s,s));
  let rows = [], count = 20;

  function prepare() {
    const data = get();
    const records = new Map(data.opportunities.map(r => [identity(r.link),r]));
    const notes = new Map(data.notes.map(n => [identity(n.link),n]));
    rows = [...document.querySelectorAll(".news-card")].map(card => {
      const {source,title,category,published,collected} = card.dataset;
      const link = card.querySelector("a").href;
      const id = identity(link);
      const record = records.get(id) || {link,ai:null,history:[]};
      const latest = record.history.at(-1) || record.ai;
      const note = notes.get(id);
      const zh = latest?.title_zh || note?.title_zh || card.dataset.zh;
      const related = data.topics.filter(t => t.source_links.some(l => identity(l) === id)
        || [zh,title].some(x => x && normalize(x) === normalize(t.title)));
      const value = score(latest?.dimensions);
      const kind = latest?.kind === "长期商业案例" ? latest.kind : timeline(published,collected);
      return {card,record,source,title,category,published,link,zh,related,value,kind,latest,
        summary: latest?.summary_zh || note?.summary_zh, ...labels(title,latest)};
    });
    flagRepeats(rows);
    for (const r of rows) if (r.related.length) r.flags.push("历史选题");
    rows.sort((a,b) => (b.value ?? -1) - (a.value ?? -1));
    const selected = sources.value;
    sources.length = 1;
    for (const s of new Set(rows.map(x => x.source))) sources.add(new Option(s,s));
    sources.value = selected;
    draw();
  }

  function assess(r) {
    const last = r.latest;
    edit("商业价值 · 人工评估",v => {
      const dimensions = {};
      for (const [i,n] of names.entries()) {
        const raw = v["d"+i];
        if (raw === "" && !v["b"+i] && !v["e"+i]) continue;
        if (raw === "" || !v["b"+i] || !v["e"+i]) throw new Error("请完整填写每维分数、依据及证据");
        dimensions[n] = {score:Number(raw),basis:v["b"+i],evidence:v["e"+i]};
      }
      if (![0,6].includes(Object.keys(dimensions).length)) throw new Error("请评满六维或全部留空");
      const entry = {at:new Date().toISOString(),score_version:policy.version,kind:v.kind,
        dimensions:Object.keys(dimensions).length ? dimensions : null};
      for (const k of ["company","product","theme","title_zh","summary_zh","reason","fact_notes"]) entry[k]=v[k];
      const record = {...r.record,history:[...r.record.history,entry]};
      commit({opportunities:[...get().opportunities.filter(x => x !== r.record),record]});
      prepare();
    });
    byId("inputs").append(el("p",r.title),el("p",r.link));
    field("kind","资料归属",r.kind,[...new Set([r.kind,timeline(r.published,r.card.dataset.collected),"长期商业案例"])]);
    field("company","公司",r.company);
    field("product","产品",r.product);
    field("theme","主题",r.theme);
    field("title_zh","机会中文标题",r.zh);
    field("summary_zh","机会中文摘要",r.summary,"area");
    field("fact_notes","事实核对与修正",last?.fact_notes,"area");
    field("reason","研究理由",last?.reason,"area");
    byId("inputs").append(el("p","每项 0–100 分。权重见括号。全部留空为未评分。不会修改原五维分数。"));
    names.forEach((n,i) => {
      const d = last?.dimensions?.[n];
      const num = field("d"+i,n+"（"+policy.weights[n]+"%）",d?.score,"number");
      num.min="0"; num.max="100";
      field("b"+i,"依据",d?.basis);
      field("e"+i,"证据原句或出处",d?.evidence);
    });
  }

  function draw() {
    const [kind,category,source,level,status,repeat] = filters.map(s => s.value);
    const matches = rows.filter(r =>
      (!kind || r.kind === kind) && (!category || r.category === category) &&
      (!source || r.source === source) && (!level || tier(r.value) === level) &&
      (!status || (status === "未加入" ? !r.related.length : r.related.some(t => t.status === status))) &&
      (!repeat || (repeat === "无提示" ? !r.flags.length : r.flags.includes(repeat))));
    byId("op-count").textContent = matches.length+" 条 · 优先研究 ≥ "+policy.priority+" · 候选 ≥ "+policy.candidate;
    list.replaceChildren();
    for (const r of matches.slice(0,count)) {
      const card = el("article");
      describe(card,"op-label",tier(r.value)+(r.value === null ? "" : " · "+r.value+" 分")+"  /  "+r.kind);
      card.append(el("h3",r.zh || r.title));
      if (r.zh) describe(card,"",r.title);
      describe(card,"",[r.category,r.source,r.published?.slice(0,10) || "日期未知",r.company,r.product,r.theme].filter(Boolean).join(" · "));
      if (r.flags.length) describe(card,"op-repeat","重复提示 · "+r.flags.join("、"));
      describe(card,"",r.summary || "中文摘要待补充");
      if (r.latest?.reason) describe(card,"","研究理由 · "+r.latest.reason);
      if (r.latest?.fact_notes) describe(card,"","人工修正 · "+r.latest.fact_notes);
      breakdown(card,r.record.ai,"模型原始结果 · 待复核");
      for (const rev of [...r.record.history].reverse()) breakdown(card,rev,"人工记录 "+new Date(rev.at).toLocaleString("zh-CN"));
      const actions = el("div","","tools");
      const a = el("a","原文 ↗");
      a.href=r.link; a.rel="noopener noreferrer"; a.target="_blank";
      actions.append(a,button("评估与修正",()=>assess(r)));
      for (const t of r.related) actions.append(button("打开 "+t.topic_id+" · "+t.status,()=>openTopic(t)));
      if (!r.related.length) actions.append(button("加入选题",()=>openTopic(null,{
        title:r.zh || "",source_links:[r.link],category:r.category,summary_zh:r.summary,
        tags:[r.card.dataset.tag],research_notes:[r.card.querySelector(".manual-note").textContent,
          r.latest?.reason,r.latest?.fact_notes].filter(Boolean).join("\n")
      })));
      card.append(actions);
      list.append(card);
    }
    if (!matches.length) list.append(el("p","没有匹配资料。可在评估时将值得长期跟踪的资讯标为长期商业案例。"));
    if (matches.length>count) list.append(button("再显示 20 条",()=>{count+=20; draw();}));
  }
  for (const input of filters) input.onchange = () => {count=20;draw();};
  return prepare;
}
