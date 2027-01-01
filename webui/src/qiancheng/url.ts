// 前程无忧链接归一（树枝）：只放行官方 jobs/we.51job.com 详情路径。
export function normalizeQianchengUrl(parsed: URL): string | null {
  if (parsed.protocol !== "https:") return null;
  const host = parsed.hostname.toLowerCase();
  if (host !== "jobs.51job.com" && host !== "we.51job.com") return null;
  if (!/^\/[A-Za-z0-9_-]+\/\d+\.html$/.test(parsed.pathname)) return null;
  const clean = new URL(parsed.toString());
  clean.search = "";
  clean.hash = "";
  return clean.toString();
}
