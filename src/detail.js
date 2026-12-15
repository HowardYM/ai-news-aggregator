import {url} from "./store.js";
import {
  blankPublication, blankReview, checks, kinds, localTime, markdown, metrics,
  overall, sourceTypes, stages
} from "./research.js";

function node(tag, parent, text = "") {
  const item = document.createElement(tag);
  item.textContent = text;
  parent.append(item);
  return item;
}
function action(parent, text, fn) {
  const b = node("button",parent,text);
  b.type = "button";
  b.onclick = fn;
  return b;
}
function section(parent, title, open = false) {
  const box = node("details",parent);
  node("summary",box,title);
  box.open = open;
  return box;
}
function control(parent, label, initial, type = "text") {
  const holder = node("label",parent,label);
  const select = Array.isArray(type);
  const field = node(select ? "select" : type === "area" ? "textarea" : "input",holder);
  if (select) {
    for (const option of type) field.add(new Option(option || "待补充",option));
  } else if (type !== "area") field.type = type;
  if (type === "datetime-local") field.step = "0.001";
  if (type === "number") {
    field.min = "0";
    field.placeholder = "未统计";
  }
  field.setAttribute("aria-label",label);
  field.value = initial ?? "";
  return field;
}
function read(controls) {
  return Object.fromEntries(Object.entries(controls).map(([k,input]) => [k,input.value.trim()]));
}
function repeat(parent, itemLabel, rows, build) {
  const list = node("div",parent);
  const editors = new Map();
  function add(value, opened) {
    const row = node("div",list);
    row.className = "record";
    editors.set(row, build(row,value,opened));
    const tools = node("div",row);
    tools.className = "tools";
    action(tools,"移除" + itemLabel,() => {
      if (!confirm("确认移除此条" + itemLabel + "？保存选题后生效。")) return;
      editors.delete(row);
      row.remove();
    });
  }
  rows.forEach(row => add(row,false));
  const tools = node("div",parent);
  tools.className = "tools";
  action(tools,"＋ 添加" + itemLabel,() => add(undefined,true));
  return () => [...editors.values()].map(get => get());
}

function sourceEditor(parent,r) {
  const box = section(parent,(r.name || new URL(r.link).hostname) + " · " + r.status);
  node("p",box,r.link);
  const fields = {
    name:control(box,"来源名称",r.name),
    type:control(box,"来源类型",r.type,["",...sourceTypes]),
    author:control(box,"作者或发布机构",r.author),
    published_on:control(box,"原文发布日期",r.published_on,"date"),
    checked_on:control(box,"核查日期",r.checked_on,"date"),
    status:control(box,"核查状态",r.status,checks)
  };
  node("p",box,"多来源核对时填写相同的事实名称，分别记录各自的说法。");
  const claims = repeat(box,"事实或说法",r.claims,(row,c = {}) => {
    const controls = {
      fact:control(row,"核心事实或数据名称",c.fact),
      kind:control(row,"信息性质",c.kind || "",["",...kinds]),
      statement:control(row,"来源说法或相互矛盾的数据",c.statement,"area")
    };
    return () => read(controls);
  });
  fields.rights = control(box,"版权及使用限制",r.rights,"area");
  fields.notes = control(box,"信源备注",r.notes,"area");
  box.oninput = () => {
    box.firstElementChild.textContent = (fields.name.value || new URL(r.link).hostname) + " · " + fields.status.value;
  };
  return {box, value:() => ({link:r.link,...read(fields),claims:claims()})};
}

function publicationEditor(parent, pub = blankPublication(), opened) {
  const box = section(parent,pub.platform + " · " + pub.status,opened);
  const fields = {
    platform:control(box,"发布平台",pub.platform),
    title:control(box,"正式文章标题",pub.title),
    completed_on:control(box,"内容完成日期",pub.completed_on,"date"),
    scheduled_at:control(box,"计划发布时间",localTime(pub.scheduled_at),"datetime-local"),
    published_at:control(box,"实际发表时间",localTime(pub.published_at),"datetime-local"),
    link:control(box,"正式文章链接",pub.link,"url"),
    status:control(box,"发布状态",pub.status,stages)
  };
  const timestamps = ["scheduled_at","published_at"];
  const original = read(fields);
  for (const [name,label] of Object.entries(metrics)) fields[name] = control(box,label,pub[name],"number");
  fields.measured_on = control(box,"数据统计日期",pub.measured_on,"date");
  fields.notes = control(box,"发布备注",pub.notes,"area");
  box.oninput = () => {
    box.firstElementChild.textContent = fields.platform.value + " · " + fields.status.value;
  };
  return () => {
    const values = read(fields);
    for (const k of timestamps) {
      if (values[k] === original[k]) values[k] = pub[k];
      else if (values[k]) values[k] = new Date(values[k]).toISOString();
    }
    for (const k in metrics) values[k] = values[k] === "" ? null : Number(values[k]);
    return values;
  };
}

