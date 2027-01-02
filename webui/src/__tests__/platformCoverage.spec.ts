import { describe, expect, it } from "vitest";
import {
  PLATFORMS,
  PLATFORM_BADGE_STYLES,
  PLATFORM_FILTER_BRANCHES,
  PLATFORM_LABELS,
  PLATFORM_SHORT_LABELS,
  PLATFORM_URL_NORMALIZERS,
  isKnownPlatform,
  platformFullLabel,
  platformLabel,
} from "../platformRegistry";
import type { Platform } from "../platformRegistry";
import { safeCanonicalUrl } from "../jobFeedback";

const URL_CASES: Record<Platform, { raw: string; expected: string }> = {
  boss: {
    raw: "https://www.zhipin.com/job_detail/abc123.html",
    expected: "https://www.zhipin.com/job_detail/abc123.html",
  },
  zhilian: {
    raw: "http://www.zhaopin.com/jobdetail/12345.htm?from=x#top",
    expected: "https://www.zhaopin.com/jobdetail/12345.htm",
  },
  zhitong: {
    raw: "https://www.job5156.com/dongguan/job_abc123.html?from=x#top",
    expected: "https://www.job5156.com/dongguan/job_abc123.html",
  },
  qiancheng: {
    raw: "https://jobs.51job.com/shanghai/123456.html?from=x#top",
    expected: "https://jobs.51job.com/shanghai/123456.html",
  },
  liepin: {
    raw: "https://www.liepin.com/job/1986597955.shtml?from=x#top",
    expected: "https://www.liepin.com/job/1986597955.shtml",
  },
};

describe("frontend platform registry consistency and URL normalizers (Spec 053 T056)", () => {
  it("PLATFORMS is unique and matches label, badge and filter-branch registries", () => {
    expect(PLATFORMS.length).toBeGreaterThan(0);
    expect(new Set(PLATFORMS).size).toBe(PLATFORMS.length);
    const expected = [...PLATFORMS].sort();
    expect(Object.keys(PLATFORM_LABELS).sort()).toEqual(expected);
    expect(Object.keys(PLATFORM_SHORT_LABELS).sort()).toEqual(expected);
    expect(Object.keys(PLATFORM_BADGE_STYLES).sort()).toEqual(expected);
    for (const key of Object.keys(PLATFORM_FILTER_BRANCHES)) {
      expect(isKnownPlatform(key)).toBe(true);
    }
    for (const key of PLATFORMS) {
      expect(isKnownPlatform(key)).toBe(true);
      expect(platformLabel(key)).toBe(PLATFORM_SHORT_LABELS[key]);
      expect(platformFullLabel(key)).toBe(PLATFORM_LABELS[key]);
    }
  });

  it("every platform URL case canonicalizes via safeCanonicalUrl (branch normalizer registration intact)", () => {
    expect(Object.keys(URL_CASES).sort()).toEqual([...PLATFORMS].sort());
    for (const key of PLATFORMS) {
      const sample = URL_CASES[key];
      expect(safeCanonicalUrl(key, sample.raw)).toBe(sample.expected);
      expect(safeCanonicalUrl(key, "https://untrusted.invalid/job/1")).toBeNull();
      expect(safeCanonicalUrl(key, "https://user:pw@" + new URL(sample.raw).host + new URL(sample.raw).pathname)).toBeNull();
    }
    for (const key of Object.keys(PLATFORM_URL_NORMALIZERS)) {
      expect(isKnownPlatform(key)).toBe(true);
    }
  });

  it("zhitong and qiancheng register branch URL normalizers explicitly", () => {
    // 若从 PLATFORM_URL_NORMALIZERS 删除任一树枝归一器，上一用例的 canonical URL 断言会同时变红；
    // 此处再直接校验注册项存在且为函数，确保两处同时守护注册动作。
    for (const key of ["zhitong", "qiancheng", "liepin"] as const) {
      expect(typeof PLATFORM_URL_NORMALIZERS[key]).toBe("function");
    }
  });
});
