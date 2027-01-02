import { describe, expect, it } from "vitest";
import { ERROR_MESSAGES } from "../errorCodes";
import { normalizeLiepinUrl } from "../liepin/url";
import {
  PLATFORM_BADGE_STYLES,
  PLATFORM_FILTER_BRANCHES,
  platformFullLabel,
  platformLabel,
} from "../platformRegistry";

describe("liepin progress and honest stop copy (Spec 054)", () => {
  it("exposes liepin full/short labels and badge colors without changing legacy platforms", () => {
    expect(platformFullLabel("liepin")).toBe("猎聘");
    expect(platformLabel("liepin")).toBe("猎聘");
    expect(platformLabel("LIEPIN ")).toBe("猎聘");
    expect(PLATFORM_BADGE_STYLES.liepin.ink).toBeTruthy();
    expect(PLATFORM_BADGE_STYLES.liepin.bar).toBeTruthy();
    expect(PLATFORM_FILTER_BRANCHES.liepin?.exclusiveKeys).toEqual([
      "finance_stage",
      "publish_time",
    ]);
    expect(platformLabel("boss")).toBe("BOSS");
    expect(platformLabel("zhilian")).toBe("智联");
    expect(platformLabel("zhitong")).toBe("智通");
    expect(platformLabel("qiancheng")).toBe("前程");
    expect(normalizeLiepinUrl(new URL("https://www.liepin.com/job/123.shtml"))).toBeNull();
    expect(normalizeLiepinUrl(new URL("https://www.liepin.com/job/19123.shtml")))
      .toBe("https://www.liepin.com/job/19123.shtml");
  });

  it("maps liepin stop reasons to user-facing copy instead of raw error codes", () => {
    const expectedFragments: Record<string, string> = {
      source_login_required: "登录",
      source_verification_required: "验证码",
      source_blocked: "风控",
      source_rate_limited: "限流",
      source_invalid_output: "页面解析异常",
      source_timeout: "超时",
    };
    for (const [code, fragment] of Object.entries(expectedFragments)) {
      expect(ERROR_MESSAGES[code], code).toContain(fragment);
      expect(ERROR_MESSAGES[code], code).not.toBe(code);
    }
  });
});
