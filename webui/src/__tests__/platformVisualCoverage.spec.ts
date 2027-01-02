import { readFileSync } from "node:fs";
import path from "node:path";

import { PLATFORMS, PLATFORM_BADGE_STYLES } from "../platformRegistry";

const root = path.join(__dirname, "..");
const theme = readFileSync(path.join(root, "themes/base/theme.css"), "utf8");

describe("platform visual coverage", () => {
  it.each(PLATFORMS)("defines light and dark brand tokens for %s", (platform) => {
    expect(theme).toContain(`:root[data-theme="light"][data-platform="${platform}"]`);
    expect(theme).toContain(`:root[data-theme="dark"][data-platform="${platform}"]`);
  });

  it.each(PLATFORMS)("registers a badge style for %s", (platform) => {
    const badge = PLATFORM_BADGE_STYLES[platform];
    expect(badge.ink).toBeTruthy();
    expect(badge.background).toBeTruthy();
    expect(badge.bar).toBeTruthy();
  });


  it.each(["zhitong", "qiancheng", "liepin"] as const)(
    "defines accent tokens for %s in every theme",
    (platform) => {
      const kaleido = readFileSync(path.join(root, "themes/kaleido/theme.css"), "utf8");
      expect(theme).toContain(`--${platform}-accent-ink`);
      expect(theme).toContain(`--${platform}-accent-wash`);
      expect(kaleido).toContain(`--${platform}-accent-ink`);
    },
  );


  });
