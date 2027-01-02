import type { CapsuleStatusPayload } from "../useDiscoveryState";
import { createIslandNotices } from "../useIslandNotices";
import { ref } from "vue";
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
    expect(slots).toEqual({ boss: "b2", zhilian: "", zhitong: "", qiancheng: "", liepin: "" });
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

  it("池内 createNotice、pushNotice 与 sinkInterrupt 统一产出补齐字段的通知", () => {
    const roundStatus = ref<CapsuleStatusPayload | null>(null);
    const roundId = ref("round-notice-36");
    const pool = createIslandNotices(roundStatus, roundId);
    const direct = pool.createNotice({ kind: "notice", title: "入口一" });
    expect(direct.kind).toBe("notice");
    expect(direct.target).toBe("none");
    expect(direct.round).toBe("round-notice-36");
    pool.pushNotice({ id: "n36-push", title: "提醒二", target: "none" });
    pool.sinkInterrupt({ id: "n36-int", kind: "interrupt", title: "打断", target: "reminders" });
    expect(pool.notices.value.length).toBeGreaterThanOrEqual(2);
    for (const n of pool.notices.value) {
      expect(typeof n.kind).toBe("string");
      expect(n.kind.length).toBeGreaterThan(0);
      expect(["task", "results", "attention", "reminders", "none"]).toContain(n.target);
      expect(n.round).toBe("round-notice-36");
    }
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
  });
});
