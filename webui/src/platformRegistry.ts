// 前端平台唯一注册点：平台键、顺序、显示名、短标签与筛选树枝。
// 新增平台只在这里追加一项，再补各自的平台分支（webui/src/<platform>/）。
// 私有码值（城市码、档位枚举）不得写进本文件。

import { ZHITONG_FILTER_BRANCH } from "./zhitong/filterMapping";
import { QIANCHENG_FILTER_BRANCH } from "./qiancheng/filterMapping";
import { LIEPIN_FILTER_BRANCH } from "./liepin/filterMapping";
import { normalizeZhitongUrl } from "./zhitong/url";
import { normalizeQianchengUrl } from "./qiancheng/url";
import { normalizeLiepinUrl } from "./liepin/url";

export const PLATFORM_KEYS = ["boss", "zhilian", "zhitong", "qiancheng", "liepin"] as const;

export type Platform = (typeof PLATFORM_KEYS)[number];

/** 树枝统一形态：专属键、默认值、统一条件映射与字段级不限制码。 */
export interface PlatformFilterBranch {
  exclusiveKeys: readonly string[];
  exclusiveDefaults: Record<string, string[]>;
  mapping: Record<string, Record<string, string[]>>;
  unrestrictedCodes: Record<string, readonly string[]>;
}

export interface PlatformBadgeStyle {
  ink: string;
  background: string;
  bar: string;
}

/** 平台徽标色：唯一注册点；组件只按平台键查表，不再写平台选择器。 */
export const PLATFORM_BADGE_STYLES: Record<Platform, PlatformBadgeStyle> = {
  boss: { ink: "#14532d", background: "#b9ecc7", bar: "transparent" },
  zhilian: { ink: "#e6efff", background: "#1e40af", bar: "transparent" },
  zhitong: { ink: "#0041cc", background: "#dbe7ff", bar: "#f6ab00" },
  qiancheng: { ink: "#8a3b00", background: "#ffe8d6", bar: "#fe6903" },
  liepin: { ink: "#0f5132", background: "#d1fae5", bar: "#10b981" },
};

/** 平台筛选树枝注册表；未登记的旧平台由树干内置历史映射兜底。 */
export const PLATFORM_FILTER_BRANCHES: Partial<Record<Platform, PlatformFilterBranch>> = {
  zhitong: ZHITONG_FILTER_BRANCH,
  qiancheng: QIANCHENG_FILTER_BRANCH,
  liepin: LIEPIN_FILTER_BRANCH,
};

/** 平台链接归一器；注册后由 safeCanonicalUrl 统一调用，树干不再写平台分支。 */
export const PLATFORM_URL_NORMALIZERS: Partial<Record<Platform, (parsed: URL) => string | null>> = {
  zhitong: normalizeZhitongUrl,
  qiancheng: normalizeQianchengUrl,
  liepin: normalizeLiepinUrl,
};

/** 界面平台顺序（与后端 platform_specs.PLATFORM_KEYS 保持一致）。 */
export const PLATFORMS = PLATFORM_KEYS;

export const DEFAULT_PLATFORM: Platform = "boss";

/** 完整显示名（标题、弹窗）。 */
export const PLATFORM_LABELS: Record<Platform, string> = {
  boss: "BOSS直聘",
  zhilian: "智联招聘",
  zhitong: "智通直聘",
  qiancheng: "前程无忧",
  liepin: "猎聘",
};

/** 短标签（徽标、紧凑列表）。 */
export const PLATFORM_SHORT_LABELS: Record<Platform, string> = {
  boss: "BOSS",
  zhilian: "智联",
  zhitong: "智通",
  qiancheng: "前程",
  liepin: "猎聘",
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
