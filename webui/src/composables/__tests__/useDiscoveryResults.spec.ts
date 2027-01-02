import { computed, ref } from "vue";
import { hasLiveTaskState, hasUnfinishedRound, useDiscoveryState } from "../useDiscoveryState";
import { useDiscoveryResults as realUseDiscoveryResults } from "../useDiscoveryResults";
import type { ResultsNeeds, RoundFlowLike } from "../discoveryDeps";
import { apiRequest } from "../../api";
import { setThemePlatform } from "../useTheme";
import { useDiscoverySceneState } from "../useDiscoverySceneState";
import type { LatestRoundDescriptor } from "../useLatestRound";

vi.mock("../../api", () => ({
  apiRequest: vi.fn(),
  errorMessage: (_error: unknown, fallback: string) => fallback,
  settingsApi: { get: vi.fn(), save: vi.fn() },
  userFacingMessage: (_error: unknown, fallback: string) => fallback,
  ApiError: class ApiError extends Error {},
}));

const apiRequestMock = vi.mocked(apiRequest);

const roundFlow: RoundFlowLike = {
  busyAction: "",
  roundContext: null,
  roundContexts: {},
  suppressProfileWatch: false,
  startRecrawl: vi.fn(async () => {}),
  clearRoundContext: vi.fn(),
  restoreRoundContext: vi.fn(() => false),
  registerRoundContext: vi.fn(),
  openScreenFinishChoice: vi.fn(() => false),
};

const bridgeFlowPayloads = new Map<string, any>();
let legacyFlowSeq = 0;

function emptyDescriptor() {
  return {
    state: "empty" as const, flow_id: null, selection: null, legacy: false,
    status: null, archived: null, result_run_ids: {}, tracks: [],
  };
}

function legacyPayloadToFlow(raw: any, flowId: string, profileId: string, platform: "boss" | "zhilian") {
  const jobs = (Array.isArray(raw.result?.jobs) ? raw.result.jobs : []).map(
    (job: any) => (job && typeof job === "object" ? { ...job, platform: job.platform || platform } : job),
  );
  const dropped = (Array.isArray(raw.result?.dropped) ? raw.result.dropped : []).map(
    (job: any) => (job && typeof job === "object" ? { ...job, platform: job.platform || platform } : job),
  );
  const resultStatus = raw.result_status
    || (raw.status === "scraped_only" ? "scraped_only" : raw.status === "done" ? "done" : undefined);
  return {
    flow_id: flowId,
    profile_id: profileId,
    selection: platform,
    status: resultStatus === "done" ? "done" : (raw.status || "done"),
    result_status: resultStatus,
    integrity: raw.integrity ?? null,
    notice_sent: raw.notice_sent,
    ago: raw.ago,
    started_at: raw.started_at,
    finished_at: raw.finished_at,
    execution_config: raw.execution_config ?? null,
    round_context: raw.round_context ?? null,
    tracks: [{
      platform,
      status: raw.result_status || raw.status || "done",
      stage: "complete",
      result_run_id: String(raw.source_run_id || "").trim() || null,
      result_status: resultStatus || "unknown",
      scrape_run_id: raw.scrape_task_id || "",
      screen_run_id: raw.screen_task_id || "",
      started_at: raw.started_at,
      finished_at: raw.finished_at,
      jobs,
      dropped,
      job_count: jobs.length + dropped.length,
    }],
    jobs,
    dropped,
  };
}

/** 测试桩桥：把旧 latest 响应转换成新协议描述符 + Flow 结果载荷。 */
async function testFetchLatestRound(profileId: string) {
  const raw: any = await apiRequestMock(
    `/api/result-history/latest-round?profile_id=${encodeURIComponent(profileId)}`,
  );
  if (raw?.latest_round) return raw.latest_round;
  if (raw && typeof raw === "object" && typeof raw.state === "string") return raw;
  if (raw?.results && typeof raw.results === "object") {
    const results = raw.results;
    const flowId = String(results.flow_id || "flow");
    const selection = results.selection === "all" || results.selection === "boss" || results.selection === "zhilian"
      ? results.selection : "boss";
    const tracks = Array.isArray(results.tracks) ? results.tracks : [];
    bridgeFlowPayloads.set(flowId, results);
    const status = String(results.status || "done");
    const runIds: Record<string, string> = {};
    for (const track of tracks) {
      if (track?.result_run_id) runIds[track.platform] = String(track.result_run_id);
    }
    return {
      state: "completed" as const,
      flow_id: flowId,
      selection,
      legacy: false,
      status,
      archived: null,
      result_run_ids: runIds,
      tracks: tracks.map((track: any) => ({
        platform: track.platform,
        status: String(track.status || ""),
        stage: track.stage ?? null,
        result_run_id: track.result_run_id ?? null,
      })),
    };
  }
  if (raw?.has_result) {
    const inferredPlatform = raw.platform
      || raw.round_context?.platform
      || raw.result?.jobs?.find((job: any) => job?.platform)?.platform
      || raw.result?.dropped?.find((job: any) => job?.platform)?.platform;
    const platform: "boss" | "zhilian" = inferredPlatform === "zhilian" ? "zhilian" : "boss";
    const sourceRunId = String(raw.source_run_id || "").trim();
    const flowId = sourceRunId || `legacy-${++legacyFlowSeq}`;
    const flowPayload = legacyPayloadToFlow(raw, flowId, profileId, platform);
    bridgeFlowPayloads.set(flowId, flowPayload);
    return {
      state: "completed" as const,
      flow_id: flowId,
      selection: platform,
      legacy: true,
      status: flowPayload.status,
      archived: null,
      result_run_ids: sourceRunId ? { [platform]: sourceRunId } : {},
      tracks: [{
        platform, status: String(raw.result_status || raw.status || "done"),
        stage: null, result_run_id: sourceRunId || null,
      }],
    };
  }
  return emptyDescriptor();
}

async function defaultFlowResultsFetch(flowId: string, profileId = "platform-result-test") {
  if (bridgeFlowPayloads.has(flowId)) return bridgeFlowPayloads.get(flowId);
  const raw: any = await apiRequestMock(
    `/api/flows/${encodeURIComponent(flowId)}/results?profile_id=${encodeURIComponent(profileId)}`,
  );
  return raw?.results ?? raw;
}

function createResults(
  state: any,
  deps: any,
  currentFlowId?: any,
  fetchFlowResults?: any,
  currentFlowSelection?: any,
) {
  const stateProfileId = String(state?.profileId?.value || "");
  const baseFetchLatest = deps.fetchLatestRound;
  const effectiveDeps = {
    ...deps,
    fetchLatestRound: async (profileId: string) => {
      const startFlowId = String(currentFlowId?.value || "");
      const startSelection = currentFlowSelection?.value;
      const descriptor = await baseFetchLatest(profileId);
      if (descriptor.state === "empty" && startFlowId) {
        return {
          state: "completed" as const,
          flow_id: startFlowId,
          selection: startSelection === "boss" || startSelection === "zhilian" || startSelection === "all"
            ? startSelection : "all",
          legacy: false,
          status: "done",
          archived: null,
          result_run_ids: {},
          tracks: [],
        };
      }
      return descriptor;
    },
  };
  return realUseDiscoveryResults(
    state,
    effectiveDeps,
    currentFlowId,
    fetchFlowResults ?? ((flowId: string) => defaultFlowResultsFetch(flowId, stateProfileId)),
    currentFlowSelection,
  );
}

function makeDeps(overrides: Partial<ResultsNeeds> = {}): ResultsNeeds {
  return {
    emit: vi.fn(),
    notify: vi.fn(),
    pollRecrawl: vi.fn(async () => {}),
    pollTask: vi.fn(async () => {}),
    props: { profileId: "platform-result-test" },
    roundFlow,
    setDraftPlatform: vi.fn(),
    fetchLatestRound: vi.fn(async (profileId: string) => testFetchLatestRound(profileId)),
    applyLatestRoundContext: vi.fn(async () => {}),
    ...overrides,
  };
}

function result(platform: "boss" | "zhilian", runId: string) {
  return {
    ok: true,
    has_result: true,
    source_run_id: runId,
    platform,
    status: "scraped_only",
    started_at: 2_000,
    finished_at: 3_000,
    result: {
      ok: true,
      jobs: [{
        job_id: `${platform}-job`,
        platform,
        title: `${platform} 岗位`,
        verdict: "",
      }],
      dropped: [],
      total_scraped: 1,
      total_kept: 0,
      total_matched: 0,
      total_dropped: 0,
    },
  };
}

