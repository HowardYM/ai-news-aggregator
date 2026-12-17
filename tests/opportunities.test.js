import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {policy,names,rules,score,tier} from "../src/scoring.js";
import {identity,parseBackup,total,load,secondKey,key,save} from "../src/store.js";
import {flagRepeats,productionConflict,timeline} from "../src/signals.js";

test("weights, thresholds and zero", () => {
  const d=Object.fromEntries(names.map((n,i)=>[n,{score:i?0:100}]));
  assert.equal(score(d),25);
  assert.equal(tier(null),"未评分");
  assert.equal(tier(0),"观察");
  assert.equal(tier(65),"候选");
  assert.equal(tier(80),"优先研究");
  assert.throws(()=>rules({...policy,weights:{...policy.weights,[names[0]]:24}}));
  assert.throws(()=>rules({...policy,candidate:90}));
});

test("v2 scores retained, v3 new key and no implicit scores", () => {
  const v2=JSON.parse(readFileSync("examples/topics-test.json"));
  const weights={"信息差与新鲜度":20,"商业价值":20,"传播潜力":16,"中国市场借鉴意义":10,"信息真实性及可验证性":10};
  v2.topics[0].score=weights;
  Object.assign(v2,{reading:{},notes:[],articles:[]});
  const mem=new Map([[secondKey,JSON.stringify(v2)]]);
  globalThis.localStorage={getItem:k=>mem.get(k)??null,setItem:(k,v)=>mem.set(k,v)};
  const v3=load();
  assert.equal(v3.version,3);
  assert.equal(total(v3.topics[0]),76);
  assert.deepEqual(v3.opportunities,[]);
  save(v3);
  assert.equal(mem.get(secondKey),JSON.stringify(v2));
  assert.deepEqual(parseBackup(mem.get(key)),v3);
  delete globalThis.localStorage;
});

test("repeat hints preserve distinct links and research angles", () => {
  const base="https://www.techmeme.com/261216/p1";
  assert.notEqual(identity(base+"#a261216p1"),identity(base+"#a261216p2"));
  assert.equal(identity(base+"#comment"),identity(base));
  const rows=["new shop sells shoes for children","new shop sells shoes for children today"].map(title =>
    ({title,company:"A",product:"B",theme:"C"}));
  flagRepeats(rows);
  assert.deepEqual(rows[0].flags,["公司","产品","主题","内容相似"]);
  const copies=["original","retitled"].map(title=>({title,record:{ai:{content_hash:"a".repeat(64)}}}));
  flagRepeats(copies);
  assert.deepEqual(copies[1].flags,["内容相似"]);
  const existing={title:"正式案例",status:"已发布"};
  assert.equal(productionConflict({title:"正式 案例！"},[existing]),existing);
  assert.equal(productionConflict({title:"另一角度"},[existing]),undefined);
  assert.equal(timeline("2020-01-01","2025-01-01"),"历史回采");
  assert.equal(timeline("","2025-01-01"),"时间待核");
});

test("reject malformed manual revisions and fabricated backup fields", () => {
  const data = JSON.parse(readFileSync("examples/backup-template.json"));
  const revision = {at:"2026-01-01T00:00:00Z",score_version:"business-1",kind:"长期商业案例",
    title_zh:"",summary_zh:"",reason:"",fact_notes:"",company:"",product:"",theme:"",
    dimensions:Object.fromEntries(names.map(n=>[n,{score:0,basis:"测试",evidence:"测试"}]))};
  data.opportunities.push({link:"https://example.org/source",history:[revision],ai:null});
  const read=()=>parseBackup(JSON.stringify(data));
  assert.equal(score(read().opportunities[0].history[0].dimensions),0);
  revision.dimensions[names[0]].score=101;
  assert.throws(read);
  revision.dimensions=null;
  revision.status="已发布";
  assert.throws(read);
});