export function detailEditor(parent, topic, links) {
  const production = control(parent,"内容生产进度",topic.production ?? stages[0],["",...stages]);
  const releases = section(parent,"发布记录 · " + (topic.publications?.length || 0) + " 条");
  node("p",releases,"按设备本地时间填写。计划和实际时间独立保存，状态须手动更改。");
  const publications = repeat(releases,"发布记录",topic.publications || [],publicationEditor);
  const research = section(parent,"研究背景与独立观点");
  const background = control(research,"原始信息及背景",topic.background,"area");
  const opinion = control(research,"独立研究观点",topic.opinion,"area");
  const checksBox = section(parent,"信源核查 · " + (topic.reviews ? overall(topic) : "未核查"));
  node("p",checksBox,"按上方链接顺序核查，首条为原始信源，其余为补充信源。更改链接后请重新核查。");
  const list = node("div",checksBox);
  const editors = new Map();
  const removed = new Set();
  const pending = control(checksBox,"待核实事项",topic.pending,"area");
  const copyright = control(checksBox,"选题版权备注",topic.copyright,"area");
  const attest = control(checksBox,"整体确认",topic.confirmed ? "已逐项确认重要事实" : "未确认",
    ["未确认","已逐项确认重要事实"]);
  const revoke = () => {
    attest.selectedIndex = 0;
    checksBox.firstElementChild.textContent = "信源核查 · 保存时重新评估";
  };
  checksBox.addEventListener("input", e => { if (e.target !== attest) revoke(); });
  checksBox.addEventListener("click", e => { if (e.target.closest("button")) revoke(); });
  parent.querySelector('[name="key_facts"]').oninput = revoke;
  function sync() {
    const current = new Set();
    for (const line of links.value.split(/\r?\n/)) {
      if (!line.trim()) continue;
      try { current.add(url(line.trim())); } catch { /* validated when saving */ }
    }
    list.replaceChildren();
    removed.clear();
    for (const [key,editor] of editors) {
      if (!current.has(key) && JSON.stringify(editor.value()) !== JSON.stringify(blankReview(key))) removed.add(key);
    }
    for (const link of current) {
      if (!editors.has(link)) {
        const old = topic.reviews?.find(r => url(r.link) === link);
        editors.set(link,sourceEditor(list,old ? {...old,link} : blankReview(link)));
      }
      list.append(editors.get(link).box);
    }
    if (!current.size) node("p",list,"请先填写研究来源链接。");
  }
  sync();
  links.oninput = revoke;
  links.onchange = sync;
  return candidate => {
    sync();
    if (removed.size && !confirm("已移除或替换链接，对应核查资料也会删除。确认保存？")) return false;
    Object.assign(candidate,{
      production:production.value, publications:publications(), background:background.value.trim(),
      opinion:opinion.value.trim(), pending:pending.value.trim(), copyright:copyright.value.trim(),
      confirmed:attest.selectedIndex === 1, reviews:candidate.source_links.map(link => editors.get(link).value())
    });
    return true;
  };
}

export function summary(card,t) {
  node("p",card,"核查：" + overall(t) + " · 制作：" + (t.production || "待补充")).className = "progress";
  const box = section(card,"研究详情与发布记录");
  if (t.pending) node("p",box,"待核实：" + t.pending).className = "risk";
  for (const r of t.reviews) {
    node("p",box,(r.name || r.link) + " · " + r.status);
    for (const c of r.claims) node("p",box,"【" + c.kind + "】" + c.fact + " · " + c.statement);
  }
  for (const p of t.publications) {
    node("h4",box,p.platform + " · " + p.status + " · " + (p.title || "标题待补充"));
    const time = v => v ? new Date(v).toLocaleString("zh-CN") : "待补充";
    node("p",box,"计划：" + time(p.scheduled_at) + "\n实际：" + time(p.published_at));
    if (p.completed_on) node("p",box,"内容完成：" + p.completed_on);
    node("p",box,Object.entries(metrics).map(([k,name]) => name + " " + (p[k] ?? "未统计")).join(" · "));
    if (p.measured_on) node("p",box,"统计日期：" + p.measured_on);
    if (p.notes) node("p",box,p.notes);
    if (p.link) {
      const a = node("a",box,"查看正式文章 ↗");
      a.href = url(p.link);
      a.target = "_blank";
      a.rel = "noopener noreferrer";
    }
  }
  const actions = node("div",box);
  actions.className = "tools";
  const msg = node("p",box);
  msg.role = "status";
  const fallback = node("textarea",box);
  fallback.readOnly = true;
  fallback.hidden = true;
  fallback.setAttribute("aria-label","手动复制研究资料");
  action(actions,"复制研究资料",async () => {
    const text = markdown(t);
    try {
      await navigator.clipboard.writeText(text);
      msg.textContent = "研究资料已复制";
      fallback.hidden = true;
    } catch {
      msg.textContent = "无法直接写入剪贴板，请长按下方文本选择并复制。";
      fallback.hidden = false;
      fallback.value = text;
      fallback.focus();
      fallback.select();
    }
  });
  action(actions,"下载 Markdown",() => {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([markdown(t)],{type:"text/markdown;charset=utf-8"}));
    a.download = "gzq-private-" + t.topic_id + ".md";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href),60000);
  });
}