describe("useDiscoveryResults latest platform identity", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    document.documentElement.setAttribute("data-platform", "boss");
    setThemePlatform("boss");
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("loads only the newest single-platform round instead of merging a stale platform round", async () => {
    const boss = { ...result("boss", "boss-old"), started_at: 1_000 };
    const zhilian = result("zhilian", "zhilian-latest");
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("platform=boss")) return boss;
      if (url.includes("platform=zhilian")) return zhilian;
      return zhilian;
    });

    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps());

    await results.loadLatestResult();

    const latestCalls = apiRequestMock.mock.calls.filter(([url]) =>
      String(url).includes("/api/result-history/latest-round"));
    expect(latestCalls).toEqual([
      ["/api/result-history/latest-round?profile_id=platform-result-test"],
    ]);
    expect(state.pipelineResult.value?.jobs?.map((job) => job.platform)).toEqual(["zhilian"]);
    expect(state.pipelineResult.value?.total_scraped).toBe(1);
    expect(state.platformState.result).toBe("zhilian");
    expect(document.documentElement.getAttribute("data-platform")).toBe("zhilian");
  });

  it("does not let a scraped_only snapshot overwrite an existing four-bucket result", async () => {
    apiRequestMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/result-history/latest-round")) return result("boss", "raw-boss-newer");
      if (String(url).includes("/api/task-state/")) return { total: 0 };
      return {};
    });
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps());
    state.pipelineResult.value = {
      ok: true,
      platform: "boss",
      jobs: [
        { job_id: "bm1", platform: "boss", title: "BOSS 已筛岗位", verdict: "match" },
        { job_id: "zm1", platform: "zhilian", title: "智联已筛岗位", verdict: "match" },
      ],
      dropped: [{ job_id: "bd1", platform: "boss", title: "剔除岗位", verdict: "dropped" }],
      total_scraped: 3, total_kept: 2, total_matched: 2, total_dropped: 1,
    } as unknown as NonNullable<typeof state.pipelineResult.value>;
    state.resultLoaded.value = true;
    state.currentRoundStatus.value = "screened";
    state.resultPlatformFilter.value = "all";

    await results.loadLatestResult({ preservePresentation: true });

    expect(state.currentRoundStatus.value).toBe("screened");
    expect(state.isScrapedOnly.value).toBe(false);
    expect(state.resultTabs.value.map((tab) => tab.label)).toEqual(["匹配", "不匹配", "待确认", "已筛除"]);
    expect(state.groups.value.matched.map((job) => job.title).sort()).toEqual(["BOSS 已筛岗位", "智联已筛岗位"]);
    expect(state.pipelineResult.value?.jobs).toHaveLength(2);
  });

  it("库中仅剩 BOSS 未筛未归档轮时，切 BOSS/智联/全部目标再拉取都不会串成 BOSS 待筛选 N", async () => {
    // 复刻用户现场：返回的全局 latest 是 BOSS scraped_only e06149da（已筛选轮已归档）。
    apiRequestMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/result-history/latest-round")) return result("boss", "e06149da");
      if (String(url).includes("/api/task-state/")) return { total: 5 };
      return {};
    });
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps());
    state.pipelineResult.value = {
      ok: true, platform: "boss", flow_selection: "all",
      jobs: [
        { job_id: "bm-keep", platform: "boss", title: "BOSS 四桶保留岗", verdict: "match" },
        { job_id: "zm-keep", platform: "zhilian", title: "智联四桶保留岗", verdict: "match" },
      ],
      dropped: [], total_scraped: 2, total_kept: 2, total_matched: 2, total_dropped: 0,
    } as unknown as NonNullable<typeof state.pipelineResult.value>;
    state.resultLoaded.value = true;
    state.currentRoundStatus.value = "screened";

    for (const target of ["boss", "zhilian", "all"] as const) {
      state.draftPlatform.value = target === "all" ? "boss" : target;
      state.setParallelAllSelected(target === "all");
      await results.loadLatestResult();
      expect(state.currentRoundStatus.value).toBe("screened");
      expect(state.isScrapedOnly.value).toBe(false);
      state.resultPlatformFilter.value = "boss";
      expect(state.groups.value.matched.map((job) => job.title)).toEqual(["BOSS 四桶保留岗"]);
      state.resultPlatformFilter.value = "zhilian";
      expect(state.groups.value.matched.map((job) => job.title)).toEqual(["智联四桶保留岗"]);
      state.resultPlatformFilter.value = "all";
    }
  });

  it("still shows single 待筛选 bucket for a genuine non-history scraped_only scene when stage is empty", async () => {
    const twoRaw = result("boss", "raw-only-stage");
    twoRaw.result.jobs.push({ job_id: "boss-job-2", platform: "boss", title: "第二条未筛", verdict: "" });
    twoRaw.result.total_scraped = 2;
    apiRequestMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/result-history/latest-round")) return twoRaw;
      if (String(url).includes("/api/task-state/")) return { total: 2 };
      return {};
    });
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps());

    await results.loadLatestResult();

    expect(state.currentRoundStatus.value).toBe("scraped_only");
    expect(state.isScrapedOnly.value).toBe(true);
    expect(state.resultTabs.value).toEqual([{ id: "matched", label: "待筛选", count: 2 }]);
  });

  it("does not let background loadLatestResult overwrite history round status while historyMode is on", async () => {
    const latest = result("boss", "boss-scraped-latest");
    apiRequestMock.mockImplementation(async () => latest);
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps());

    await results.loadLatestResult();
    expect(state.currentRoundStatus.value).toBe("scraped_only");

    state.historyRound.value = { runId: "history-run", platform: "boss", status: "done", jobCount: 2090 };
    state.currentRoundStatus.value = "screened";
    const historyResultBefore = state.pipelineResult.value;
    const historyRunIdBefore = state.pipelineResultRunId.value;

    await results.loadLatestResult();

    expect(state.historyMode.value).toBe(true);
    expect(state.currentRoundStatus.value).toBe("screened");
    expect(state.isScrapedOnly.value).toBe(false);
    expect(state.pipelineResult.value).toBe(historyResultBefore);
    expect(state.pipelineResultRunId.value).toBe(historyRunIdBefore);
  });

  it("loads current Flow results without falling back to another platform or round", async () => {
    const currentFlowId = ref("flow-current");
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-current",
        profile_id: "platform-result-test",
        selection: "all",
        status: "running",
        tracks: [
          {
            platform: "boss",
            status: "done",
            stage: "complete",
            result_run_id: "boss-result",
            ai_screened: true,
            screened_count: 1,
            jobs: [{ job_id: "boss-job", platform: "boss", title: "BOSS 岗位", verdict: "match" }],
            dropped: [],
          },
          {
            platform: "zhilian",
            status: "failed",
            stage: "ai",
            scrape_run_id: "zhilian-scrape",
            ai_screened: false,
            screened_count: 0,
            unfinished_ai_screening: true,
            message: "未完成 AI 筛选",
            jobs: [{ job_id: "zhilian-job", platform: "zhilian", title: "智联岗位", verdict: "" }],
            dropped: [],
          },
        ],
        jobs: [],
        screened_count: 1,
      },
    });

    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps(), currentFlowId);

    await results.loadLatestResult();

    expect(apiRequestMock).toHaveBeenCalledWith(
      "/api/result-history/latest-round?profile_id=platform-result-test",
    );
    expect(apiRequestMock.mock.calls.some(([url]) => String(url).includes("latest-pipeline-result"))).toBe(false);
    expect(state.pipelineResult.value?.jobs?.map((job) => job.platform)).toEqual(["boss", "zhilian"]);
    expect(state.pipelineResult.value?.total_scraped).toBe(2);
    expect(state.pipelineResult.value?.total_matched).toBe(1);
    expect(state.resultRunIds.value).toEqual({ boss: "boss-result", zhilian: "", zhitong: "", qiancheng: "", liepin: "" });
    expect(state.pipelineResult.value?.jobs?.[0]?._result_run_id).toBe("boss-result");
    expect(state.pipelineResult.value?.jobs?.[1]?._result_run_id).toBe("zhilian-scrape");
    expect(state.screenSnapshot.value?.status).toBe("failed");
    expect(state.screenSnapshot.value?.error).toBe("未完成 AI 筛选");
  });

  it("annotates history-round jobs with that round so recrawl uses the real result run", async () => {
    const state = useDiscoveryState({ profileId: "history-source-test" }, () => {});
    const results = createResults(state, makeDeps());
    results.enterHistoryRound({
      ok: true,
      has_result: true,
      source_run_id: "history-run",
      platform: "boss",
      status: "partial",
      result: {
        jobs: [{ job_id: "h1", platform: "boss", title: "历史岗位", verdict: "uncertain" }],
        dropped: [],
      },
    } as never);

    expect(state.resultRunIds.value).toEqual({ boss: "history-run", zhilian: "", zhitong: "", qiancheng: "", liepin: "" });
    expect(state.pipelineResultRunId.value).toBe("history-run");
    expect(state.pipelineResult.value?.jobs?.[0]?._result_run_id).toBe("history-run");
  });

  it("does not rewrite the job platform supplied by the Flow results API", async () => {
    const currentFlowId = ref("flow-platform-identity");
    const state = useDiscoveryState({ profileId: "flow-platform-identity-test" }, () => {});
    const results = createResults(
      state,
      makeDeps(),
      currentFlowId,
      async () => ({
        flow_id: "flow-platform-identity",
        selection: "all",
        status: "done",
        tracks: [
          {
            platform: "boss",
            status: "done",
            result_run_id: "boss-result",
            jobs: [{ job_id: "boss-job", platform: "zhilian", title: "BOSS 岗位" }],
            dropped: [{ job_id: "boss-dropped", platform: "zhilian", title: "BOSS 已筛除" }],
          },
          {
            platform: "zhilian",
            status: "done",
            result_run_id: "zhilian-result",
            jobs: [{ job_id: "zhilian-job", platform: "boss", title: "智联岗位" }],
            dropped: [],
          },
        ],
      }),
      ref<"all" | "boss" | "zhilian">("all"),
    );

    await results.loadLatestResult();

    expect(state.pipelineResult.value?.jobs?.map((job) => [job.title, job.platform])).toEqual([
      ["BOSS 岗位", "zhilian"],
      ["智联岗位", "boss"],
    ]);
    expect(state.pipelineResult.value?.dropped?.map((job) => [job.title, job.platform])).toEqual([
      ["BOSS 已筛除", "zhilian"],
    ]);
  });

  it("does not let a delayed all-platform Flow overwrite the selected single-platform Flow", async () => {
    const currentFlowId = ref("flow-all");
    const currentFlowSelection = ref<"all" | "boss" | "zhilian">("all");
    let releaseAll!: (payload: Record<string, unknown>) => void;
    const allResponse = new Promise<Record<string, unknown>>((resolve) => { releaseAll = resolve; });
    const fetchFlowResults = vi.fn(async (flowId: string) => {
      if (flowId === "flow-all") return allResponse;
      return {
        flow_id: "flow-boss",
        selection: "boss",
        status: "done",
        tracks: [{
          platform: "boss",
          status: "done",
          result_run_id: "boss-new-result",
          jobs: [{ job_id: "boss-new", platform: "boss", title: "当前 BOSS 结果" }],
          dropped: [],
        }],
      };
    });
    const state = useDiscoveryState({ profileId: "flow-result-race" }, () => {});
    const results = createResults(
      state,
      makeDeps(),
      currentFlowId,
      fetchFlowResults,
      currentFlowSelection,
    );

    const allLoad = results.loadLatestResult();
    currentFlowId.value = "flow-boss";
    currentFlowSelection.value = "boss";
    await results.loadLatestResult();
    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toEqual(["当前 BOSS 结果"]);

    releaseAll({
      flow_id: "flow-all",
      selection: "all",
      status: "done",
      tracks: [{
        platform: "zhilian",
        status: "done",
        result_run_id: "stale-all-result",
        jobs: [{ job_id: "stale-all", platform: "zhilian", title: "过期 All 结果" }],
        dropped: [],
      }],
    });
    await allLoad;

    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toEqual(["当前 BOSS 结果"]);
    // 迟到的流程响应可以整条丢掉，但它顺手写进 state 的结果来源必须一起作废：
    // 「重抓待确认」按 resultRunIds 定位 source_run_id，写脏了就会打到上一流程的轮次。
    expect(state.resultRunIds.value).toEqual({ boss: "boss-new-result", zhilian: "", zhitong: "", qiancheng: "", liepin: "" });
    // 新协议先读描述符：旧请求在描述符阶段就被更新的请求作废，不再发起旧 Flow 读取。
    expect(fetchFlowResults).not.toHaveBeenCalledWith("flow-all");
    expect(fetchFlowResults).toHaveBeenCalledWith("flow-boss");
  });

  it("ignores an all-platform response that arrives after mode switch even before the single-platform response", async () => {
    const currentFlowId = ref("flow-all-before-single");
    const currentFlowSelection = ref<"all" | "boss" | "zhilian">("all");
    let releaseAll!: (payload: Record<string, unknown>) => void;
    let releaseBoss!: (payload: Record<string, unknown>) => void;
    const allResponse = new Promise<Record<string, unknown>>((resolve) => { releaseAll = resolve; });
    const bossResponse = new Promise<Record<string, unknown>>((resolve) => { releaseBoss = resolve; });
    const fetchFlowResults = vi.fn((flowId: string) => flowId === "flow-all-before-single" ? allResponse : bossResponse);
    const state = useDiscoveryState({ profileId: "flow-result-race-2" }, () => {});
    const results = createResults(
      state,
      makeDeps(),
      currentFlowId,
      fetchFlowResults,
      currentFlowSelection,
    );

    const allLoad = results.loadLatestResult();
    currentFlowId.value = "flow-boss-after-all";
    currentFlowSelection.value = "boss";
    const bossLoad = results.loadLatestResult();
    releaseAll({
      flow_id: "flow-all-before-single",
      selection: "all",
      status: "done",
      tracks: [{ platform: "zhilian", status: "done", jobs: [{ job_id: "stale", platform: "zhilian", title: "不应先显示" }], dropped: [] }],
    });
    await allLoad;
    expect(state.pipelineResult.value).toBeNull();
    releaseBoss({
      flow_id: "flow-boss-after-all",
      selection: "boss",
      status: "done",
      tracks: [{ platform: "boss", status: "done", jobs: [{ job_id: "boss-final", platform: "boss", title: "最终 BOSS 结果" }], dropped: [] }],
    });
    await bossLoad;
    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toEqual(["最终 BOSS 结果"]);
  });

  it("ignores a Flow response whose response flow_id differs from the requested Flow", async () => {
    const currentFlowId = ref("flow-requested");
    const currentFlowSelection = ref<"all" | "boss" | "zhilian">("all");
    const state = useDiscoveryState({ profileId: "flow-response-id-check" }, () => {});
    const results = createResults(
      state,
      makeDeps(),
      currentFlowId,
      async () => ({
        flow_id: "flow-other",
        selection: "all",
        status: "done",
        tracks: [{ platform: "boss", status: "done", jobs: [{ job_id: "wrong-flow", platform: "boss", title: "错误 Flow" }], dropped: [] }],
      }),
      currentFlowSelection,
    );

    await results.loadLatestResult();

    expect(state.pipelineResult.value).toBeNull();
  });

  it("descriptor concurrency: a delayed latest-round response cannot overwrite a newer load", async () => {
    let releaseOld!: (payload: Record<string, unknown>) => void;
    const pendingOld = new Promise<Record<string, unknown>>((resolve) => { releaseOld = resolve; });
    let latestCalls = 0;
    const fetchFlowResults = vi.fn(async (flowId: string) => ({
      flow_id: flowId,
      selection: "all",
      status: "done",
      tracks: [{
        platform: "boss",
        status: "done",
        result_run_id: "flow-all-result",
        jobs: [{ job_id: "flow-all-job", platform: "boss", title: "当前 All Flow 结果" }],
        dropped: [],
      }],
    }));
    const deps = makeDeps({
      fetchLatestRound: vi.fn(async (): Promise<LatestRoundDescriptor> => {
        latestCalls += 1;
        if (latestCalls === 1) return pendingOld as never;
        return {
          state: "completed", flow_id: "flow-all-global-race", selection: "all", legacy: false,
          status: "done", archived: null, result_run_ids: {}, tracks: [],
        };
      }),
    });
    const state = useDiscoveryState({ profileId: "global-flow-race" }, () => {});
    const results = createResults(
      state,
      deps,
      ref("flow-all-global-race"),
      fetchFlowResults,
      ref("all"),
    );

    const oldLoad = results.loadLatestResult();
    await results.loadLatestResult();
    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toEqual(["当前 All Flow 结果"]);

    releaseOld({
      state: "completed", flow_id: "old-flow", selection: "boss", legacy: true,
      status: "done", archived: null, result_run_ids: { boss: "old" }, tracks: [],
    });
    await oldLoad;

    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toEqual(["当前 All Flow 结果"]);
    expect(fetchFlowResults).toHaveBeenCalledWith("flow-all-global-race");
  });

  it("uses the most recently completed Flow track for metadata and only its task ids for counts", async () => {
    const currentFlowId = ref("flow-track-order");
    const taskStateIds: string[] = [];
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("/task-state/")) {
        taskStateIds.push(url.split("/task-state/")[1].split("?")[0]);
        return { status: "done", total: 1, success_count: 1, fail_count: 0, unstarted_count: 0 };
      }
      return {
        ok: true,
        results: {
          flow_id: "flow-track-order", status: "done",
          tracks: [
            {
              platform: "boss", status: "done", stage: "complete",
              result_run_id: "result-b", screen_run_id: "screen-b", scrape_run_id: "scrape-b",
              finished_at: 200,
              jobs: [{ job_id: "b-job", platform: "boss", title: "较早 BOSS 岗位" }], dropped: [],
            },
            {
              platform: "zhilian", status: "done", stage: "complete",
              result_run_id: "result-z", screen_run_id: "screen-z", scrape_run_id: "scrape-z",
              finished_at: 300,
              jobs: [{ job_id: "z-job", platform: "zhilian", title: "较新智联岗位" }], dropped: [],
            },
          ],
        },
      };
    });

    const state = useDiscoveryState({ profileId: "flow-track-order" }, () => {});
    const results = createResults(state, makeDeps(), currentFlowId);
    await results.loadLatestResult();

    expect(state.pipelineResult.value?.platform).toBe("zhilian");
    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toContain("较新智联岗位");
    expect(taskStateIds).toEqual(expect.arrayContaining(["scrape-z", "screen-z"]));
    expect(taskStateIds).not.toContain("result-z");
  });

  // 合并轮次（一个流程两条任务线）的计数只认全部任务线的汇总：拿任何一条单平台
  // 线的 /api/task-state 覆盖合并结果，第 3 步面板就会与第 4 步真实岗位数不一致。
  it("sums restored counts across every Flow track instead of one platform's snapshot", async () => {
    const currentFlowId = ref("flow-merged-counts");
    const lineCounts: Record<string, { total: number; success: number; fail: number }> = {
      "scrape-b": { total: 10, success: 8, fail: 2 },
      "screen-b": { total: 10, success: 8, fail: 2 },
      "scrape-z": { total: 4, success: 3, fail: 1 },
      "screen-z": { total: 4, success: 3, fail: 1 },
    };
    const requested: string[] = [];
    const job = (platform: "boss" | "zhilian", index: number, verdict: string) => ({
      job_id: `${platform}-${index}`, platform_job_id: `${platform}-${index}`, platform,
      title: `${platform} 岗位 ${index}`, verdict,
    });
    apiRequestMock.mockImplementation(async (url: string) => {
      const match = /\/api\/task-state\/([^?]+)/.exec(String(url));
      if (match) {
        const id = decodeURIComponent(match[1]);
        requested.push(id);
        const counts = lineCounts[id];
        return counts ? {
          status: "completed", total: counts.total, success_count: counts.success,
          fail_count: counts.fail, unstarted_count: 0, source_total: counts.total,
        } : null;
      }
      return {
        ok: true,
        results: {
          flow_id: "flow-merged-counts", selection: "all", status: "done",
          tracks: [
            {
              platform: "boss", status: "done", stage: "complete",
              result_run_id: "result-b", screen_run_id: "screen-b", scrape_run_id: "scrape-b",
              finished_at: 100,
              jobs: Array.from({ length: 8 }, (_, i) => job("boss", i, "match")),
              dropped: Array.from({ length: 2 }, (_, i) => job("boss", 100 + i, "not_match")),
            },
            {
              platform: "zhilian", status: "done", stage: "complete",
              result_run_id: "result-z", screen_run_id: "screen-z", scrape_run_id: "scrape-z",
              finished_at: 200,
              jobs: Array.from({ length: 3 }, (_, i) => job("zhilian", i, "match")),
              dropped: [job("zhilian", 100, "not_match")],
            },
          ],
        },
      };
    });

    const state = useDiscoveryState({ profileId: "flow-merged-counts" }, () => {});
    const results = createResults(state, makeDeps(), currentFlowId);
    await results.loadLatestResult();

    expect([...requested].sort()).toEqual(["scrape-b", "scrape-z", "screen-b", "screen-z"]);
    expect(state.screenSnapshot.value?.total).toBe(14);
    expect(state.screenSnapshot.value?.success_count).toBe(11);
    expect(state.screenSnapshot.value?.fail_count).toBe(3);
    expect(state.scrapeSnapshot.value?.total).toBe(14);
    expect(state.scrapeSnapshot.value?.success_count).toBe(11);
    // 合并计数既不等于最新那条线，也不等于较早那条线。
    expect(state.screenSnapshot.value?.success_count).not.toBe(3);
    expect(state.screenSnapshot.value?.success_count).not.toBe(8);
  });

  // Flow 切换不动 workflowEpoch：计数写回必须自己认流程身份，否则上一个流程的
  // 任务快照会在切换之后落进新流程的面板。
  it("drops restored Flow counts that land after the Flow has switched", async () => {
    const currentFlowId = ref("flow-counts-before-switch");
    let releaseTaskState!: () => void;
    const gate = new Promise<void>((resolve) => { releaseTaskState = resolve; });
    apiRequestMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/task-state/")) {
        await gate;
        return { status: "completed", total: 99, success_count: 99, fail_count: 0, unstarted_count: 0 };
      }
      return {
        ok: true,
        results: {
          flow_id: "flow-counts-before-switch", selection: "boss", status: "done",
          tracks: [{
            platform: "boss", status: "done", stage: "complete",
            result_run_id: "counts-result", screen_run_id: "counts-screen", scrape_run_id: "counts-scrape",
            jobs: [{ job_id: "b1", platform: "boss", title: "岗位", verdict: "match" }], dropped: [],
          }],
        },
      };
    });
    const state = useDiscoveryState({ profileId: "flow-counts-switch" }, () => {});
    const results = createResults(state, makeDeps(), currentFlowId);

    const load = results.loadLatestResult();
    await new Promise((resolve) => { setTimeout(resolve, 0); });
    currentFlowId.value = "flow-counts-after-switch";
    releaseTaskState();
    await load;

    // 结果来源在切换前仍然新鲜 → 照常提交；迟到的计数写回必须作废。
    expect(state.resultRunIds.value).toEqual({ boss: "counts-result", zhilian: "", zhitong: "", qiancheng: "", liepin: "" });
    expect(state.screenSnapshot.value?.success_count).not.toBe(99);
    expect(state.screenSnapshot.value?.total).not.toBe(99);
  });

  it("prefers a result track over a newer scrape-only track for metadata", async () => {
    const currentFlowId = ref("flow-mixed-track-priority");
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-mixed-track-priority", selection: "all", status: "done",
        tracks: [
          {
            platform: "boss", status: "done", result_run_id: "result-b", screen_run_id: "screen-b",
            finished_at: 100, updated_at: 100,
            jobs: [{ job_id: "boss-job", platform: "boss", title: "BOSS 结果" }], dropped: [],
          },
          {
            platform: "zhilian", status: "done", result_run_id: null, screen_run_id: null,
            finished_at: 200, updated_at: 999,
            jobs: [{ job_id: "zhilian-job", platform: "zhilian", title: "智联仅抓取" }], dropped: [],
          },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-mixed-track-priority" }, () => {});
    const results = createResults(state, makeDeps(), currentFlowId);

    await results.loadLatestResult();

    expect(state.pipelineResult.value?.platform).toBe("boss");
    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toEqual(["BOSS 结果", "智联仅抓取"]);
  });

  it("aligns the draft platform switch to the newest result platform on first load", async () => {
    const boss = { ...result("boss", "boss-old"), started_at: 1_000 };
    const zhilian = result("zhilian", "zhilian-latest");
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("platform=boss")) return boss;
      return zhilian;
    });

    const state = useDiscoveryState({ profileId: "align-test" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps);

    await results.loadLatestResult();

    // 首屏对齐：滑块跟到结果平台，避免「颜色智联 / 滑块 BOSS」
    expect(deps.setDraftPlatform).toHaveBeenCalledWith("zhilian");
    expect(deps.setDraftPlatform).toHaveBeenCalledTimes(1);
  });

  it("does not keep rewriting the draft platform on later result loads", async () => {
    const boss = { ...result("boss", "boss-old"), started_at: 1_000 };
    const zhilian = result("zhilian", "zhilian-latest");
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("platform=boss")) return boss;
      return zhilian;
    });

    const state = useDiscoveryState({ profileId: "align-once" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps);

    await results.loadLatestResult();
    await results.loadLatestResult();

    expect(deps.setDraftPlatform).toHaveBeenCalledTimes(1);
  });

  it("结果补齐后清掉「正在恢复上次的结果」骨架标记", async () => {
    apiRequestMock.mockResolvedValue(result("boss", "resume-run"));
    const state = useDiscoveryState({ profileId: "bootstrap-pending" }, () => {});
    const results = createResults(state, makeDeps());
    state.resultsBootstrapPending.value = true;

    await results.loadLatestResult();

    expect(state.resultLoaded.value).toBe(true);
    expect(state.resultsBootstrapPending.value).toBe(false);
  });

  it("已有最新结果时，回到最新不被旧的简历分析成功态带回第二页", async () => {
    const latest = {
      ...result("boss", "latest-run"),
      status: "done",
      started_at: 4_000,
    };
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("platform=zhilian")) return { ok: true, has_result: false };
      return latest;
    });

    const state = useDiscoveryState({ profileId: "return-latest-after-analysis" }, () => {});
    const results = createResults(state, makeDeps());
    state.activeStep.value = "results";
    state.resultLoaded.value = true;
    state.pipelineResult.value = {
      jobs: [{ job_id: "history-job", platform: "boss", title: "历史岗位", verdict: "match" }],
      dropped: [],
    };
    state.pipelineResultRunId.value = "history-run";
    state.historyRound.value = {
      runId: "history-run",
      platform: "boss",
      status: "done",
      jobCount: 1,
    };
    state.platformBeforeHistory.value = "boss";
    state.resumeAnalysisPhase.value = "succeeded";
    state.resumeAnalysisLandOnReturn.value = () => {
      state.activeStep.value = "search";
    };

    await results.returnToLatest();

    expect(state.activeStep.value).toBe("results");
    expect(state.resultLoaded.value).toBe(true);
    expect(state.pipelineResult.value?.jobs?.[0]?.title).toBe("boss 岗位");
  });

  it("简历分析仍在进行时，暂存的旧结果不覆盖分析中的第一页", async () => {
    const latest = {
      ...result("boss", "old-run"),
      status: "done",
      started_at: 3_000,
    };
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("platform=zhilian")) return { ok: true, has_result: false };
      return latest;
    });

    const state = useDiscoveryState({ profileId: "return-latest-while-analysis" }, () => {});
    const results = createResults(state, makeDeps());
    state.activeStep.value = "results";
    state.resultLoaded.value = true;
    state.pipelineResult.value = {
      jobs: [{ job_id: "history-job", platform: "boss", title: "历史岗位", verdict: "match" }],
      dropped: [],
    };
    state.pipelineResultRunId.value = "history-run";
    state.historyRound.value = {
      runId: "history-run",
      platform: "boss",
      status: "done",
      jobCount: 1,
    };
    state.platformBeforeHistory.value = "boss";
    state.resumeAnalysisPhase.value = "analyzing";
    state.resumeAnalysisLandOnReturn.value = () => {
      state.activeStep.value = "upload";
    };

    await results.returnToLatest();

    expect(state.activeStep.value).toBe("upload");
    expect(state.resultLoaded.value).toBe(false);
    expect(state.pipelineResult.value).toBeNull();
  });

  // 判活口径只有一份，落在树干 useDiscoveryState.hasLiveTaskState（含 flowActive）。
  // 结果层此前自己另写一份且不看 flowActive：全部平台在跑、领先平台已出结果时，
  // 首屏草稿对齐会清掉本轮抓取/筛选现场，并把「上次抓取已完成」式假终态快照
  // 写进仍在运行的进度面板。
  it("keeps the running Flow untouched when the leading platform result arrives", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-live",
        selection: "all",
        status: "running",
        tracks: [
          {
            platform: "boss", status: "done", stage: "complete", result_run_id: "boss-live-result",
            jobs: [{ job_id: "b1", platform: "boss", title: "BOSS 岗位", verdict: "match" }], dropped: [],
          },
          { platform: "zhilian", status: "running", jobs: [], dropped: [] },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-live-draft" }, () => {});
    state.setFlowActive(true);
    state.setFlowLiveWorker(true);
    // Flow 运行期间 02/03 画面由 Flow 投影持有；结果层只剩上一轮的旧快照。
    // 判活必须只认树干那一份口径（含 flowActive），否则这里会被本轮结果顶掉。
    const seededScrape = { status: "completed", progress: { message: "上一轮抓取画面" }, logs: [], total: 3 };
    const seededScreen = { status: "completed", progress: { message: "上一轮筛选画面" }, logs: [], total: 3 };
    state.scrapeSnapshot.value = seededScrape as never;
    state.screenSnapshot.value = seededScreen as never;
    const deps = makeDeps();
    const results = createResults(state, deps, ref("flow-live"), undefined, ref<"all" | "boss" | "zhilian">("all"));

    await results.loadLatestResult({ preservePresentation: true });

    expect(deps.setDraftPlatform).not.toHaveBeenCalled();
    expect(JSON.stringify(state.scrapeSnapshot.value)).toContain("上一轮抓取画面");
    expect(JSON.stringify(state.screenSnapshot.value)).toContain("上一轮筛选画面");
    expect(state.pipelineResult.value?.jobs?.map((job) => job.title)).toEqual(["BOSS 岗位"]);
  });

  // SPEC 046 v2 D-13：真实轮实测的失败组合——刷新接回活体轮次时，单平台遗留现场（另一个
  // 抓取任务 id / 抓取忙碌标记）还在，旧的三道闸把整轮的结果读入整个挡掉：接口每 2 秒 200、
  // payload 里有已交付平台的判定结果，界面四桶全 0。Flow 轮次的 payload 与本轮严格同域，
  // 按 FR-013 就要求活体轮次照样读进来。
  it("进行中的 Flow 轮次照样读进已交付平台的岗位（单平台遗留现场不再挡道）", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-live-d13",
        selection: "all",
        status: "running",
        tracks: [
          {
            platform: "zhilian", status: "done", stage: "complete",
            scrape_run_id: "scrape-zhilian-d13", screen_run_id: "screen-zhilian-d13",
            result_run_id: "zhilian-result-d13",
            jobs: [{ job_id: "z1", platform: "zhilian", title: "智联已交付岗位", verdict: "match" }], dropped: [],
          },
          {
            platform: "boss", status: "running", stage: "scrape",
            scrape_run_id: "scrape-boss-d13", screen_run_id: null, result_run_id: null,
            jobs: [{ job_id: "b1", platform: "boss", title: "BOSS 在抓岗位" }], dropped: [],
          },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-live-d13" }, () => {});
    state.setFlowActive(true);
    state.setFlowLiveWorker(true);
    // 单平台遗留现场：抓取任务 id 属于另一条轨道，且抓取忙碌标记还在。
    state.scrapeTaskId.value = "scrape-boss-d13";
    state.scrapeBusy.value = true;
    const deps = makeDeps();
    const results = createResults(state, deps, ref("flow-live-d13"), undefined, ref<"all" | "boss" | "zhilian">("all"));

    await results.loadLatestResult({ preservePresentation: true });

    expect(state.pipelineResult.value?.jobs?.map((job) => job.title))
      .toEqual(["智联已交付岗位", "BOSS 在抓岗位"]);
  });

  it("本轮结果没能载入时给出用户可见提示，且不残留错误态", async () => {
    const currentFlowId = ref("flow-unreachable");
    apiRequestMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/flows/")) throw new Error("Request failed with status code 503");
      return {
        ok: true,
        latest_round: {
          state: "completed", flow_id: currentFlowId.value, selection: "all", legacy: false,
          status: "done", archived: null, result_run_ids: {}, tracks: [],
        },
      };
    });
    const state = useDiscoveryState({ profileId: "flow-result-failure" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps, currentFlowId);

    await results.loadLatestResult();

    const notify = deps.notify as ReturnType<typeof vi.fn>;
    expect(notify).toHaveBeenCalledTimes(1);
    const [message, tone] = notify.mock.calls[0];
    expect(message).toContain("没能载入");
    expect(tone).toBe("warning");
    expect(String(message)).not.toMatch(/503|flow|results|tracks|profile_id/i);
    expect(state.pipelineResult.value).toBeNull();
    expect(state.resultLoaded.value).toBe(false);

    // 同一流程的自动重试不重复播报；换到另一个流程仍会提示一次。
    await results.loadLatestResult();
    expect(notify).toHaveBeenCalledTimes(1);
    currentFlowId.value = "flow-unreachable-2";
    await results.loadLatestResult();
    expect(notify).toHaveBeenCalledTimes(2);
  });

  // 刷新恢复的计数只认「两条路径都存在的来源」：旧接口顶层没有 screen_run_id，
  // 拿它当第二参会让筛选面板退回「已完成 0」（039 禁止入口缺补丁）。
  it("restores the screen panel counts from the real task snapshot after a refresh", async () => {
    apiRequestMock.mockImplementation(async (url: string) => {
      if (String(url).includes("/api/task-state/scrape-run-1")) {
        return { status: "completed", total: 16, success_count: 14, fail_count: 2, unstarted_count: 0 };
      }
      if (String(url).includes("/api/task-state/")) {
        return { status: "completed", total: 12, success_count: 9, fail_count: 1, unstarted_count: 2, pending_count: 3 };
      }
      return {
        ok: true, has_result: true, source_run_id: "screen-run-1", platform: "boss", status: "done",
        scrape_task_id: "scrape-run-1", started_at: 1, finished_at: 2,
        result: {
          jobs: [{ job_id: "j1", platform: "boss", title: "岗位", verdict: "match" }],
          dropped: [], total_scraped: 16, total_kept: 1, total_matched: 1, total_dropped: 15,
        },
      };
    });
    const state = useDiscoveryState({ profileId: "restore-round-counts" }, () => {});
    const results = createResults(state, makeDeps());

    await results.loadLatestResult();

    expect(state.scrapeSnapshot.value?.success_count).toBe(14);
    expect(state.screenSnapshot.value?.success_count).toBe(9);
    expect(state.screenSnapshot.value?.unstarted_count).toBe(2);
    expect(state.screenSnapshot.value?.pending_count).toBe(3);
  });

  // 用户主动点开历史轮是一次显式导航：手动持有期不得把它拦在原地，
  // 否则历史数据已装载却停在旧页，而「回到最新」入口只在结果页渲染，用户被困。
  it("lands on the results page when the user opens a history round after clicking an earlier step", () => {
    const state = useDiscoveryState({ profileId: "history-after-manual-hold" }, () => {});
    state.analysisReady.value = true;
    state.scrapeCompleted.value = true;
    state.resultLoaded.value = true;
    const results = createResults(state, makeDeps());
    expect(state.navigateStep("results", { source: "user" })).toBe("results");
    expect(state.navigateStep("search", { source: "user" })).toBe("search");

    results.enterHistoryRound({
      ok: true,
      has_result: true,
      source_run_id: "history-round-1",
      platform: "boss",
      status: "done",
      result: { jobs: [{ job_id: "h", platform: "boss", title: "历史岗位", verdict: "match" }], dropped: [] },
    } as never);

    expect(state.activeStep.value).toBe("results");
    expect(state.historyRound.value?.runId).toBe("history-round-1");
  });

  it("binds the current result scene to the result platform instead of the draft platform", () => {
    sessionStorage.clear();
    const state = useDiscoveryState({ profileId: "scene-result-platform" }, () => {});
    const results = createResults(state, makeDeps());
    const scene = useDiscoverySceneState();
    state.pipelineResultRunId.value = "run-result";
    state.platformState.setDraftPlatform("boss");
    state.draftPlatform.value = "boss";
    state.platformState.setResultPlatform("zhilian");
    scene.saveCurrent(
      { profileId: "scene-result-platform", runEpoch: "run-result", platform: "boss" },
      { selectedJobKey: "boss:draft-scene" },
    );
    scene.saveCurrent(
      { profileId: "scene-result-platform", runEpoch: "run-result", platform: "zhilian" },
      { selectedJobKey: "zhilian:result-scene" },
    );

    results.enterHistoryRound({
      ok: true,
      has_result: true,
      source_run_id: "history-run",
      platform: "zhilian",
      status: "done",
      result: { jobs: [], dropped: [] },
    });
    scene.archiveCurrentForNewRound("run-result");

    expect(scene.getHistory("run-result", {
      profileId: "scene-result-platform",
      runEpoch: "run-result",
      platform: "zhilian",
    }).selectedJobKey).toBe("zhilian:result-scene");
  });
});

