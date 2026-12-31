// 前端平台唯一注册点：平台键、顺序、显示名、短标签与品牌色。
// 新增平台只在这里追加一项，再补各自的平台分支（webui/src/<platform>/）。
// 私有码值（城市码、档位枚举）不得写进本文件。

export const PLATFORM_KEYS = ["boss", "zhilian", "zhitong", "qiancheng"] as const;

export type Platform = (typeof PLATFORM_KEYS)[number];

/** 界面平台顺序（与后端 platform_specs.PLATFORM_KEYS 保持一致）。 */
export const PLATFORMS = PLATFORM_KEYS;

export const DEFAULT_PLATFORM: Platform = "boss";

/** 完整显示名（标题、弹窗）。 */
export const PLATFORM_LABELS: Record<Platform, string> = {
  boss: "BOSS直聘",
  zhilian: "智联招聘",
  zhitong: "智通直聘",
  qiancheng: "前程无忧",
};

/** 短标签（徽标、紧凑列表）。 */
export const PLATFORM_SHORT_LABELS: Record<Platform, string> = {
  boss: "BOSS",
  zhilian: "智联",
  zhitong: "智通",
  qiancheng: "前程",
};

const UNKNOWN_PLATFORM_LABEL = "其它平台";

function normalizeKey(platform?: string | null): string {
  return String(platform ?? "").trim().toLowerCase();
}

export function isKnownPlatform(platform?: string | null): platform is Platform {
  return (PLATFORM_KEYS as readonly string[]).includes(normalizeKey(platform));
}

export function platformLabel(platform?: string | null): string {
  const key = normalizeKey(platform);
  if (!key) return "";
  return isKnownPlatform(key) ? PLATFORM_SHORT_LABELS[key] : UNKNOWN_PLATFORM_LABEL;
}

export function platformFullLabel(platform?: string | null): string {
  const key = normalizeKey(platform);
  if (!key) return "";
  return isKnownPlatform(key) ? PLATFORM_LABELS[key] : UNKNOWN_PLATFORM_LABEL;
}

/** 平台色（与 theme.css 的 --brand 保持同源；供徽标/图表等非 CSS 场景使用）。 */
export const PLATFORM_COLORS: Record<Platform, string> = {
  boss: "#00beab",
  zhilian: "#0f4ca3",
  zhitong: "#0052ff",
  // 2026-12-31 取样官网图标底色 rgb(254,105,3)。
  qiancheng: "#fe6903",
};
