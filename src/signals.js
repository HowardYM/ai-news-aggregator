export const normalize = text => (text || "").normalize("NFKC").toLowerCase().replace(/[^\p{L}\p{N}]/gu,"");

export function production(t) {
  return ["待创作","待发布","已发布"].includes(t.status) ||
    (t.production && !["尚未制作","已取消发布"].includes(t.production)) ||
    t.publications?.some(p => !["尚未制作","已取消发布"].includes(p.status));
}
export function productionConflict(t, others) {
  const title = normalize(t.title);
  return others.find(o => title && normalize(o.title) === title && (production(o) || production(t)));
}

const companies = /\b(OpenAI|Microsoft|Anthropic|Google|Apple|Meta|Nvidia|Amazon|ByteDance|Shopify|Tesla|Stripe|Adobe|Samsung|DeepMind|Sony|AMD|Intel)\b/i;
const products = /\b(ChatGPT|Claude|Gemini|iPhone|Copilot|Grok|Codex|TikTok|Photoshop|YouTube|Llama|WhatsApp)\b/i;
const topics = /\b(data cent(?:er|re)s?|robotics|semiconductors?|side hustles?|venture capital|e-commerce|electric vehicles?|handmade|craftsmanship|wearables?|AI agents?|antitrust)\b/i;

export function labels(title, saved) {
  return {
    company: saved?.company ?? title.match(companies)?.[0] ?? "",
    product: saved?.product ?? title.match(products)?.[0] ?? "",
    theme: saved?.theme ?? title.match(topics)?.[0] ?? ""
  };
}

export function timeline(published, collected, now = Date.now()) {
  const time = Date.parse(published);
  if (!Number.isFinite(time) || time > now) return "时间待核";
  if (Date.parse(collected) - time > 48 * 3600000) return "历史回采";
  return now-time <= 48 * 3600000 ? "最新资讯" : "往期资讯";
}

// A shared subject or similar headline is a hint, never a merge key.
export function flagRepeats(rows) {
  const groups = new Map();
  for (const row of rows) {
    row.flags = [];
    const words = new Set(row.title.toLowerCase().match(/[\p{L}\p{N}]+/gu));
    row.words = words;
    for (const [name,text] of Object.entries({公司:row.company,产品:row.product,主题:row.theme,标题:row.title,内容相似:row.record?.ai?.content_hash})) {
      if (!normalize(text)) continue;
      const key = name + normalize(text);
      const group = groups.get(key) || [];
      group.push(row);
      groups.set(key,group);
      if (group.length === 2) group[0].flags.push(name);
      if (group.length > 1) row.flags.push(name);
    }
  }
  const postings = new Map();
  for (const row of rows) {
    if (row.words.size < 5) continue;
    const hits = new Map();
    for (const word of row.words) {
      const prior = postings.get(word) || [];
      for (const other of prior) hits.set(other,(hits.get(other) || 0)+1);
      if (prior.length < 80) prior.push(row);
      postings.set(word,prior);
    }
    for (const [other,count] of hits) {
      if (count/(row.words.size+other.words.size-count) >= 0.72) {
        for (const x of [other,row]) if (!x.flags.includes("内容相似")) x.flags.push("内容相似");
      }
    }
  }
}