function flowResult(jobs: Array<Record<string, unknown>>, sourceRunId: string) {
  return {
    ok: true,
    results: {
      flow_id: "flow-merge",
      selection: "all",
      status: "done",
      tracks: [
        {
          platform: "boss",
          status: "done",
          stage: "complete",
          result_run_id: sourceRunId,
          ai_screened: true,
          screened_count: jobs.length,
          jobs,
          dropped: [],
        },
      ],
      jobs: [],
      screened_count: jobs.length,
    },
  };
}

describe("useDiscoveryResults Flow merge presentation", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    bridgeFlowPayloads.clear();
  });

  it("updates pending jobs from the latest verdict and removes dropped jobs while preserving their positions and reading scene", async () => {
    const state = useDiscoveryState({ profileId: "merge-test" }, () => {});
    state.pipelineResult.value = {
      jobs: [
        { job_id: "updated", platform: "boss", title: "岗位", verdict: "" },
        { job_id: "removed", platform: "boss", title: "淘汰岗位", verdict: "" },
        { job_id: "sibling", platform: "zhilian", title: "另一轨", verdict: "match" },
      ], dropped: [],
    } as never;
    state.activeCategory.value = "uncertain";
    const response = flowResult([
      { job_id: "new", platform: "boss", title: "新岗位", verdict: "not_match" },
      { job_id: "updated", platform: "boss", title: "岗位", verdict: "match" },
    ], "result-latest");
    response.results.tracks[0]!.dropped = [
      { job_id: "removed", platform: "boss", title: "淘汰岗位", verdict: "drop" },
    ] as never;
    apiRequestMock.mockResolvedValue(response);
    const results = createResults(state, makeDeps(), ref("flow-merge"));

    await results.loadLatestResult({ preservePresentation: true });

    const mergedResult = state.pipelineResult.value as unknown as {
      jobs?: Array<{ job_id?: string; verdict?: string }>;
      dropped?: Array<{ job_id?: string }>;
    } | null;
    expect(mergedResult?.jobs?.map(j => [j.job_id, j.verdict])).toEqual([
      ["updated", "match"], ["sibling", "match"], ["new", "not_match"],
    ]);
    expect(mergedResult?.dropped?.map(j => j.job_id)).toEqual(["removed"]);
    expect(state.activeCategory.value).toBe("uncertain");
    expect(state.resultEpoch.value).toBe(0);
  });

  it("does not align a finished all-platform Flow draft to its leading result platform", async () => {
    apiRequestMock.mockResolvedValue(flowResult([
      { job_id: "result", platform: "boss", title: "岗位", verdict: "match" },
    ], "result-finished"));
    const state = useDiscoveryState({ profileId: "merge-test" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps, ref("flow-merge"), undefined, ref("all"));

    await results.loadLatestResult({ preservePresentation: true });

    expect(deps.setDraftPlatform).not.toHaveBeenCalled();
    expect(state.pipelineResult.value?.jobs?.length).toBe(1);
    expect(document.documentElement.getAttribute("data-platform")).toBe("all");
  });

  it("preservePresentation merges second Flow results without changing scene identity", async () => {
    apiRequestMock.mockImplementation(async (url: string) => {
      if (String(url).includes("result-history/latest-round")) {
        return {
          ok: true,
          latest_round: {
            state: "completed", flow_id: "flow-merge", selection: "all", legacy: false,
            status: "done", archived: null, result_run_ids: {}, tracks: [],
          },
        };
      }
      return flowResult([{ job_id: "second", platform: "boss", title: "新岗位", verdict: "uncertain" }], "boss-second");
    });

    const state = useDiscoveryState({ profileId: "merge-test" }, () => {});
    state.pipelineResult.value = {
      platform: "boss",
      jobs: [{ job_id: "first", platform: "boss", title: "原岗位", verdict: "match" }],
      dropped: [], total_scraped: 1, total_kept: 1, total_matched: 1, total_dropped: 0,
    } as never;
    state.activeCategory.value = "uncertain";
    state.resultPlatformFilter.value = "boss";
    state.resultLoaded.value = true;
    const scene = useDiscoverySceneState();
    const epoch = scene.ensureRoundEpoch("merge-test");
    const sceneIdentity = { profileId: "merge-test", runEpoch: epoch, platform: "boss" as const };
    scene.saveCurrent(sceneIdentity, {
      selectedJobKey: "boss:first",
      sortKey: "salary_desc",
      listFilterDraft: { salary: ["5-10"], experience: [], degree: [], welfare: [] },
      listScrollTop: 144,
      jdScrollTop: 233,
      detailOpen: true,
      cardOpenStates: { "boss:first": true },
    });
    const results = createResults(state, makeDeps({
      props: { profileId: "merge-test" }, roundFlow: {} as never,
    }), ref("flow-merge"));

    await results.loadLatestResult({ preservePresentation: true });

    const mergedResult = state.pipelineResult.value as unknown as { jobs?: Array<{ job_id?: string }> } | null;
    const jobIds = mergedResult?.jobs?.map((job) => job.job_id);
    expect(jobIds).toContain("first");
    expect(jobIds).toContain("second");
    expect(state.activeCategory.value).toBe("uncertain");
    expect(state.resultPlatformFilter.value).toBe("boss");
    expect(state.resultEpoch.value).toBe(0);
    expect(scene.getCurrent(sceneIdentity)).toMatchObject({
      selectedJobKey: "boss:first",
      sortKey: "salary_desc",
      listFilterDraft: { salary: ["5-10"] },
      listScrollTop: 144,
      jdScrollTop: 233,
      detailOpen: true,
      cardOpenStates: { "boss:first": true },
    });
  });

  it("keeps the neutral all-platform theme while Flow results are merged", async () => {
    setThemePlatform("all");
    apiRequestMock.mockResolvedValue(flowResult([
      { job_id: "boss-result", platform: "boss", title: "BOSS 岗位", verdict: "match" },
    ], "boss-result"));
    const state = useDiscoveryState({ profileId: "merge-theme" }, () => {});
    const results = createResults(state, makeDeps({
      props: { profileId: "merge-theme" }, roundFlow: {} as never,
    }), ref("flow-merge-theme"));

    await results.loadLatestResult({ preservePresentation: true });

    expect(document.documentElement.getAttribute("data-platform")).toBe("all");
  });

  it("keeps a single-platform Flow result on its brand theme", async () => {
    setThemePlatform("all");
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-single-theme",
        selection: "boss",
        status: "done",
        tracks: [{
          platform: "boss", status: "done", stage: "complete", result_run_id: "boss-result",
          jobs: [{ job_id: "boss-theme-job", platform: "boss", title: "BOSS 岗位" }], dropped: [],
        }],
      },
    });
    const state = useDiscoveryState({ profileId: "single-theme" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-single-theme"));

    await results.loadLatestResult({ preservePresentation: true });

    expect(document.documentElement.getAttribute("data-platform")).toBe("boss");
  });

  it("deduplicates by platform job identity while retaining equal ids from both platforms", async () => {
    const currentFlowId = ref("flow-platform-job-identity");
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-platform-job-identity",
        status: "running",
        tracks: [
          {
            platform: "boss",
            status: "done",
            result_run_id: "boss-result",
            jobs: [
              { job_id: "shared", platform_job_id: "boss-shared", platform: "boss", title: "BOSS 原岗位" },
              { job_id: "shared", platform_job_id: "boss-shared", platform: "boss", title: "BOSS 重复岗位" },
            ],
            dropped: [],
          },
          {
            platform: "zhilian",
            status: "done",
            result_run_id: "zhilian-result",
            jobs: [
              { job_id: "shared", platform_job_id: "zhilian-shared", platform: "zhilian", title: "智联岗位" },
              { job_id: "shared", platform_job_id: "zhilian-shared", platform: "zhilian", title: "智联重复岗位" },
            ],
            dropped: [],
          },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "platform-job-identity" }, () => {});
    state.pipelineResult.value = {
      platform: "boss",
      jobs: [{ job_id: "shared", platform_job_id: "boss-shared", platform: "boss", title: "BOSS 旧岗位" }],
      dropped: [],
    } as never;
    const results = createResults(state, makeDeps(), currentFlowId);

    await results.loadLatestResult({ preservePresentation: true });

    const jobs = ((state.pipelineResult.value as unknown as {
      jobs?: Array<{ platform?: string; platform_job_id?: string }>;
    } | null)?.jobs || []);
    expect(jobs).toHaveLength(2);
    expect(jobs.map((job) => `${job.platform}:${job.platform_job_id}`)).toEqual([
      "boss:boss-shared",
      "zhilian:zhilian-shared",
    ]);
  });
});

