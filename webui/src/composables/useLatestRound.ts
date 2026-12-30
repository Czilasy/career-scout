// Spec050：最新一轮描述符读取、上下文应用与放弃动作的唯一边界。
import type { Ref } from "vue";
import { apiRequest } from "../api";
import type { Platform } from "../types";
import { PLATFORMS } from "../types";
import type { FetchLatestOutcome, MergedLatestResult } from "./useDiscoveryState";
import { setThemePlatform } from "./useTheme";

export type LatestRoundState = "active" | "completed" | "empty";
export type LatestRoundMode = "all" | Platform | null;

export interface LatestRoundTrackSummary {
  platform: Platform;
  status: string;
  stage?: string | null;
  result_run_id?: string | null;
}

export interface LatestRoundDescriptor {
  state: LatestRoundState;
  flow_id: string | null;
  selection: LatestRoundMode;
  mode?: LatestRoundMode;
  legacy: boolean;
  status: string | null;
  archived: boolean | null;
  result_run_ids: Partial<Record<Platform, string>>;
  tracks: LatestRoundTrackSummary[];
}

export function latestRoundMode(descriptor: LatestRoundDescriptor | null | undefined): LatestRoundMode {
  const selection = descriptor?.selection;
  if (selection === "all" || (PLATFORMS as readonly string[]).includes(String(selection))) {
    return selection as LatestRoundMode;
  }
  return null;
}

function normalizeDescriptor(raw: unknown): LatestRoundDescriptor {
  if (!raw || typeof raw !== "object") throw new Error("最新轮描述符无效");
  const value = raw as Record<string, unknown>;
  const state = String(value.state || "");
  if (state !== "active" && state !== "completed" && state !== "empty") {
    throw new Error("最新轮描述符无效");
  }
  const selection = latestRoundMode({ ...value, selection: value.selection as LatestRoundMode } as LatestRoundDescriptor);
  const flowId = typeof value.flow_id === "string" && value.flow_id.trim() ? value.flow_id.trim() : null;
  if (state !== "empty" && (!flowId || !selection)) throw new Error("最新轮描述符无效");
  const resultRunIds: Partial<Record<Platform, string>> = {};
  if (value.result_run_ids && typeof value.result_run_ids === "object") {
    for (const platform of ["boss", "zhilian", "zhitong"] as const) {
      const runId = (value.result_run_ids as Record<string, unknown>)[platform];
      if (typeof runId === "string" && runId.trim()) resultRunIds[platform] = runId;
    }
  }
  return {
    state,
    flow_id: flowId,
    selection,
    mode: selection,
    legacy: Boolean(value.legacy),
    status: value.status == null ? null : String(value.status),
    archived: typeof value.archived === "boolean" ? value.archived : null,
    result_run_ids: resultRunIds,
    tracks: Array.isArray(value.tracks)
      ? (value.tracks as Array<Record<string, unknown>>)
        .filter((track) => track && (PLATFORMS as readonly string[]).includes(String(track.platform)))
        .map((track) => ({
          platform: track.platform as Platform,
          status: String(track.status || ""),
          stage: track.stage == null ? null : String(track.stage),
          result_run_id: track.result_run_id == null ? null : String(track.result_run_id),
        }))
      : [],
  };
}

export async function fetchLatestRound(profileId: string): Promise<LatestRoundDescriptor> {
  const id = String(profileId || "").trim();
  if (!id) throw new Error("profile_id 不能为空");
  const payload = await apiRequest<{
    ok?: boolean;
    latest_round?: unknown;
    error?: string;
    message?: string;
  }>(`/api/result-history/latest-round?profile_id=${encodeURIComponent(id)}`);
  if (payload?.ok === false) throw new Error(String(payload.message || "最新轮读取失败"));
  return normalizeDescriptor(payload?.latest_round);
}

export async function abandonUnfinishedFlow(flowId: string, profileId: string): Promise<void> {
  const id = String(flowId || "").trim();
  const owner = String(profileId || "").trim();
  if (!id || !owner) throw new Error("放弃本轮缺少流程或画像");
  const payload = await apiRequest<{ ok?: boolean; message?: string }>(
    `/api/flows/${encodeURIComponent(id)}/abandon`,
    { method: "POST", json: { profile_id: owner } },
  );
  if (payload?.ok === false) throw new Error(String(payload.message || "放弃本轮失败"));
}

type FlowProjection = {
  id?: string;
  profile_id?: string;
  selection?: string;
  [key: string]: unknown;
};

export interface LatestRoundContextApplierContext {
  parallelMode: Ref<boolean>;
  state: {
    draftPlatform?: Ref<Platform>;
    resultPlatformFilter: Ref<"all" | Platform>;
    setParallelAllSelected: (all: boolean) => void;
    platformState?: { setResultPlatform?: (platform: Platform | null) => void };
  };
  /** Optional injection (the view supplies search.setDraftPlatform). */
  setDraftPlatform?: (platform: Platform) => void;
  flow: {
    flow: Ref<FlowProjection | null>;
    restore: (flow: any) => void;
    refresh?: () => Promise<any>;
  };
}

export function createLatestRoundContextApplier(ctx: LatestRoundContextApplierContext) {
  return async function applyLatestRoundContext(descriptor: LatestRoundDescriptor): Promise<void> {
    // 回到最新不恢复旧分类/筛选/滚动，只把结果平台筛选归位到全部。
    ctx.state.resultPlatformFilter.value = "all";
    const mode = latestRoundMode(descriptor);
    if (mode === "all") {
      ctx.parallelMode.value = true;
      ctx.state.setParallelAllSelected(true);
      ctx.state.platformState?.setResultPlatform?.(null);
      setThemePlatform("all");
    } else if ((PLATFORMS as readonly string[]).includes(String(mode))) {
      ctx.parallelMode.value = false;
      ctx.state.setParallelAllSelected(false);
      ctx.setDraftPlatform?.(mode as Platform);
      ctx.state.platformState?.setResultPlatform?.(mode as Platform);
      setThemePlatform(mode as Platform);
    }

    const flowId = String(descriptor.flow_id || "").trim();
    const realFlow = descriptor.state !== "empty" && !descriptor.legacy && Boolean(flowId);
    if (!realFlow) {
      if (descriptor.state === "empty" || descriptor.legacy) ctx.flow.restore(null);
      return;
    }
    if (String(ctx.flow.flow?.value?.id || "") === flowId) return;
    if (typeof ctx.flow.refresh !== "function") return;
    try {
      const refreshed = await ctx.flow.refresh();
      if (refreshed) ctx.flow.restore(refreshed);
      else ctx.flow.restore(null);
    } catch {
      // Flow 投影同步失败不阻断按 descriptor.flow_id 直读结果。
    }
  };
}

export function latestOutcomeValue(outcome: FetchLatestOutcome): MergedLatestResult | null {
  return outcome.kind === "ok" ? outcome.value : null;
}

export function latestOutcomeAllowsAutoStart(outcome: FetchLatestOutcome, hasLive: boolean): boolean {
  return outcome.kind === "empty" && !hasLive;
}

export function latestOutcomePreservesScene(outcome: FetchLatestOutcome): boolean {
  return outcome.kind !== "failed" && outcome.kind !== "stale";
}
