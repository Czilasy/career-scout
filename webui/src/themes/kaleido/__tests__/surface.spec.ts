import { readFileSync } from "node:fs";
import path from "node:path";
import { mount } from "@vue/test-utils";
import { nextTick } from "vue";
import { afterEach, expect, it, vi } from "vitest";
import ThemeSurfaceHost from "../../ThemeSurfaceHost.vue";
import { useTheme } from "../../../composables/useTheme";
import { mountKaleidoscope } from "../renderKaleidoscope";

vi.mock("../renderKaleidoscope", () => ({ mountKaleidoscope: vi.fn() }));
afterEach(() => { vi.unstubAllGlobals(); vi.clearAllMocks(); });

it("mounts the special surface and disposes it when returning to a base theme", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: true, json: async () => ({ mode: "light" }) }));
  const dispose = vi.fn();
  vi.mocked(mountKaleidoscope).mockReturnValue(dispose);
  const { toggleTheme } = useTheme();
  toggleTheme("light");
  const wrapper = mount(ThemeSurfaceHost);
  expect(wrapper.find("canvas").exists()).toBe(false);
  toggleTheme("kaleido");
  await nextTick();
  expect(wrapper.find('[aria-hidden="true"] canvas').exists()).toBe(true);
  expect(mountKaleidoscope).toHaveBeenCalledTimes(1);
  toggleTheme("dark");
  await nextTick();
  expect(wrapper.find("canvas").exists()).toBe(false);
  expect(dispose).toHaveBeenCalledTimes(1);
  toggleTheme("kaleido");
  await nextTick();
  expect(mountKaleidoscope).toHaveBeenCalledTimes(2);
  wrapper.unmount();
  expect(dispose).toHaveBeenCalledTimes(2);
  toggleTheme("light");
});

it("keeps kaleido field above body background and below island backdrop/panel stacking", () => {
  const css = readFileSync(path.join(__dirname, "../theme.css"), "utf8");
  const globalCss = readFileSync(path.join(__dirname, "../../../styles.css"), "utf8");
  const rule = (source: string, selector: string) => {
    const escaped = selector.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const match = source.match(new RegExp(`${escaped}\\s*\\{([^}]*)\\}`));
    return match?.[1] ?? "";
  };
  const field = rule(css, ".kaleido-field");
  const body = rule(css, ':root[data-theme="kaleido"] body');
  const shell = rule(css, ':root[data-theme="kaleido"] .app-shell');
  const fieldZ = Number(field.match(/z-index:\s*(-?\d+)/)?.[1]);

  expect(fieldZ).toBeLessThan(0);
  expect(body).toMatch(/background:\s*transparent/);
  expect(shell).toMatch(/z-index:\s*auto/);
  expect(shell).toMatch(/background:\s*none/);
  expect(rule(globalCss, ".app-header")).toMatch(/z-index:\s*70/);
});
