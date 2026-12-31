// 智通直聘链接归一（树枝）：只放行官方 job5156.com 详情路径。
export function normalizeZhitongUrl(parsed: URL): string | null {
  if (parsed.protocol !== "https:") return null;
  const host = parsed.hostname.toLowerCase();
  if (host !== "job5156.com" && !host.endsWith(".job5156.com")) return null;
  if (!/^\/[^/]+\/job_[^/]+$/.test(parsed.pathname)) return null;
  const clean = new URL(parsed.toString());
  clean.search = "";
  clean.hash = "";
  return clean.toString();
}
