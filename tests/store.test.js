import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { key, legacy, load, merge, parseBackup, save, total, url, weights } from "../src/store.js";

const sample = parseBackup(readFileSync("examples/topics-test.json", "utf8")).topics[0];
const empty = parseBackup(readFileSync("examples/topics-template.json", "utf8"));
const parse = topics => parseBackup(JSON.stringify({ version: 2, topics }));

test("30 synthetic records preserve IDs, distinct angles and production progress", () => {
  const rows = Array.from({ length: 30 }, (_, n) => ({
    ...sample, topic_id: "T" + String(n + 1).padStart(3, "0"),
    title: "隔离测试 " + n, status: n % 2 ? "已发布" : "待创作"
  }));
  const batch = parse([...rows, rows[0], {...rows[1], topic_id:"T099"}]);
  const result = merge(empty, batch, []);
  assert.equal(result.skipped, 2);
  assert.deepEqual(result.next.topics, rows);
  assert.equal(merge(result.next, batch, []).added, 0);
  assert.deepEqual(empty.topics, []);
});

test("reject a whole batch if any field is malformed", () => {
  for (const change of [
    {status:"未知"}, {category:"未知"}, {title:"  "}, {tags:"文本"},
    {topic_id:""}, {source_links:[]}, {created_at:"2026-02-30T00:00:00Z"},
    {score:{}}, {score:{...weights,商业价值:26}}, {score:{...weights,传播潜力:1.5}},
    {source_links:["https://example.org","https://example.org/#second"]},
    {source_links:["javascript:alert(1)"]}, {extra:"unexpected"}
  ]) assert.throws(() => parse([sample, {...sample, ...change}]));
  for (const reading of [{bad:{}},{"https://example.org/":{saved:1}}]) {
    assert.throws(() => parseBackup(JSON.stringify({...empty, reading})));
  }
  assert.equal(total(sample), null);
  assert.equal(total({...sample,score:weights}), 100);
  for (const link of ["data:text/html,x","https://user@a.org/", "http://127.1/",
    "https://localhost/", "file:///tmp/a", "https://a.org/\nscript"]) {
    assert.throws(() => url(link));
  }
});

test("merge skips existing reading, articles and notes without replacing data", () => {
  const link = "https://example.org/";
  const current = {...empty, reading:{[link]:{saved:true}},
    notes:[{link,title_zh:"旧",summary_zh:"旧"}]};
  const incoming = {...empty, reading:{[link]:{read:true}},
    notes:[{link,title_zh:"新",summary_zh:"新"}],
    articles:[{link,title:"Example",source:"test",notes:"",published:"",category:"其他资讯"}]};
  const result = merge(current, incoming, [link]);
  assert.equal(result.skipped, 3);
  assert.deepEqual(result.next, current);
});

test("quota rollback and stale tab protection preserve both local keys", () => {
  const link = "https://example.org/";
  const before = new Map([[legacy,JSON.stringify({[link]:{read:true}})], [key,JSON.stringify(empty)]]);
  const memory = new Map(before);
  globalThis.localStorage = {
    getItem: k => memory.get(k) ?? null,
    setItem(k,v) {
      if (k === key) throw new DOMException("full","QuotaExceededError");
      memory.set(k,v);
    },
    removeItem: k => memory.delete(k)
  };
  const current = load();
  assert.ok(current.reading[link].read);
  assert.throws(() => save({...current,reading:{[link]:{posted:true}}}),/full/);
  assert.deepEqual(memory,before);
  memory.set(key,"changed");
  assert.throws(() => save(current), /刷新/);
  assert.equal(memory.get(key),"changed");
  delete globalThis.localStorage;
});
