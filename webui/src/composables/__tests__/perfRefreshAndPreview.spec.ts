import { useDiscoveryState } from "../useDiscoveryState";
import { useDiscoveryResults } from "../useDiscoveryResults";
import { sameTaskProgress } from "../useDiscoveryTasks";
import type { ResultsNeeds, RoundFlowLike } from "../discoveryDeps";
import type { LatestRoundDescriptor } from "../useLatestRound";
import { apiRequest } from "../../api";

vi.mock("../../api", () => ({
  apiRequest: vi.fn(),
  errorMessage: (_error: unknown, fallback: string) => fallback,
  settingsApi: { get: vi.fn(), save: vi.fn(), selectMode: vi.fn() },
  userFacingMessage: (_error: unknown, fallback: string) => fallback,
  ApiError: class ApiError extends Error {},
}));

const apiRequestMock = apiRequest as unknown as ReturnType<typeof vi.fn>;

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

function makeResultsDeps(): ResultsNeeds {
  return {
    emit: vi.fn(),
    notify: vi.fn(),
    pollRecrawl: vi.fn(async () => {}),
    pollTask: vi.fn(async () => {}),
    props: { profileId: "perf-refresh" },
    roundFlow,
    setDraftPlatform: vi.fn(),
    fetchLatestRound: vi.fn(async (): Promise<LatestRoundDescriptor> => ({
      state: "completed", flow_id: "run-same", selection: "boss", legacy: false,
      status: "done", archived: null, result_run_ids: { boss: "run-same" },
      tracks: [{ platform: "boss", status: "done", stage: null, result_run_id: "run-same" }],
    })),
    applyLatestRoundContext: vi.fn(async () => {}),
  };
}

describe("第 3 件：后台轮询与筛选输入不瞎刷界面", () => {
  beforeEach(() => {
    apiRequestMock.mockReset();
  });

  it("preservePresentation 拉到的内容与当前完全一致时，不替换 pipelineResult 引用", async () => {
    const state = useDiscoveryState({ profileId: "perf-refresh" }, () => {});
    const results = useDiscoveryResults(state, makeResultsDeps());
    apiRequestMock.mockResolvedValue({
      ok: true,
      results: {
        flow_id: "run-same", profile_id: "perf-refresh", selection: "boss", status: "done", result_status: "done",
        tracks: [{
          platform: "boss", status: "done", stage: "complete", result_run_id: "run-same", result_status: "done",
          jobs: [{ job_id: "j1", platform_job_id: "j1", platform: "boss", verdict: "match" }],
          dropped: [], total_scraped: 1, total_kept: 1, total_matched: 1, total_dropped: 0,
        }],
        jobs: [],
      },
    });

    await results.loadLatestResult();
    const before = state.pipelineResult.value;
    expect(before).not.toBeNull();

    await results.loadLatestResult({ preservePresentation: true });
    expect(state.pipelineResult.value).toBe(before);
  });

  it("sameTaskProgress 区分真正变化与重复轮询", () => {
    expect(typeof sameTaskProgress).toBe("function");
    const a = { status: "running", total: 100, success_count: 40, progress: { overall_percent: 40, current: 40, message: "处理中" } };
    const b = { status: "running", total: 100, success_count: 40, progress: { overall_percent: 40, current: 40, message: "处理中" } };
    const c = { status: "running", total: 100, success_count: 41, progress: { overall_percent: 41, current: 41, message: "处理中" } };
    expect(sameTaskProgress(a as never, b as never)).toBe(true);
    expect(sameTaskProgress(a as never, c as never)).toBe(false);
  });

});
