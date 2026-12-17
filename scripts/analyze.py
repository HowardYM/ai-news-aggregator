"""Private, opt-in batch. Never called by Astro, Actions or browser clients."""
import fcntl
import hashlib
import http.client
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from .fetch_feeds import valid_article_link

ROOT = Path(__file__).resolve().parents[1]
RULE = json.loads((ROOT / "opportunity.json").read_text())
NAMES = list(RULE["weights"])
KINDS = ("事实","观点","预测","估算","创业者自报数据")
CACHE = ROOT / "private-research"


def require(condition):
    if not condition:
        raise ValueError("Invalid model data or configuration")


def obj(value, keys):
    require(isinstance(value, dict) and set(value) == set(keys))


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs))
    return result


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=lambda _: require(False))


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def valid_text(value, minimum=1, maximum=1500):
    require(type(value) is str and minimum <= len(value.strip()) <= maximum and len(value) <= maximum)


def validate(answer, item):
    obj(answer, ["facts","title_zh","summary_zh","dimensions","reason","company","product","theme"])
    facts = answer["facts"]
    require(isinstance(facts,list) and 1 <= len(facts) <= 12)
    for fact in facts:
        obj(fact, ["kind","statement","quote","link"])
        valid_text(fact["statement"])
        valid_text(fact["quote"],8,500)
        require(fact["kind"] in KINDS and fact["link"] == item["link"])
        start = item["body"].find(fact["quote"])
        require(start >= 0)
        fact["offset"] = start
    for k in ["title_zh","summary_zh","reason","company","product","theme"]:
        valid_text(answer[k], 0 if k in ("company","product","theme") else 1)
    obj(answer["dimensions"],NAMES)
    for d in answer["dimensions"].values():
        obj(d, ["score","basis","evidence"])
        require(type(d["score"]) is int and 0 <= d["score"] <= 100)
        require(type(d["evidence"]) is int and 0 <= d["evidence"] < len(facts))
        valid_text(d["basis"])
        d["evidence"] = facts[d["evidence"]]["quote"]
    return answer


def provider(model, prompt, item):
    # Fixed HTTPS endpoint, no redirects, no browser credentials or provider plugins.
    body = json.dumps(dict(model=model, max_completion_tokens=3500,
        response_format={"type":"json_object"}, messages=[
            {"role":"system","content":prompt},
            {"role":"user","content":json.dumps(item,ensure_ascii=False)}]))
    conn = http.client.HTTPSConnection("api.openai.com", timeout=45)
    try:
        conn.request("POST","/v1/chat/completions",body,
                     {"Content-Type":"application/json","Authorization":"Bearer "+os.environ["OPENAI_API_KEY"]})
        response = conn.getresponse()
        require(response.status == 200)
        raw = response.read(524289)
        require(len(raw) <= 524288)
        return decode(raw)["choices"][0]["message"]["content"]
    finally:
        conn.close()


def process(item, config, directory=CACHE, call=provider):
    obj(RULE["weights"], ["商业研究价值","海外信息差","事实与信源可靠性","中文读者传播潜力","实际借鉴价值","原创内容可开发性"])
    weights = list(RULE["weights"].values())
    require(all(type(w) is int and w >= 0 for w in weights) and sum(weights) == 100)
    valid_text(RULE["version"],1,100)
    require(type(RULE["candidate"]) is int and type(RULE["priority"]) is int
            and 0 <= RULE["candidate"] < RULE["priority"] <= 100)
    obj(item, ["link","title","body"])
    require(isinstance(item["link"],str) and valid_article_link(item["link"]))
    valid_text(item["title"],1,1000)
    valid_text(item["body"],0,24000)
    obj(config,json.loads((ROOT/"model.example.json").read_text()))
    require(type(config["min_chars"]) is int and config["min_chars"] >= 80)
    result = {"label":"UNKNOWN","status":"待补充"}
    if len(item["body"].strip()) < config["min_chars"] or item["body"].strip() == item["title"].strip():
        return result
    budget, cost = config["budget_microusd"],config["reserve_per_request_microusd"]
    if config["enabled"] is not True or config["allow_paid"] is not True:
        return {**result,"status":"模型关闭"}
    require(type(cost) is int and type(budget) is int and cost > 0 and budget >= 0)
    valid_text(config["model"],1,100)
    valid_text(config["prompt_version"],1,100)
    if call is provider and not os.getenv("OPENAI_API_KEY"):
        return {**result,"status":"未配置密钥"}
    prompts = [(ROOT/"prompts"/(key+".md")).read_text() for key in ("prefilter","analysis")]
    prompts[1] += json.dumps(NAMES,ensure_ascii=False)
    meta = dict(content_hash=digest(item["body"]),model=config["model"],prompt_version=config["prompt_version"],
                prompt_hash=digest(prompts),score_version=RULE["version"])
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    request_meta = dict(**meta, input_hash=digest(item))
    cache = directory/(digest(request_meta)+".json")
    with (directory/"receipts.jsonl").open("a+") as log:
        fcntl.flock(log,fcntl.LOCK_EX)
        if cache.exists():
            return decode(cache.read_text())
        log.seek(0)
        receipts = [decode(line) for line in log]
        spent = sum(r["reserved"] for r in receipts)
        def receipt(stage,status,reserved):
            log.write(json.dumps(dict(**request_meta,stage=stage,status=status,reserved=reserved,
                      time=datetime.now(timezone.utc).isoformat()))+"\n")
            log.flush()
            os.fsync(log.fileno())
        def request(stage):
            nonlocal spent
            token = digest([request_meta,stage])
            prior = directory/(token+".answer")
            if prior.exists():
                return decode(prior.read_text())
            if any(r["stage"]==stage and all(r[k]==v for k,v in request_meta.items()) for r in receipts):
                raise RuntimeError("unsettled")
            if spent + cost > budget:
                raise OverflowError
            spent += cost
            receipt(stage,"reserved",cost)
            answer = decode(call(meta["model"],prompts[stage],item))
            prior.write_text(json.dumps(answer))
            receipt(stage,"received",0)
            return answer
        try:
            gate = request(0)
            obj(gate,["label"])
            require(gate["label"] in ("PASS","BLOCK","UNKNOWN"))
            result.update(label=gate["label"])
            if result["label"] == "PASS":
                raw = request(1)
                if not (isinstance(raw,dict) and set(raw) == {"insufficient"} and raw["insufficient"] is True):
                    result.update(status="待人工复核",ai={**meta,**validate(raw,item)})
            elif result["label"] == "BLOCK":
                result["status"]="不相关"
        except OverflowError:
            return {**result,"status":"预算不足"}
        except Exception:
            result = {"label":"UNKNOWN","status":"异常待复核"}
        receipt("result",result["status"],0)
        temp=cache.with_suffix(".tmp")
        temp.write_text(json.dumps(result,ensure_ascii=False))
        temp.replace(cache)
        return result


def batch(items, config):
    backup = dict(version=3,topics=[],articles=[],notes=[],reading={},opportunities=[])
    for item in items:
        output = process(item,config)
        print(output["label"],output["status"])
        if output.get("ai"):
            backup["opportunities"].append(dict(link=item["link"],ai=output["ai"],history=[]))
    return backup


if __name__ == "__main__":
    os.umask(0o077)
    settings = CACHE/"model.json"
    config = decode((settings if settings.exists() else ROOT/"model.example.json").read_text())
    data = batch(decode((CACHE/"materials.json").read_text()),config)
    (CACHE/"gzq-private-analysis.json").write_text(json.dumps(data,ensure_ascii=False))
