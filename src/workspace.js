import { opportunities } from "./opportunities.js";
import { productionConflict } from "./signals.js";
import {detailEditor, summary} from "./detail.js";
import {matchesRelease, stages} from "./research.js";
import {
  categories, statuses, fields, weights, total, load, save, url, identity,
  sameTitle, overlap, merge, parseBackup, limit
} from "./store.js";

const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
const el = (tag, text = "", cls = "") => {
  const node = document.createElement(tag);
  node.textContent = text;
  node.className = cls;
  return node;
};
function button(label, action) {
  const b = el("button", label);
  b.type = "button";
  b.onclick = action;
  return b;
}
function options(select, values) {
  for (const value of values) select.add(new Option(value, value));
}
function requireValue(ok, message) {
  if (!ok) throw new Error(message);
}
function notice(message) {
  $("#notice").textContent = message;
}
function report(error) {
  const message = error.name === "QuotaExceededError" ? "浏览器空间不足，请先备份" : error.message;
  if ($("#editor").open) $("#form-error").textContent = message;
  else alert(message);
}
function field(name, label, value = "", kind = "text", required = false) {
  const wrapper = el("label", label + (required ? " *" : ""));
  const input = el(Array.isArray(kind) ? "select" : kind === "area" ? "textarea" : "input");
  if (Array.isArray(kind)) options(input,kind);
  else if (kind !== "area") input.type = kind;
  input.name = name;
  input.required = required;
  input.value = value;
  wrapper.append(input);
  $("#inputs").append(wrapper);
  return input;
}
function edit(title, submit, clear) {
  const dialog = $("#editor");
  $("#editor-title").textContent = title;
  $("#form-error").textContent = "";
  $("#inputs").replaceChildren();
  $("#cancel").onclick = () => dialog.close();
  $("#clear").hidden = !clear;
  $("#clear").onclick = () => {
    if (!confirm("清除人工中文标题和摘要？原始资料将保留。")) return;
    try { clear(); dialog.close(); } catch (e) { report(e); }
  };
  $("#edit-form").onsubmit = event => {
    event.preventDefault();
    try {
      const values = Object.fromEntries(new FormData(event.target));
      for (const k in values) values[k] = values[k].trim();
      if (submit(values) !== false) dialog.close();
    } catch (e) { report(e); }
  };
  dialog.showModal();
  dialog.scrollTop = 0;
}
function show(view) {
  for (const b of all("#views button")) {
    const active = b.dataset.view === view;
    b.setAttribute("aria-pressed", String(active));
    $("#" + b.dataset.view).hidden = !active;
  }
}

