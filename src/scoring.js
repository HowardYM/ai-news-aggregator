import config from "../opportunity.json" with { type: "json" };

export const names = ["商业研究价值","海外信息差","事实与信源可靠性","中文读者传播潜力","实际借鉴价值","原创内容可开发性"];
export function rules(c) {
  const w = c.weights;
  if (!c.version || !w || Object.keys(w).length !== names.length ||
      !names.every(n => Number.isInteger(w[n]) && w[n] >= 0) ||
      names.reduce((s,n) => s+w[n],0) !== 100 ||
      !Number.isInteger(c.priority) || !Number.isInteger(c.candidate) ||
      c.priority > 100 || c.candidate < 0 || c.priority <= c.candidate)
    throw new Error("六维权重需合计 100，优先门槛须高于候选门槛");
  return c;
}
export const policy = rules(config);
export function score(d, c = policy) {
  if (!d) return null;
  return names.reduce((sum,n) => sum + d[n].score * c.weights[n],0) / 100;
}
export function tier(value) {
  if (value === null) return "未评分";
  if (value >= policy.priority) return "优先研究";
  return value >= policy.candidate ? "候选" : "观察";
}
