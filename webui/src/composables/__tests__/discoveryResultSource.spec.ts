import { describe, expect, it } from "vitest";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import * as discoveryTrunk from "../../discovery";
import {
  annotateResultRunSource,
  emptyResultRunSlots,
  hasExportableResultRun,
  resetResultRunIds,
  setResultRunId,
} from "../discoveryResultSource";

describe("discoveryResultSource", () => {
  it("resets both slots", () => {
    const slots = emptyResultRunSlots();
    Object.assign(slots, { boss: "b1", zhilian: "z1", zhitong: "t1" });
    resetResultRunIds(slots);
    expect(slots).toEqual(emptyResultRunSlots());
  });

  it("writes one platform and clears the sibling", () => {
    const slots = emptyResultRunSlots();
    Object.assign(slots, { boss: "b1", zhilian: "z1", zhitong: "t1" });
    setResultRunId(slots, "boss", " b2 ", { clearOthers: true });
    expect(slots).toEqual({ boss: "b2", zhilian: "", zhitong: "", qiancheng: "" });
    expect(hasExportableResultRun(slots, "boss")).toBe(true);
    expect(hasExportableResultRun(slots, "zhilian")).toBe(false);
  });

  it("annotates the owning result round on a job", () => {
    const job = { job_id: "j1" };
    annotateResultRunSource(job, "run-1");
    expect(job).toMatchObject({ _result_run_id: "run-1" });
  });
});

const ROOT = join(__dirname, "..", "..");

function productionSources(dir: string): string[] {
  const out: string[] = [];
  for (const name of readdirSync(dir)) {
    const full = join(dir, name);
    if (statSync(full).isDirectory()) {
      if (name === "__tests__" || name === "tests") continue;
      out.push(...productionSources(full));
      continue;
    }
    if (!/\.(ts|vue)$/.test(name) || name.endsWith(".spec.ts")) continue;
    out.push(full);
  }
  return out;
}

