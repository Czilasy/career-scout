import { readFileSync } from "node:fs";
import path from "node:path";

import { PLATFORMS, PLATFORM_BADGE_STYLES } from "../platformRegistry";

const root = path.join(__dirname, "..");
const styles = readFileSync(path.join(root, "styles.css"), "utf8");
const theme = readFileSync(path.join(root, "themes/base/theme.css"), "utf8");
const workspace = readFileSync(path.join(root, "components/JobWorkspace.vue"), "utf8");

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

  it("does not hardcode platform badge selectors in trunk styles or components", () => {
    expect(styles).not.toContain(".job-row-platform[data-platform=");
    expect(workspace).not.toContain(".job-also-on-copy[data-platform=");
  });

  it.each(["zhitong", "qiancheng"] as const)(
    "defines accent tokens for %s in every theme",
    (platform) => {
      const kaleido = readFileSync(path.join(root, "themes/kaleido/theme.css"), "utf8");
      expect(theme).toContain(`--${platform}-accent-ink`);
      expect(theme).toContain(`--${platform}-accent-wash`);
      expect(kaleido).toContain(`--${platform}-accent-ink`);
    },
  );

  it.each(PLATFORMS.filter((platform) => platform !== "boss"))(
    "themes insight and JD divider for %s",
    (platform) => {
      expect(theme).toContain(`.ai-insight[data-platform="${platform}"]`);
      expect(theme).toContain(`.jd-content[data-platform="${platform}"]`);
    },
  );

  it("keeps BOSS insight and divider as the base style", () => {
    expect(styles).toContain(".ai-insight {");
    expect(styles).toContain("--divider-accent: var(--boss-accent);");
    expect(theme).not.toContain('.ai-insight[data-platform="boss"]');
  });
});