export function setup(filter) {
  $("#edit-form").addEventListener("invalid", event => {
    for (let d = event.target.closest("details"); d; d = d.parentElement.closest("details")) d.open = true;
  },true);
  let data;
  try { data = load(); }
  catch {
    notice("无法读取本地资料，已暂停保存。请检查存储权限或备份原数据后刷新。");
    $("#export-data").disabled = true;
    data = {opportunities:[],topics:[], articles:[], notes:[], reading:{}};
  }
  function commit(changes) {
    const next = {...data,...changes};
    save(next);
    data = next;
  }
  const prepare = opportunities({get:() => data,commit,edit,field,el,button,openTopic});
  for (const b of all("#views button")) b.onclick = () => {
    if (b.dataset.view === "opportunities") prepare();
    show(b.dataset.view);
  };
  const publicLinks = all(".news-link").map(a => a.href);
  const known = new Set(publicLinks.map(identity));
  const sample = $(".news-card");
  for (const item of data.articles) {
    if (known.has(identity(item.link))) continue;
    known.add(identity(item.link));
    const card = sample.cloneNode(true);
    Object.assign(card.dataset, {published:item.published,collected:"",category:item.category, source:item.source, tag:"手动录入", title:item.title, zh:""});
    card.querySelector(".source").textContent = item.source;
    card.querySelector(".news-meta span:nth-child(2)").textContent = item.category;
    card.querySelector(".tag").textContent = "手动录入";
    card.querySelector(".news-date").textContent = item.published
      ? new Date(item.published).toLocaleString("zh-CN") : "时间未知";
    card.querySelector(".news-link").href = item.link;
    const note = card.querySelector(".manual-note");
    note.textContent = item.notes;
    note.hidden = !item.notes;
    $("#news-list").prepend(card);
    for (const [id,value] of [["#source-select",item.source],["#tag-select","手动录入"]]) {
      if (![...$(id).options].some(o => o.value === value)) options($(id),[value]);
    }
  }
  $(".stat-number").textContent = all(".news-card").length;
  $("#organized").onchange = filter;

  $("#manual").onclick = () => {
    edit("手动录入资讯", v => {
      const link = url(v.link);
      requireValue(!known.has(identity(link)), "原文链接已存在");
      const {title,source,category,notes} = v;
      const published = v.published ? new Date(v.published).toISOString() : "";
      const changes = {articles:[...data.articles,{title,link,source,category,notes,published}]};
      if (v.title_zh || v.summary_zh) {
        changes.notes = [...data.notes.filter(n => identity(n.link) !== identity(link)),
          {link,title_zh:v.title_zh,summary_zh:v.summary_zh}];
      }
      commit(changes);
      location.reload();
    });
    field("title","原始标题","","text",true);
    field("title_zh","中文标题");
    field("summary_zh","中文摘要","","area");
    field("link","原文链接","","url",true);
    field("source","来源名称","","text",true);
    field("published","发布时间（本地时间，可留空）","","datetime-local");
    field("category","一级分类","其他资讯",categories);
    field("notes","研究备注","","area");
  };

  function decorate(card) {
    const link = card.querySelector("a").href;
    const {title,zh,category,tag} = card.dataset;
    const original = card.querySelector(".news-english");
    original.textContent = title;
    let note;
    function refresh() {
      note = data.notes.find(n => identity(n.link) === identity(link));
      const translated = note?.title_zh || zh;
      const summary = note?.summary_zh.trim();
      card.querySelector(".news-title").textContent = translated || title;
      original.hidden = !translated;
      card.dataset.progress = summary ? "done" : "pending";
      card.querySelector(".translation-status").textContent = summary ? "已整理 · " + summary : "待整理";
    }
    refresh();
    function update(v) {
      const notes = data.notes.filter(n => identity(n.link) !== identity(link));
      if (v && (v.title_zh || v.summary_zh)) notes.push({link,...v});
      commit({notes});
      refresh();
      filter();
    }
    const row = el("div","","tools");
    row.append(button("整理中文", () => {
      edit("整理中文资料", update, () => update(null));
      $("#inputs").append(el("p",title));
      field("title_zh","中文标题",note?.title_zh || zh);
      field("summary_zh","中文摘要（填写后标为已整理）",note?.summary_zh,"area");
    }), button("加入选题", () => {
      const matches = data.topics.filter(t => t.source_links.some(l => identity(l) === identity(link)));
      if (matches.length) {
        edit("已关联选题", v => {
          if (v.choice === "new") openTopic(null, draft());
          else openTopic(matches[Number(v.choice)]);
          return false;
        });
        const select = field("choice","编辑已有选题或明确另建角度","0",[]);
        matches.forEach((t,i) => select.add(new Option(t.topic_id + " · " + t.title,String(i))));
        select.add(new Option("另建不同研究角度","new"));
        return;
      }
      openTopic(null,draft());
      function draft() {
        return {title:note?.title_zh || zh || "", category, tags:[tag], source_links:[link],
          summary_zh:note?.summary_zh || "", research_notes:card.querySelector(".manual-note").textContent};
      }
    }));
    card.append(row);
  }

  function openTopic(existing, seed = {}) {
    const t = existing || seed;
    edit(existing ? "编辑选题 · " + t.topic_id : "新建选题", v => {
      const now = new Date().toISOString();
      const parts = Object.keys(weights);
      const score = parts.every(k => !v[k]) ? null :
        Object.fromEntries(parts.map(k => [k,v[k] === "" ? null : Number(v[k])]));
      const candidate = {
        topic_id:existing?.topic_id || crypto.randomUUID(), title:v.title, category:v.category,
        tags:[...new Set(v.tags.split(/[,，]/).map(s => s.trim()).filter(Boolean))],
        source_links:v.source_links.split(/\r?\n/).map(s => s.trim()).filter(Boolean).map(url),
        score, status:v.status, created_at:existing?.created_at || now, updated_at:now
      };
      for (const k in fields) candidate[k] = v[k];
      if (!readDetails(candidate)) return false;
      const conflict = productionConflict(candidate,data.topics.filter(x => x !== existing));
      if (conflict) {
        const box = $("#form-error");
        box.replaceChildren("正式选题已存在，请核对原选题或明确改题。", button("打开 "+conflict.topic_id, () => openTopic(conflict)));
        return false;
      }
      const others = data.topics.filter(x => x !== existing && overlap(x,candidate));
      requireValue(!others.some(x => sameTitle(x,candidate)), "该来源已有同名选题，请编辑原选题");
      if (others.length && (!existing || !sameTitle(existing,candidate) ||
          candidate.source_links.some(l => !existing.source_links.includes(l))) &&
          !confirm("来源已关联其他选题。确认这是不同研究角度？")) return false;
      if (candidate.status === "已发布" && existing?.status !== "已发布" &&
          !confirm("确认将本选题标为已发布？")) return false;
      commit({topics:existing ? data.topics.map(x => x === existing ? candidate : x) : [...data.topics,candidate]});
      for (const id of filters) $(id).value = "";
      render();
      show("desk");
      window.scrollTo(0,0);
    });
    field("title","拟定中文标题",t.title,"text",true);
    field("category","一级分类",t.category || categories[0],categories);
    field("status","选题状态",t.status || statuses[0],statuses);
    field("tags","细分标签（逗号分隔）",t.tags?.join("，"));
    const links = field("source_links","研究来源链接（每行一个）",t.source_links?.join("\n"),"area",true);
    for (const [k,label] of Object.entries(fields)) field(k,label,t[k],"area");
    const readDetails = detailEditor($("#inputs"),t,links);
    $("#inputs").append(el("h3","人工评分 · 100 分"),el("p","五项全部留空即为未评分。评分不代表发布建议。"));
    for (const [k,max] of Object.entries(weights)) {
      const input = field(k,k + "（0–" + max + "）",t.score?.[k],"number");
      input.min = "0";
      input.max = String(max);
    }
  }

  $("#create-topic").onclick = () => openTopic(null);
  const status = $("#topic-status");
  options(status,statuses);
  const filters = ["#topic-search","#topic-status","#topic-category","#production","#platform","#release-day"];
  options($("#production"),stages);
  for (const id of [...filters,"#sort","#time-field"]) $(id).oninput = render;
  function render() {
    $("#counts").replaceChildren();
    for (const s of statuses) {
      const b = button(s + " " + data.topics.filter(t => t.status === s).length, () => {
        status.value = status.value === s ? "" : s;
        render();
      });
      b.setAttribute("aria-pressed", String(status.value === s));
      $("#counts").append(b);
    }
    const platform = $("#platform");
    const selected = platform.value;
    const names = new Set(data.topics.flatMap(t => t.publications.map(p => p.platform)));
    platform.replaceChildren(new Option("全部平台",""));
    options(platform,names);
    if (names.has(selected)) platform.value = selected;
    const keyword = $("#topic-search").value.trim().toLowerCase();
    const category = $("#topic-category").value;
    const rows = data.topics.filter(t => (!status.value || status.value === t.status) &&
      matchesRelease(t,$("#production").value,platform.value,$("#time-field").value,$("#release-day").value) &&
      (!category || t.category === category) && (!keyword || Object.values(t).join(" ").toLowerCase().includes(keyword)));
    rows.sort((a,b) => ($("#sort").value === "score" && (total(b) ?? -1) - (total(a) ?? -1))
      || Date.parse(b.updated_at) - Date.parse(a.updated_at));
    const list = $("#topics");
    list.replaceChildren();
    if (!rows.length) list.append(el("p","暂无匹配选题。可从资讯大厅加入，也可手动新建或导入。"));
    for (const t of rows) {
      const card = el("article");
      const score = t.score === null ? "未评分" : total(t) + " / 100";
      card.append(el("span",[t.topic_id,t.status,score].join(" · ")),el("h3",t.title),
        el("p",[t.category,...t.tags].join(" · ")), el("p",t.summary_zh || "摘要待整理"));
      if (t.risk_notes) card.append(el("p","风险 · " + t.risk_notes,"risk"));
      summary(card,t);
      const actions = el("div","","tools");
      t.source_links.forEach((link,i) => {
        const a = el("a","来源 " + (i+1) + " ↗");
        a.href = url(link);
        a.target = "_blank";
        a.rel = "noopener noreferrer";
        actions.append(a);
      });
      actions.append(button("编辑选题",() => openTopic(t)));
      if (t.status !== "已归档") actions.append(button("归档",() => change(false)));
      actions.append(button("删除",() => {
        if (confirm("确认删除选题「" + t.title + "」？此操作无法撤销。")) change(true);
      }));
      function change(remove) {
        try {
          commit({topics:remove ? data.topics.filter(x => x !== t) : data.topics.map(x =>
            x === t ? {...x,status:"已归档",updated_at:new Date().toISOString()} : x)});
          render();
        } catch (e) { report(e); }
      }
      card.append(el("small","最近修改 " + new Date(t.updated_at).toLocaleString("zh-CN")),actions);
      list.append(card);
    }
  }
  render();

  $("#export-data").onclick = () => {
    const a = el("a");
    a.href = URL.createObjectURL(new Blob([JSON.stringify(data)],{type:"application/json"}));
    a.download = "gzq-private-" + Date.now() + ".json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href),60000);
  };
  $("#import-data").onclick = () => $("#backup").click();
  $("#backup").onchange = async event => {
    const file = event.target.files[0];
    event.target.value = "";
    if (!file) return;
    try {
      requireValue(file.size <= limit,"文件超过 4 MiB");
      const incoming = parseBackup(await file.text());
      const {next,added,skipped} = merge(data,incoming,publicLinks);
      const summary = "新增 " + added + " 条，跳过重复 " + skipped + " 条。保留已有资料。";
      if (!added) return alert(summary);
      if (!confirm(summary + "确认导入并刷新？")) return;
      save(next);
      location.reload();
    } catch (e) { report(e); }
  };
  return {
    reading:data.reading, decorate,
    matches:card => $("#organized").value === "all" || $("#organized").value === card.dataset.progress,
    setReading(link,state) {
      try { commit({reading:{...data.reading,[link]:state}}); return true; }
      catch (e) { report(e); return false; }
    }
  };
}