// SPEC 046 第五轮：判活只有一份口径，落点也必须同源，并跟随流程投影取**最深**的进行中
// 阶段。真实现场——流程还在跑（流程活动线为真）、本地三个任务快照仍是上一轮终态，用户
// 在历史轮点「回到最新」：落点读不到活任务，就会把进行中这一轮的结果当最新拉回来并落进
// 04；落点只会 02，用户照样看不到 03 正在跑的筛选进度。
describe("useDiscoveryResults.returnToLatest 与树干判活同源（SPEC 046 第五轮）", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    bridgeFlowPayloads.clear();
  });

  /** 造「流程在跑 + 正在看历史轮」的现场（每个 state 实例独立，无需跨用例清场）。 */
  function makeFlowLiveHistoryScene(profileId: string) {
    const state = useDiscoveryState({ profileId }, () => {});
    state.pausedRunId.value = "";
    state.interruptedRunId.value = "";
    state.scrapeSnapshot.value = { status: "completed", progress: {}, logs: [] };
    state.screenSnapshot.value = null;
    state.recrawlSnapshot.value = null;
    const results = createResults(state, makeDeps());
    state.activeStep.value = "results";
    state.resultLoaded.value = true;
    state.pipelineResult.value = {
      jobs: [{ job_id: "history-job", platform: "boss", title: "历史岗位", verdict: "match" }],
      dropped: [],
    };
    state.pipelineResultRunId.value = "history-run";
    state.historyRound.value = { runId: "history-run", platform: "boss", status: "done", jobCount: 1 };
    state.platformBeforeHistory.value = "boss";
    // 流程还在跑：活体投影与活动线在同一 tick 里一起到位（协调器口径）。
    state.setFlowActive(true);
    state.setFlowLiveWorker(true);
    return { state, results };
  }

  function latestResultCalls(): number {
    return apiRequestMock.mock.calls.filter(([url]) =>
      String(url).includes("result-history/latest-round")).length;
  }

  it("只有流程活动线时回最新：先用描述符确认最新轮状态，再落回任务真实进度页", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      latest_round: {
        state: "active", flow_id: "flow-live-only", selection: "all", legacy: false,
        status: "running", archived: null, result_run_ids: {}, tracks: [],
      },
    });
    const { state, results } = makeFlowLiveHistoryScene("return-latest-flow-live");

    const returned = await results.returnToLatest();

    expect(hasLiveTaskState(state)).toBe(true);
    expect(returned).toBe("search");
    expect(state.activeStep.value).toBe("search");
    expect(state.enabledSteps.value).toContain("search");
    expect(latestResultCalls()).toBe(1);
  });

  it("投影已开到 03（抓取已完成、AI 筛选在跑）：回最新落 03，不落 02", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      latest_round: {
        state: "active", flow_id: "flow-live-screen", selection: "all", legacy: false,
        status: "running", archived: null, result_run_ids: {}, tracks: [],
      },
    });
    const { state, results } = makeFlowLiveHistoryScene("return-latest-flow-screen");
    state.setFlowReachableSteps(new Set(["search", "screen"]));

    const returned = await results.returnToLatest();

    expect(returned).toBe("screen");
    expect(state.activeStep.value).toBe("screen");
    expect(state.enabledSteps.value).toContain("screen");
    expect(latestResultCalls()).toBe(1);
  });
});

