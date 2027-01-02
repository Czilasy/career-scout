// 猎聘链接归一（树枝）：只放行官方 www.liepin.com / liepin.com 详情路径。
export function normalizeLiepinUrl(parsed: URL): string | null {
  if (parsed.protocol !== "https:") return null;
  const host = parsed.hostname.toLowerCase();
  if (host !== "www.liepin.com" && host !== "liepin.com") return null;
  if (!/^\/(?:job\/19\d+|a\/\d+)\.shtml$/.test(parsed.pathname)) return null;
  const clean = new URL(parsed.toString());
  clean.hostname = "www.liepin.com";
  clean.search = "";
  clean.hash = "";
  return clean.toString();
}