describe("SC-001 structure: single implementation of result sources and result status", () => {
  it("resultRunIds is only rewritten through discoveryResultSource", () => {
    const offenders: string[] = [];
    for (const file of productionSources(ROOT)) {
      if (file.endsWith(join("composables", "discoveryResultSource.ts"))) continue;
      const text = readFileSync(file, "utf8");
      if (/resultRunIds\.value\s*=\s*\{/.test(text)) offenders.push(file.slice(ROOT.length + 1));
      if (/resultRunIds\.value\[[^\]]+\]\s*=/.test(text)) offenders.push(file.slice(ROOT.length + 1));
    }
    expect(offenders).toEqual([]);
  });

  it("job _result_run_id is only stamped by the projection helper", () => {
    const offenders: string[] = [];
    for (const file of productionSources(ROOT)) {
      if (file.endsWith(join("composables", "discoveryResultSource.ts"))) continue;
      const text = readFileSync(file, "utf8");
      if (/_result_run_id\s*=/.test(text)) offenders.push(file.slice(ROOT.length + 1));
    }
    expect(offenders).toEqual([]);
  });

  it("completion reads backend result_status, not track.status", () => {
    const results = readFileSync(join(ROOT, "composables", "useDiscoveryResults.ts"), "utf8");
    const tasks = readFileSync(join(ROOT, "composables", "useDiscoveryTasks.ts"), "utf8");
    expect(results).toMatch(/platformResultStatuses\[part\.platform\]\s*=\s*String\(part\.data\.result_status/);
    expect(tasks).toContain("platformResultStatuses");
    expect(tasks).not.toMatch(/platformStatuses\s*\?\?\s*\{\}/);
  });

  it("scraped-only 判断只读 result_status，不用执行 status 推结果状态", () => {
    const results = readFileSync(join(ROOT, "composables", "useDiscoveryResults.ts"), "utf8");
    const tasks = readFileSync(join(ROOT, "composables", "useDiscoveryTasks.ts"), "utf8");
    expect(results).not.toMatch(/newer\.data\.status\s*===\s*["']scraped_only/);
    expect(tasks).not.toMatch(/newer\.data\.status\s*===\s*["']scraped_only/);
    expect(results).not.toMatch(/track\.status[^\n]{0,40}scraped_only/);
    expect(results).toContain('newer.data.result_status === "scraped_only"');
    expect(tasks).toContain('fetched.newer.data.result_status === "scraped_only"');
    expect(results).not.toContain('status: String(track.status || payload.status');
  });
});

describe("049 T022 灵动岛三源收拢结构门禁", () => {
  it("a. 统一通知工厂 buildIslandNotice 补齐 kind/target/round（含 none 目标与显式轮次保留）", () => {
    const fn = (discoveryTrunk as Record<string, unknown>).buildIslandNotice as ((
      draft: Record<string, unknown>,
      defaults?: { round?: string; now?: number },
    ) => Record<string, unknown>) | undefined;
    expect(typeof fn).toBe("function");

    const pure = fn!({ title: "纯提示", kind: "notice" }, { round: "r-now", now: 1234 });
    expect("kind" in pure).toBe(true);
    expect("round" in pure).toBe(true);
    expect("target" in pure).toBe(true);
    expect(pure.kind).toBe("notice");
    expect(pure.target).toBe("none");
    expect(pure.round).toBe("r-now");
    expect(pure.at).toBe(1234);

    const done = fn!({ kind: "completed", title: "完成", round: "r-explicit" }, { round: "r-current" });
    expect(done.round).toBe("r-explicit");
    expect(done.target).toBe("results");
    const noneTarget = fn!({ kind: "notice", title: "纯提示2", target: "none" }, { round: "r-1" });
    expect(noneTarget.target).toBe("none");
  });

  it("a. 状态跃迁、App.showNotice、投递提醒 watch、043 pushNotice 与 sink 统一经 createNotice 归一", () => {
    const noticesSrc = readFileSync(join(ROOT, "composables", "useIslandNotices.ts"), "utf8");
    const appSrc = readFileSync(join(ROOT, "App.vue"), "utf8");
    const factoryCallsInPool = noticesSrc.match(/createNotice\(\{/g) || [];
    // completed、attention、sinkInterrupt、pushNotice 四处均走统一工厂
    expect(factoryCallsInPool.length).toBeGreaterThanOrEqual(4);
    expect(noticesSrc).toMatch(/buildIslandNotice\(/);
    expect(noticesSrc).toMatch(/currentRoundToken/);

    const appFactoryCalls = appSrc.match(/islandNotices\.createNotice\(\{/g) || [];
    // showNotice、投递提醒 watch、onSinkInterrupt、handleIslandNotice 四处入口
    expect(appFactoryCalls.length).toBeGreaterThanOrEqual(4);
  });

  it("b. 灵动岛点击跳转只走 App 统一导航信号 → 桥接 → useIslandNavigation，无 router/activeStep 旁路", () => {
    const islandSrc = readFileSync(join(ROOT, "components", "DynamicIsland.vue"), "utf8");
    const appSrc = readFileSync(join(ROOT, "App.vue"), "utf8");
    const bridgeSrc = readFileSync(join(ROOT, "composables", "useDiscoveryIslandBridge.ts"), "utf8");

    expect(islandSrc).not.toMatch(/useRouter|router\.push|\$router/);
    expect(islandSrc).not.toMatch(/activeStep\s*(\.value)?\s*=/);
    expect(islandSrc).toContain('emit("navigate"');

    const handler = appSrc.match(/function handleIslandNavigate[\s\S]*?\n\}/)?.[0] || "";
    expect(handler).toContain("requestCapsuleNavigation(");
    expect(handler).not.toMatch(/activeStep\s*(\.value)?\s*=/);
    expect(handler).not.toMatch(/router\.push|useRouter/);
    expect(appSrc).not.toMatch(/islandNotices\.notices\.value\s*=/);

    expect(bridgeSrc).toContain("useIslandNavigation(");
    expect(bridgeSrc).toContain("islandNavigation.navigate(");
    expect(bridgeSrc).toContain('if (target === "none") return;');
  });

  it("c. 生产源码无 track.status 推 result_status/resultStatus 的旁路，灵动岛状态消费 roundStatus", () => {
    const offenders: string[] = [];
    for (const file of productionSources(ROOT)) {
      if (/mock|fixture/i.test(file)) continue;
      const text = readFileSync(file, "utf8");
      if (/(?:result_status|resultStatus)\s*[:=]\s*[^;\n]{0,60}\btrack\.status\b/.test(text)) {
        offenders.push(file.slice(ROOT.length + 1));
      }
    }
    expect(offenders).toEqual([]);

    const noticesSrc = readFileSync(join(ROOT, "composables", "useIslandNotices.ts"), "utf8");
    expect(noticesSrc).toContain("roundStatus.value?.capsule");
  });
});
