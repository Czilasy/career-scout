import { describe, expect, it } from "vitest";
import {
  LIEPIN_EXCLUSIVE_KEYS,
  LIEPIN_FILTER_BRANCH,
  LIEPIN_MAPPING,
} from "../liepin/filterMapping";
import { normalizeLiepinUrl } from "../liepin/url";
import {
  PLATFORM_FILTER_BRANCHES,
  PLATFORM_LABELS,
  PLATFORM_SHORT_LABELS,
  PLATFORM_URL_NORMALIZERS,
  isKnownPlatform,
} from "../platformRegistry";

describe("liepin frontend branch (Spec 054)", () => {
  it("registers liepin label, branch and url normalizer", () => {
    expect(isKnownPlatform("liepin")).toBe(true);
    expect(PLATFORM_LABELS.liepin).toBe("猎聘");
    expect(PLATFORM_SHORT_LABELS.liepin).toBe("猎聘");
    expect(PLATFORM_FILTER_BRANCHES.liepin).toBe(LIEPIN_FILTER_BRANCH);
    expect(PLATFORM_URL_NORMALIZERS.liepin).toBe(normalizeLiepinUrl);
    expect(LIEPIN_EXCLUSIVE_KEYS).toEqual(["finance_stage", "publish_time"]);
  });

  it("maps unified labels to legal liepin labels", () => {
    expect(LIEPIN_MAPPING.salary["5K-10K"]).toEqual(["5K-10k"]);
    expect(LIEPIN_MAPPING.experience["3-5年"]).toEqual(["3-5年"]);
    expect(LIEPIN_MAPPING.degree["本科"]).toEqual(["本科"]);
    expect(LIEPIN_MAPPING.scale["100-499人"]).toEqual(["100-499人"]);
    expect(LIEPIN_MAPPING.industry["互联网/AI/软件/IT服务"]).toEqual([
      "AI/互联网/IT / 计算机软件",
    ]);
    expect(LIEPIN_MAPPING.recruiter_activity["近一周"]).toEqual([]);
  });

  it("normalizes official liepin job and headhunter links", () => {
    expect(
      normalizeLiepinUrl(new URL("https://www.liepin.com/job/1986597955.shtml?from=x#top")),
    ).toBe("https://www.liepin.com/job/1986597955.shtml");
    expect(
      normalizeLiepinUrl(new URL("https://liepin.com/a/83569753.shtml")),
    ).toBe("https://www.liepin.com/a/83569753.shtml");
    expect(normalizeLiepinUrl(new URL("https://evil.com/job/1986597955.shtml"))).toBeNull();
    expect(normalizeLiepinUrl(new URL("https://www.liepin.com/company/1/"))).toBeNull();
  });
});