describe("useDiscoveryResults 判活谓词纯度（SPEC 046 v2「状态词表」）", () => {
  // 结果层此前在树干判活之外 OR 上 interruptedRunId——把中断当成有人在干活，
  // 中断轮的「已看过结果页」因此永不置位、结果加载被闸门挡死（04 显示 0/0/0/0）。
  // 词表：中断没有活体 worker，不属于问题 A；「本轮未结束」由 B 谓词回答。
  it("A 判活不再 OR interruptedRunId：中断不算活体，「本轮未结束」由 B 谓词回答", () => {
    apiRequestMock.mockReset();
    const state = useDiscoveryState({ profileId: "vocab-results-live" }, () => {});
    const results = createResults(state, makeDeps());

    state.interruptedRunId.value = "screen-interrupted";
    expect(results.hasLiveTaskState()).toBe(false);

    state.interruptedRunId.value = "";
    state.pausedRunId.value = "screen-paused";
    expect(results.hasLiveTaskState()).toBe(false);
    expect(hasUnfinishedRound(state)).toBe(true);

    state.pausedRunId.value = "";
    state.setFlowLiveWorker(true);
    expect(results.hasLiveTaskState()).toBe(true);
    state.setFlowLiveWorker(false);
  });
});


describe("useDiscoveryResults Flow export and result sources", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
    bridgeFlowPayloads.clear();
  });

  it("exports both track-owned snapshots for a merged Flow result", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-export",
        selection: "all",
        status: "done",
        tracks: [
          { platform: "boss", status: "done", result_run_id: "result-boss", jobs: [], dropped: [] },
          { platform: "zhilian", status: "done", result_run_id: "result-zhilian", jobs: [], dropped: [] },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-export-test" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps, ref("flow-export"));
    await results.loadLatestResult();

    const fetchMock = vi.fn(async () => new Response("title\n", {
      status: 200,
      headers: { "Content-Disposition": "attachment; filename=career_scout_jobs_all.csv" },
    }));
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:csv"), revokeObjectURL: vi.fn() });

    await results.exportResultCsv();

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/pipeline-result/export.csv?run_ids=result-boss,result-zhilian&profile_id=platform-result-test",
      expect.anything(),
    );
    expect(deps.notify).toHaveBeenCalledWith("已导出匹配/不匹配分组 CSV", "success", { kind: "export" });
    vi.unstubAllGlobals();
  });

  it("exports every track-owned snapshot for a four-platform merged Flow result", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-export-four",
        selection: "all",
        status: "done",
        tracks: [
          { platform: "boss", status: "done", result_run_id: "result-boss", jobs: [], dropped: [] },
          { platform: "zhilian", status: "done", result_run_id: "result-zhilian", jobs: [], dropped: [] },
          { platform: "zhitong", status: "done", result_run_id: "result-zhitong", jobs: [], dropped: [] },
          { platform: "qiancheng", status: "done", result_run_id: "result-qiancheng", jobs: [], dropped: [] },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-export-test" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps, ref("flow-export-four"));
    await results.loadLatestResult();

    const fetchMock = vi.fn(async () => new Response("title\n", {
      status: 200,
      headers: { "Content-Disposition": "attachment; filename=career_scout_jobs_all.csv" },
    }));
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:csv"), revokeObjectURL: vi.fn() });

    await results.exportResultCsv();

    expect(fetchMock).toHaveBeenCalledWith(
      "/api/pipeline-result/export.csv?run_ids=result-boss,result-zhilian,result-zhitong,result-qiancheng&profile_id=platform-result-test",
      expect.anything(),
    );
    expect(deps.notify).toHaveBeenCalledWith("已导出匹配/不匹配分组 CSV", "success", { kind: "export" });
    vi.unstubAllGlobals();
  });

  it("049 修复12: 收藏与取消收藏提示携带业务 kind=interest 供事件级去重", async () => {
    apiRequestMock.mockResolvedValue({ ok: true });
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps);
    const job = { job_id: "job-interest-049", platform: "boss" as const, title: "测试岗位" };

    await results.toggleInterest(job);
    await results.toggleInterest(job);

    expect(apiRequestMock.mock.calls.some(([url]) => String(url) === "/api/pipeline/jobs/interest/cancel")).toBe(true);
    expect(deps.notify).toHaveBeenNthCalledWith(1, "已收藏", "success", { kind: "interest" });
    expect(deps.notify).toHaveBeenNthCalledWith(2, "已取消收藏", "info", { kind: "interest" });
  });

  it("049 修复19: isJobRejectedMarked 按平台+轮次+jobId 复合键隔离并在收藏联动时按复合键删除", async () => {
    apiRequestMock.mockResolvedValue({ ok: true });
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps());
    const fn = (results as unknown as { isJobRejectedMarked?: (j: Record<string, unknown>) => boolean }).isJobRejectedMarked;
    expect(typeof fn).toBe("function");

    const jobA: Record<string, unknown> = {
      job_id: "shared-job-1", platform_job_id: "shared-job-1",
      platform: "boss", title: "岗位A", _result_run_id: "run-A1",
    };
    await results.toggleRejected(jobA as never);
    expect(state.rejectedIds.value instanceof Set).toBe(true);
    expect(state.rejectedIds.value.size).toBe(1);
    expect(fn!(jobA)).toBe(true);
    expect(fn!({ ...jobA, platform: "zhilian" })).toBe(false);
    expect(fn!({ ...jobA, _result_run_id: "run-A2" })).toBe(false);
    expect(state.rejectedIds.value.has("shared-job-1")).toBe(false);

    // 标记收藏联动删除不感兴趣本地标记，也必须按同一复合键删除。
    await results.toggleInterest({ ...jobA, _marked: "rejected" } as never);
    expect(fn!({ ...jobA, _marked: "interested" })).toBe(false);
    expect(state.rejectedIds.value.size).toBe(0);
  });

  it("049 修复19: loadLatestResult / enterHistoryRound / returnToLatest 均重置 rejectedIds 为新空 Set", async () => {
    const latestPayload = {
      ok: true, has_result: true, source_run_id: "run-reset-1", platform: "boss",
      status: "done", result_status: "done", started_at: 1, finished_at: 2,
      result: {
        jobs: [{ job_id: "r1", platform: "boss", verdict: "match" }],
        dropped: [], total_scraped: 1, total_kept: 1,
      },
    };
    apiRequestMock.mockImplementation(async (url: string) =>
      String(url).includes("/api/result-history/latest-round") ? latestPayload : { ok: true });
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    const results = createResults(state, makeDeps());

    const firstSet = new Set(["boss::old::x"]);
    state.rejectedIds.value = firstSet;
    await results.loadLatestResult();
    expect(state.rejectedIds.value.size).toBe(0);
    expect(state.rejectedIds.value).not.toBe(firstSet);

    const detail = {
      ok: true, has_result: true, source_run_id: "hist-reset-1", platform: "boss", status: "done",
      result: { jobs: [{ job_id: "h1", platform: "boss", verdict: "match" }], dropped: [] },
    };
    state.rejectedIds.value = new Set(["boss::old::y"]);
    results.enterHistoryRound(detail as never);
    expect(state.rejectedIds.value.size).toBe(0);
    expect(state.historyMode.value).toBe(true);

    state.rejectedIds.value = new Set(["boss::hist::y"]);
    const okStep = await results.returnToLatest();
    expect(okStep).toBe("results");
    expect(state.rejectedIds.value.size).toBe(0);

    results.enterHistoryRound({ ...detail, source_run_id: "hist-reset-2" } as never);
    state.rejectedIds.value = new Set(["boss::hist::z"]);
    apiRequestMock.mockImplementation(async () => ({ ok: true, has_result: false }));
    const emptyStep = await results.returnToLatest();
    expect(emptyStep).toBe("upload");
    expect(state.rejectedIds.value.size).toBe(0);
  });

  it("049 审查修复: 单平台筛选无对应结果 run_id 时不发导出请求（禁止退化为全局最新串平台 CSV）", async () => {
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    state.resultLoaded.value = true;
    state.resultRunIds.value = { boss: "r-boss", zhilian: "", zhitong: "", qiancheng: "", liepin: "" };
    state.pipelineResultRunId.value = "r-boss";
    state.resultPlatformFilter.value = "zhilian";
    state.pipelineResult.value = {
      ok: true, platform: "boss",
      jobs: [{ job_id: "b1", platform: "boss", verdict: "match" }], dropped: [],
    };
    const deps = makeDeps();
    const results = createResults(state, deps);
    const fetchMock = vi.fn(async () => new Response("title\n", {
      status: 200, headers: { "Content-Disposition": "attachment; filename=x.csv" },
    }));
    vi.stubGlobal("fetch", fetchMock);
    try {
      await results.exportResultCsv();
      expect(fetchMock).not.toHaveBeenCalled();
      expect(deps.notify).toHaveBeenCalledWith(expect.any(String), "warning");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("exports only the selected platform run_id without run_ids or platform conflict", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-single-export",
        selection: "all",
        status: "done",
        tracks: [
          { platform: "boss", status: "done", result_run_id: "result-boss", jobs: [{ platform: "boss", job_id: "b1", verdict: "match" }] },
          { platform: "zhilian", status: "done", result_run_id: "result-zhilian", jobs: [{ platform: "zhilian", job_id: "z1", verdict: "match" }] },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "single-export-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-single-export"));
    await results.loadLatestResult();
    results.onResultPlatformFilterChange("boss");

    const fetchMock = vi.fn(async () => new Response("title\n", {
      status: 200,
      headers: { "Content-Disposition": "attachment; filename=career_scout_jobs_boss.csv" },
    }));
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:csv"), revokeObjectURL: vi.fn() });
    try {
      await results.exportResultCsv();
      const url = String((fetchMock.mock.calls as unknown as Array<[string]>)[0]?.[0] || "");
      expect(url).toContain("run_id=result-boss");
      expect(url).not.toContain("run_ids=");
      expect(url).not.toContain("platform=");
      expect(url).not.toContain("missing_tracks=");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("computes missing_tracks from the filtered display set only", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-filtered-missing",
        selection: "all",
        status: "partial",
        tracks: [
          { platform: "boss", status: "done", result_run_id: "result-boss", jobs: [{ platform: "boss", job_id: "b1" }] },
          { platform: "zhilian", status: "failed", result_run_id: null, jobs: [{ platform: "zhilian", job_id: "z1" }] },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "filtered-missing-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-filtered-missing"));
    await results.loadLatestResult();
    results.onResultPlatformFilterChange("boss");

    const fetchMock = vi.fn(async () => new Response("title\n", {
      status: 200,
      headers: { "Content-Disposition": "attachment; filename=career_scout_jobs_boss.csv" },
    }));
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:csv"), revokeObjectURL: vi.fn() });
    try {
      await results.exportResultCsv();
      const url = String((fetchMock.mock.calls as unknown as Array<[string]>)[0]?.[0] || "");
      expect(url).toContain("run_id=result-boss");
      expect(url).not.toContain("missing_tracks=");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("keeps a failed Track's screen run as its own recrawl source", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-failed-source",
        selection: "all",
        status: "running",
        tracks: [
          { platform: "boss", status: "done", result_run_id: "result-boss", jobs: [], dropped: [] },
          {
            platform: "zhilian", status: "failed", result_run_id: null,
            screen_run_id: "screen-zhilian", scrape_run_id: "scrape-zhilian",
            jobs: [{ platform_job_id: "z1", platform: "zhilian", verdict: "uncertain" }], dropped: [],
          },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-failed-source-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-failed-source"));
    await results.loadLatestResult();

    // The track has no result snapshot, so the platform-level result source stays
    // empty; the job itself carries the failed track's screen run for recrawl.
    expect(state.resultRunIds.value).toEqual({ boss: "result-boss", zhilian: "", zhitong: "", qiancheng: "", liepin: "" });
    expect(state.pipelineResult.value?.jobs?.find((job) => job.platform === "zhilian")?._result_run_id)
      .toBe("screen-zhilian");
  });

  it("reads the backend result_status instead of deriving from track.status", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-result-status",
        selection: "all",
        status: "done",
        tracks: [
          // A done Track whose result round is still partial: the UI must follow
          // the result round, not the Track.
          { platform: "boss", status: "done", result_status: "partial", result_run_id: "r-boss", jobs: [], dropped: [] },
          // A failed Track with no result round: not fully complete.
          { platform: "zhilian", status: "failed", result_status: "missing", result_run_id: null, jobs: [], dropped: [] },
        ],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-result-status-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-result-status"));
    const outcome = await results.fetchMergedLatestResult();

    expect(outcome.kind).toBe("ok");
    if (outcome.kind === "ok") expect(outcome.value.platformResultStatuses).toEqual({ boss: "partial", zhilian: "missing" });
  });

  it("does not promote a missing result round to the completed 03 panel", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      has_result: true,
      source_run_id: "r-missing",
      platform: "boss",
      status: "completed",
      result_status: "missing",
      result: { jobs: [], dropped: [], total_kept: 0, total_dropped: 0 },
    });
    const state = useDiscoveryState({ profileId: "result-missing-panel" }, () => {});
    const results = createResults(state, makeDeps(), ref(null));
    await results.loadLatestResult();

    expect(state.screenSnapshot.value?.status).not.toBe("completed");
  });

  it("reads whole-flow result_status and integrity instead of one track representative", async () => {
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("/api/task-state/")) return { total: 2 };
      return {
        ok: true,
        results: {
          flow_id: "flow-whole-status",
          selection: "all",
          status: "partial",
          result_status: "partial",
          integrity: { conclusion: "partial", label: "部分完成" },
          tracks: [
            { platform: "boss", status: "done", result_status: "done", result_run_id: "r-boss", scrape_run_id: "sc-b", screen_run_id: "sr-b", jobs: [], dropped: [] },
            { platform: "zhilian", status: "done", result_status: "scraped_only", result_run_id: "r-zl", scrape_run_id: "sc-z", screen_run_id: "sr-z", jobs: [], dropped: [] },
          ],
        },
      };
    });
    const state = useDiscoveryState({ profileId: "whole-status-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-whole-status"));
    await results.loadLatestResult();

    expect(state.screenSnapshot.value?.status).toBe("completed_with_pending");
    expect(state.screenSnapshot.value?.integrity?.conclusion).toBe("partial");
    expect(state.scrapeSnapshot.value?.integrity?.conclusion).toBe("partial");
    expect(state.pipelineResult.value?.integrity?.conclusion).toBe("partial");
  });

  it("syncRestoredRoundCounts writes task-state integrity back when round has none", async () => {
    apiRequestMock.mockImplementation(async (url: string) => {
      if (url.includes("/api/task-state/")) {
        return { total: 4, integrity: { conclusion: "interrupted", label: "任务已中断" } };
      }
      return {
        ok: true,
        results: {
          flow_id: "flow-restored-integrity",
          selection: "all",
          status: "partial",
          result_status: "partial",
          integrity: null,
          tracks: [
            { platform: "boss", status: "done", result_status: "partial", result_run_id: "r-boss2", scrape_run_id: "sc-b2", screen_run_id: "sr-b2", jobs: [], dropped: [] },
          ],
        },
      };
    });
    const state = useDiscoveryState({ profileId: "restored-integrity-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-restored-integrity"));
    await results.loadLatestResult();

    expect(state.screenSnapshot.value?.integrity?.conclusion).toBe("interrupted");
    expect(state.scrapeSnapshot.value?.integrity?.conclusion).toBe("interrupted");
  });

  it("falls back to unknown when the payload has no result_status", async () => {
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-result-status-missing",
        selection: "all",
        status: "done",
        tracks: [{ platform: "boss", status: "done", result_run_id: "r-boss", jobs: [], dropped: [] }],
      },
    });
    const state = useDiscoveryState({ profileId: "flow-result-status-missing-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-result-status-missing"));
    const outcome = await results.fetchMergedLatestResult();

    expect(outcome.kind).toBe("ok");
    if (outcome.kind === "ok") expect(outcome.value.platformResultStatuses).toEqual({ boss: "unknown" });
  });

  it("混合轨保持四类分桶并拆出未筛重抓计数，全轨未筛才走单一待筛选", async () => {
    const tracks = [
      { platform: "boss", status: "done", result_status: "done", result_run_id: "r-b-mix", jobs: [
        { job_id: "bm", platform: "boss", verdict: "match" },
        { job_id: "bu", platform: "boss", verdict: "uncertain" },
      ], dropped: [] },
      { platform: "zhilian", status: "done", result_status: "scraped_only", result_run_id: "r-z-so", jobs: [
        { job_id: "z1", platform: "zhilian", verdict: "" },
        { job_id: "z2", platform: "zhilian", verdict: "" },
      ], dropped: [] },
    ];
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-mixed-so", selection: "all", status: "partial",
        result_status: "partial", tracks,
      },
    });
    const state = useDiscoveryState({ profileId: "mixed-so-test" }, () => {});
    const results = createResults(state, makeDeps(), ref("flow-mixed-so"));
    await results.loadLatestResult();

    const stateWithMixed = state as unknown as { mixedScrapedTracks?: { value: Array<{ platform: string; count: number }> } };
    expect(state.isScrapedOnly.value).toBe(false);
    expect(state.resultTabs.value.map((tab) => tab.label)).toEqual(["匹配", "不匹配", "待确认", "已筛除"]);
    expect(state.groups.value.matched).toHaveLength(1);
    expect(state.groups.value.uncertain).toHaveLength(3);
    expect(state.recrawlableUncertainCount.value).toBe(1);
    expect(state.uncertainByPlatform.value).toEqual({ boss: 1, zhilian: 0, zhitong: 0, qiancheng: 0, liepin: 0 });
    expect(stateWithMixed.mixedScrapedTracks?.value).toEqual([{ platform: "zhilian", count: 2 }]);

    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "flow-all-so", selection: "all", status: "done",
        result_status: "scraped_only",
        tracks: [
          { platform: "boss", status: "done", result_status: "scraped_only", result_run_id: "r-b-so2", jobs: [{ job_id: "b1", verdict: "" }] },
          { platform: "zhilian", status: "done", result_status: "scraped_only", result_run_id: "r-z-so2", jobs: [{ job_id: "z9", verdict: "" }] },
        ],
      },
    });
    const allState = useDiscoveryState({ profileId: "all-so-test" }, () => {});
    await createResults(allState, makeDeps(), ref("flow-all-so")).loadLatestResult();
    expect(allState.isScrapedOnly.value).toBe(true);
    expect(allState.resultTabs.value.map((tab) => tab.label)).toEqual(["待筛选"]);
  });

  it("retryJd 同步兜底把 uncertain 如实提示为待确认而非不匹配", async () => {
    const state = useDiscoveryState({ profileId: "retry-jd-verdict" }, () => {});
    const deps = makeDeps();
    const results = createResults(state, deps, ref(null));
    const job = { job_id: "j-unc", platform: "boss", verdict: "uncertain", _result_run_id: "r-unc" } as never;
    apiRequestMock.mockResolvedValueOnce({
      jd: "补到新 JD", verdict: "uncertain", verdict_reason: "仍需人工确认",
    });
    await results.retryJd(job);

    const messages = (deps.notify as ReturnType<typeof vi.fn>).mock.calls.map((call) => String(call[0]));
    expect(messages.some((m) => m.includes("AI 判定：待确认"))).toBe(true);
    expect(messages.some((m) => m.includes("AI 判定：不匹配"))).toBe(false);
  });

  it("fetchMergedLatestResult 区分 empty / active / failed / stale / ok 五类返回", async () => {
    const descriptor = (overrides: Partial<LatestRoundDescriptor> = {}): LatestRoundDescriptor => ({
      state: "completed", flow_id: "flow-ok", selection: "all", legacy: false,
      status: "done", archived: null, result_run_ids: {}, tracks: [], ...overrides,
    });
    const fetchLatestRound = vi.fn(async (): Promise<LatestRoundDescriptor> => descriptor());
    const fetchFlowResults = vi.fn(async (): Promise<any> => ({
      flow_id: "flow-ok", selection: "all", status: "done",
      tracks: [{
        platform: "boss", status: "done", result_run_id: "r-ok",
        jobs: [{ job_id: "j1", platform: "boss", title: "岗位", verdict: "match" }], dropped: [],
      }],
    }));
    const state = useDiscoveryState({ profileId: "five-outcomes" }, () => {});
    const deps = makeDeps({ fetchLatestRound });
    const results = createResults(state, deps, ref(null), fetchFlowResults);
    const kindOf = (o: unknown) => (o && typeof o === "object" ? (o as { kind?: string }).kind : undefined);

    fetchLatestRound.mockResolvedValueOnce(descriptor({
      state: "empty", flow_id: null, selection: null,
    }));
    expect(kindOf(await results.fetchMergedLatestResult())).toBe("empty");

    fetchLatestRound.mockResolvedValueOnce(descriptor({ state: "active", status: "running" }));
    const activeOutcome = await results.fetchMergedLatestResult();
    expect(kindOf(activeOutcome)).toBe("active");
    expect((activeOutcome as { descriptor?: { flow_id?: string } }).descriptor?.flow_id).toBe("flow-ok");

    fetchLatestRound.mockRejectedValueOnce(new Error("network down"));
    expect(kindOf(await results.fetchMergedLatestResult())).toBe("failed");

    fetchLatestRound.mockImplementationOnce(async () => {
      state.workflowEpoch.value += 1;
      return descriptor();
    });
    expect(kindOf(await results.fetchMergedLatestResult())).toBe("stale");

    fetchFlowResults.mockResolvedValueOnce(null);
    expect(kindOf(await results.fetchMergedLatestResult())).toBe("stale");

    const okOutcome = await results.fetchMergedLatestResult();
    expect(kindOf(okOutcome)).toBe("ok");
    if (okOutcome && okOutcome.kind === "ok") {
      expect(okOutcome.value.merged.jobs).toHaveLength(1);
      expect(okOutcome.descriptor?.flow_id).toBe("flow-ok");
      expect(okOutcome.value.latestRound?.flow_id).toBe("flow-ok");
    }
    expect(deps.applyLatestRoundContext).toHaveBeenCalled();
  });

  it("returnToLatest 请求失败与主动作废保留历史现场，真实无结果才落 01", async () => {
    const detail = {
      ok: true, has_result: true, source_run_id: "hist-r", platform: "boss", status: "partial",
      result: { ok: true, jobs: [{ job_id: "hj1", platform: "boss", verdict: "uncertain", title: "历史待确认" }], dropped: [] },
    } as never;

    // failed：请求异常保留现场且不清空
    const s1 = useDiscoveryState({ profileId: "return-failed" }, () => {});
    const d1 = makeDeps();
    const r1 = createResults(s1, d1, ref(null));
    r1.enterHistoryRound(detail);
    const prevStep = s1.activeStep.value;
    apiRequestMock.mockRejectedValueOnce(new Error("500 boom"));
    await r1.returnToLatest();
    expect(s1.historyMode.value).toBe(true);
    expect(s1.activeStep.value).toBe(prevStep);
    expect(s1.pipelineResult.value?.jobs?.[0]?.job_id).toBe("hj1");
    expect((d1.notify as ReturnType<typeof vi.fn>).mock.calls.length).toBeGreaterThan(0);

    // stale：请求期间代次变化静默保持现场，不弹新错误
    const s2 = useDiscoveryState({ profileId: "return-stale" }, () => {});
    const d2 = makeDeps();
    const r2 = createResults(s2, d2, ref(null));
    r2.enterHistoryRound(detail);
    (d2.notify as ReturnType<typeof vi.fn>).mockClear();
    apiRequestMock.mockImplementationOnce(async () => {
      s2.workflowEpoch.value += 1;
      return { ok: true, has_result: false };
    });
    await r2.returnToLatest();
    expect(s2.historyMode.value).toBe(true);
    expect(s2.pipelineResult.value?.jobs?.[0]?.job_id).toBe("hj1");
    expect(d2.notify).not.toHaveBeenCalled();

    // empty：真实无结果走既有清空落 01
    apiRequestMock.mockResolvedValueOnce({ ok: true, has_result: false });
    const step = await r2.returnToLatest();
    expect(step).toBe("upload");
    expect(s2.historyMode.value).toBe(false);
    expect(s2.pipelineResult.value).toBeNull();
  });

  it("returnToLatest 成功恢复双平台 resultRunIds 并重抓/导出可用", async () => {
    const flowPayload = {
      flow_id: "flow-return-ok", selection: "all", status: "done", result_status: "done",
      tracks: [
        { platform: "boss", status: "done", result_status: "done", result_run_id: "rb-ok", jobs: [{ job_id: "bu1", platform: "boss", verdict: "uncertain" }], dropped: [] },
        { platform: "zhilian", status: "done", result_status: "done", result_run_id: "rz-ok", jobs: [{ job_id: "zm1", platform: "zhilian", verdict: "match" }], dropped: [] },
      ],
    };
    apiRequestMock.mockResolvedValue({ total: 1 });
    const state = useDiscoveryState({ profileId: "return-ok-profile" }, () => {});
    const results = createResults(
      state, makeDeps(), ref("flow-return-ok"), vi.fn(async () => flowPayload),
    );
    results.enterHistoryRound({
      ok: true, has_result: true, source_run_id: "hist-old", platform: "boss", status: "partial",
      result: { ok: true, jobs: [{ job_id: "old-h", platform: "boss", verdict: "uncertain" }], dropped: [] },
    } as never);

    const landed = await results.returnToLatest();
    expect(landed).toBe("results");
    expect(state.historyMode.value).toBe(false);
    expect(state.resultRunIds.value).toEqual({ boss: "rb-ok", zhilian: "rz-ok", zhitong: "", qiancheng: "", liepin: "" });
    expect(state.recrawlableUncertainCount.value).toBe(1);

    let exportUrl = "";
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      exportUrl = String(input);
      return new Response("title\n", { status: 200, headers: { "Content-Disposition": "attachment; filename=x.csv" } });
    });
    vi.stubGlobal("fetch", fetchMock);
    vi.stubGlobal("URL", { createObjectURL: vi.fn(() => "blob:x"), revokeObjectURL: vi.fn() });
    try {
      await results.exportResultCsv();
      expect(exportUrl).toContain("run_ids=rb-ok,rz-ok");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("clears the sibling result source when loading a single-platform latest result", async () => {
    apiRequestMock.mockResolvedValue(result("zhilian", "z-latest"));
    const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
    state.resultRunIds.value = { boss: "stale-boss", zhilian: "stale-zhilian", zhitong: "", qiancheng: "", liepin: "" };
    const results = createResults(state, makeDeps(), ref(null));
    await results.loadLatestResult();

    expect(state.resultRunIds.value).toEqual({ boss: "", zhilian: "z-latest", zhitong: "", qiancheng: "", liepin: "" });
  });

  describe("enterHistoryFlow 聚合历史打开", () => {
    const flowPayload = {
      flow_id: "flow-agg-1",
      selection: "all",
      status: "done",
      result_status: "done",
      integrity: { conclusion: "succeeded" as const, label: "完整成功" },
      tracks: [
        {
          platform: "boss", status: "done", result_status: "done", result_run_id: "rb-boss", scrape_run_id: "sb-boss",
          jobs: [
            { job_id: "bm1", platform: "boss", verdict: "match", title: "BOSS匹配1" },
            { job_id: "bu1", platform: "boss", verdict: "uncertain", title: "BOSS待定1", verdict_reason: "仍需人工确认" },
          ],
          dropped: [{ platform: "boss", platform_job_id: "bd1", title: "BOSS剔除1" }],
        },
        {
          platform: "zhilian", status: "done", result_status: "done", result_run_id: "rz-zl", scrape_run_id: "sz-zl",
          jobs: [
            { job_id: "zm1", platform: "zhilian", verdict: "match", title: "智联匹配1" },
            { job_id: "zm2", platform: "zhilian", verdict: "match", title: "智联匹配2" },
            { job_id: "zn1", platform: "zhilian", verdict: "not_match", title: "智联不匹配1" },
          ],
          dropped: [
            { platform: "zhilian", platform_job_id: "zd1", title: "智联剔除1" },
            { platform: "zhilian", platform_job_id: "zd2", title: "智联剔除2" },
          ],
        },
      ],
    };

    function setupAggregate() {
      const fetchFlowResults = vi.fn(async (id: string) =>
        id === "flow-agg-1" ? flowPayload : (bridgeFlowPayloads.get(id) ?? null));
      apiRequestMock.mockImplementation(async (url: string) => {
        if (String(url).includes("/api/result-history/latest-round")) {
          return {
            ok: true, has_result: true, source_run_id: "latest-screened-1", platform: "boss",
            status: "done", result_status: "done",
            result: {
              ok: true, jobs: [{ job_id: "lat-m1", platform: "boss", verdict: "match", title: "最新匹配岗" }],
              dropped: [], total_scraped: 1, total_kept: 1, total_matched: 1, total_dropped: 0,
            },
          };
        }
        if (String(url).includes("/api/task-state/")) return { total: 1 };
        return {};
      });
      const state = useDiscoveryState({ profileId: "platform-result-test" }, () => {});
      const results = createResults(state, makeDeps(), ref(null), fetchFlowResults);
      return { state, results, fetchFlowResults };
    }

    it("拉合流接口落进 pipelineResult，合并两平台四桶且平台口径为全部", async () => {
      const { state, results } = setupAggregate();
      expect(typeof (results as Record<string, unknown>).enterHistoryFlow).toBe("function");

      const ok = await (results as unknown as { enterHistoryFlow(id: string): Promise<boolean> }).enterHistoryFlow("flow-agg-1");
      expect(ok).toBe(true);
      expect(state.historyMode.value).toBe(true);
      expect(state.isAggregateHistory.value).toBe(true);
      expect(state.resultPlatformFilter.value).toBe("all");
      expect(state.isScrapedOnly.value).toBe(false);
      expect(state.resultLoaded.value).toBe(true);
      expect(state.groups.value.matched).toHaveLength(3);
      expect(state.groups.value.unmatched).toHaveLength(1);
      expect(state.groups.value.uncertain).toHaveLength(1);
      expect(state.groups.value.dropped).toHaveLength(3);
      expect(state.groups.value.matched.map((j) => j.platform).sort()).toEqual(["boss", "zhilian", "zhilian"]);
      expect(state.resultRunIds.value).toEqual({ boss: "rb-boss", zhilian: "rz-zl", zhitong: "", qiancheng: "", liepin: "" });
      expect(state.roundStatusPayload.value?.capsule.platform).toBe("all");

      // 聚合历史内的平台筛选默认「全部」，本地筛选仍可用且能切回全部
      results.onResultPlatformFilterChange("zhilian");
      expect(state.groups.value.matched).toHaveLength(2);
      results.onResultPlatformFilterChange("all");
      expect(state.groups.value.matched).toHaveLength(3);

      // 迟到的 latest 加载不得覆盖聚合历史四桶
      await results.loadLatestResult();
      expect(state.historyRound.value?.runId).toBe("flow-agg-1");
      expect(state.groups.value.matched).toHaveLength(3);
    });

    it("支持从聚合历史回到最新结果，且之后打开单平台历史不被聚合标记污染", async () => {
      const { state, results } = setupAggregate();
      const enterAgg = (results as unknown as { enterHistoryFlow(id: string): Promise<boolean> }).enterHistoryFlow;
      expect(await enterAgg("flow-agg-1")).toBe(true);

      const landed = await results.returnToLatest();
      expect(landed).toBe("results");
      expect(state.historyMode.value).toBe(false);
      expect(state.isAggregateHistory.value).toBe(false);
      expect(state.historyRound.value).toBeNull();
      expect((state.pipelineResult.value?.jobs || []).map((j) => j.job_id)).toEqual(["lat-m1"]);

      await enterAgg("flow-agg-1");
      results.enterHistoryRound({
        ok: true, has_result: true, source_run_id: "single-b-run", platform: "boss", status: "done",
        result: { ok: true, jobs: [{ job_id: "sb1", platform: "boss", verdict: "match" }], dropped: [] },
      } as never);
      expect(state.isAggregateHistory.value).toBe(false);
      expect(state.resultPlatformFilter.value).toBe("boss");
      expect(state.roundStatusPayload.value?.capsule.platform).toBe("boss");
    });
  });
});
