import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { key, previousKey, legacy, load, merge, parseBackup, save } from "../src/store.js";
import { blankReview, markdown, overall, matchesRelease } from "../src/research.js";

const fixture = name => readFileSync("examples/" + name + ".json","utf8");
const v1 = JSON.parse(fixture("topics-v1-test"));
const sample = parseBackup(fixture("topics-test")).topics[0];
const parse = topics => parseBackup(JSON.stringify({version:2,topics}));
const blank = parseBackup(fixture("backup-template"));

test("v1 topic and full backup upgrade without guessing publication or verification", () => {
  const input = {articles:[],notes:[],...v1,reading:{"https://example.org/":{read:true}}};
  input.topics = [{...v1.topics[0],status:"已发布"}];
  const migrated = parseBackup(JSON.stringify(input));
  assert.equal(migrated.version,3);
  assert.deepEqual(migrated.reading,input.reading);
  const t = migrated.topics[0];
  for (const k of Object.keys(input.topics[0])) assert.deepEqual(t[k],input.topics[0][k]);
  assert.equal(t.production,"");
  assert.deepEqual(t.publications,[]);
  assert.equal(overall(t),"未核查");
  assert.equal(parseBackup(fixture("topics-v1-test")).topics[0].topic_id,t.topic_id);
  assert.deepEqual(parseBackup(JSON.stringify(migrated)),migrated);
});

test("invalid migration, quota failure and concurrent old tab never overwrite originals", () => {
  const storage = new Map([[previousKey,"{"],[legacy,"{}"]]);
  globalThis.localStorage = {
    getItem:k => storage.get(k) ?? null,
    setItem(k,v) {
      if (k === key) throw new DOMException("quota","QuotaExceededError");
      storage.set(k,v);
    },
    removeItem:k => storage.delete(k)
  };
  assert.throws(load);
  assert.throws(() => save(blank));
  assert.equal(storage.get(previousKey),"{");
  storage.set(previousKey,JSON.stringify({articles:[],notes:[],reading:{},...v1}));
  const before = new Map(storage);
  const migrated = load();
  assert.throws(() => save({...migrated,reading:{"https://example.org/":{read:true}}}),/quota/);
  assert.deepEqual(storage,before);
  storage.set(previousKey,"another writer");
  assert.throws(() => save(migrated),/刷新/);
  assert.ok(!storage.has(key));
  delete globalThis.localStorage;
});

test("source evidence and explicit confirmation are both necessary", () => {
  const t = structuredClone(sample);
  t.key_facts = "样例事实";
  const first = t.reviews[0];
  first.status = "已核查";
  first.checked_on = "2026-01-03";
  assert.equal(overall(t),"未核查");
  t.confirmed = true;
  assert.throws(() => parse([t]));
  first.claims[0].kind = "事实";
  assert.equal(overall(parse([t]).topics[0]),"已核查");
  t.pending = "尚有争议";
  assert.throws(() => parse([t]));
  t.confirmed = false;
  const other = blankReview("https://example.net/second");
  other.status = "存在疑问";
  other.claims.push({...first.claims[0],kind:"创业者自报数据",statement:"另一说法"});
  t.reviews.push(other);
  t.source_links.push(other.link);
  assert.equal(overall(parse([t]).topics[0]),"存在疑问");
  assert.match(markdown(t),/创业者自报数据.*另一说法/);
  other.status = "无法验证";
  assert.equal(overall(t),"无法验证");
});

test("refuse malformed review, publication and metric records atomically", () => {
  for (const bad of [
    {link:"javascript:alert(1)"},{link:"https://127.0.0.1/"},
    {status:"自动发布"},{platform:""},{scheduled_at:"no date"},{published_at:"2025-02-30T00:00:00Z"},
    {reads:-1},{shares:0.5},{followers:"12"},{measured_on:"2025-02-30"},{extra:1}
  ]) assert.throws(() => parse([sample,{...sample,publications:[{...sample.publications[0],...bad}]}]));
  for (const bad of [
    {link:"https://example.net/"},{type:"未知"},{status:"已核查"},{claims:[{}]},
    {claims:[{fact:"x",statement:"y",kind:"不明"}]},{checked_on:"not a date"}
  ]) assert.throws(() => parse([{...sample,reviews:[{...sample.reviews[0],...bad}]}]));
  assert.throws(() => parse([{...sample,production:"不存在"}]));
  assert.throws(() => parse([{...sample,confirmed:true}]));
  assert.throws(() => parse([{...sample,reviews:[]}]));
});

test("deployment dates are independent and filters apply to the same platform row", () => {
  const [scheduled,published] = sample.publications;
  assert.equal(scheduled.published_at,"");
  assert.equal(scheduled.status,"已定时");
  assert.equal(scheduled.reads,null);
  assert.equal(published.reads,0);
  assert.equal(matchesRelease(sample,"已定时",published.platform,"scheduled_at","2026-01-10"),false);
  assert.equal(matchesRelease(sample,"已定时",published.platform,"published_at",""),true);
  const current = merge(blank,parse([sample]),[]);
  assert.equal(merge(current.next,parse([sample]),[]).skipped,1);
  assert.deepEqual(parseBackup(JSON.stringify(current.next)).topics,[sample]);
});

test("Markdown covers all sections, blank markers, sources and authorship guidance", () => {
  const t = {...sample,score:{商业价值:1},opinion:"研究观点",background:"背景信息"};
  const s = markdown(t);
  for (const label of ["原始选题编号","拟定中文标题","内容分类及标签","中文摘要","原始信息及背景",
    "核心事实及关键数据","商业模式及价值分析","中国市场借鉴意义","独立研究观点","原始信源及补充信源",
    "核查状态","未核实问题","风险及版权备注","选题评分","当前内容生产状态","创作要求",
    "待补充","AI生成标识","不虚构事实或收入数据",t.topic_id,t.source_links[0],"1 / 100"]) {
    assert.ok(s.includes(label),label);
  }
});
