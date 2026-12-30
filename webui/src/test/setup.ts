import { vi } from "vitest";
import { expectedBackendBuildHash, setBuildIdentity } from "../api";

setBuildIdentity(expectedBackendBuildHash);

// 026 B078：已结束事实持久化在 localStorage（进 04 页置位），
// 所有测试用例间统一隔离，防止跨用例污染 Discovery 恢复判定。
beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
});

const values = new Map<string, string>();
const storage: Storage = {
  get length() { return values.size; },
  clear() { values.clear(); },
  getItem(key) { return values.get(key) ?? null; },
  key(index) { return [...values.keys()][index] ?? null; },
  removeItem(key) { values.delete(key); },
  setItem(key, value) { values.set(String(key), String(value)); },
};

Object.defineProperty(globalThis, "localStorage", { value: storage, configurable: true });
Object.defineProperty(window, "localStorage", { value: storage, configurable: true });

// jsdom 不实现 IntersectionObserver；提供可手动触发的测试替身。
// 各组件 mount 时创建的实例会被推入全局数组，测试可取出最后一个手动 trigger。
class MockIntersectionObserver {
  callback: IntersectionObserverCallback;
  elements: Element[] = [];
  constructor(callback: IntersectionObserverCallback) {
    this.callback = callback;
    mockIntersectionObservers.push(this);
  }
  observe(el: Element) { this.elements.push(el); }
  unobserve(el: Element) { this.elements = this.elements.filter((e) => e !== el); }
  disconnect() { this.elements = []; }
  trigger(isIntersecting: boolean) {
    this.callback(
      this.elements.map((target) => ({ isIntersecting, target }) as IntersectionObserverEntry),
      this as unknown as IntersectionObserver,
    );
  }
}

const mockIntersectionObservers: MockIntersectionObserver[] = [];
(globalThis as unknown as { __mockIntersectionObservers: MockIntersectionObserver[] })
  .__mockIntersectionObservers = mockIntersectionObservers;
(globalThis as any).IntersectionObserver = MockIntersectionObserver;

// 037 D 批：jsdom 不实现 Web Animations API；提供记录用 no-op 桩。
// 灵动岛弹跳走 Element.animate（CSS attribute 递增不会重启动画），
// 动画开启态测试用 vi.spyOn(Element.prototype, "animate") 计数调用。
// 批四 T071：补 `finished`——Animation 合同里调用方可能等动画结束，
// 缺它会拿到 undefined 而不是 thenable。
if (typeof (Element.prototype as unknown as { animate?: unknown }).animate !== "function") {
  (Element.prototype as unknown as { animate: unknown }).animate = function () {
    return { cancel() {}, finished: Promise.resolve() };
  };
}

// jsdom 不实现 matchMedia；提供可配置替身（默认宽屏 matches=false）。
// 测试可通过 __setNarrowMatchMedia(true/false) 切换，并触发 change 事件。
//
// 037：按 query 分流（island 动画要靠 prefers-reduced-motion）。
// 默认行为：(prefers-reduced-motion: reduce) 返回 true（动画静态），
//          (max-width: ...) 返回 false（宽屏），其它返回 false。
type MatchMediaListener = (e: { matches: boolean }) => void;
let narrowMedia = false;
let reducedMedia = true; // 测试默认减少动态：保证元素直接渲染最终态。
const mediaListeners = new Map<string, Set<MatchMediaListener>>();

function listenersFor(query: string): Set<MatchMediaListener> {
  let set = mediaListeners.get(query);
  if (!set) {
    set = new Set();
    mediaListeners.set(query, set);
  }
  return set;
}

function matchesFor(query: string): boolean {
  const q = query.toLowerCase();
  if (q.includes("prefers-reduced-motion")) return reducedMedia;
  if (q.startsWith("(max-width")) return narrowMedia;
  return false;
}

(globalThis as any).matchMedia = (query: string) => {
  let current = matchesFor(query);
  return {
    get matches() { return current; },
    media: query,
    onchange: null,
    addEventListener: (_type: string, cb: MatchMediaListener) => listenersFor(query).add(cb),
    removeEventListener: (_type: string, cb: MatchMediaListener) => listenersFor(query).delete(cb),
    addListener: (cb: MatchMediaListener) => listenersFor(query).add(cb),
    removeListener: (cb: MatchMediaListener) => listenersFor(query).delete(cb),
    dispatchEvent: () => true,
    // 给 useReducedMotion 用的 ref 实例触发器：
    _setMatches(m: boolean) { current = m; },
  };
};

(globalThis as any).__setNarrowMatchMedia = (narrow: boolean) => {
  narrowMedia = narrow;
  for (const cb of listenersFor("(max-width: 760px)")) cb({ matches: narrow });
};
(globalThis as any).__setReducedMotionMatchMedia = (reduced: boolean) => {
  reducedMedia = reduced;
  for (const cb of listenersFor("(prefers-reduced-motion: reduce)")) cb({ matches: reduced });
};

// Spec050 测试桥：旧用例仍按 /api/latest-pipeline-result 造夹具；
// 新前端只读描述符 + /api/flows/<id>/results，这里把旧夹具转成新协议响应。
// 新用例直接 mock latest_round 时优先走真实响应，不触发旧接口兜底。
const legacyLatestByFlow = new Map<string, { payload: any; profileId: string; platform: "boss" | "zhilian" }>();
let legacySeq = 0;

function adaptFetchForLatestRound(originalFetch: any) {
  if (typeof originalFetch !== "function" || (originalFetch as any).__latestRoundAdapted) {
    return originalFetch;
  }
  return async (input: any, init?: any) => {
    const url = String(typeof input === "string" ? input : input?.url || "");
    if (url.includes("/api/result-history/latest-round")) {
      const profileId = new URL(url, "http://localhost").searchParams.get("profile_id") || "";
      let response = await originalFetch(input, init);
      let raw: any = null;
      try { raw = await response.clone().json(); } catch { /* non-json response */ }
      if (raw?.latest_round || typeof raw?.state === "string") return response;
      if (!response.ok) return response;
      // 旧 Flow 视图用例只给 /api/flows/current 与 /api/flows/<id>/results 造夹具：
      // 先按当前 Flow 合成描述符，与后端解析口径保持一致。
      let flow: any = null;
      try {
        const flowResponse = await originalFetch(
          `/api/flows/current?profile_id=${encodeURIComponent(profileId)}`,
          init,
        );
        const flowJson: any = await flowResponse.clone().json();
        flow = flowJson?.flow || null;
      } catch { /* no flow fixture */ }
      if (flow && typeof flow === "object" && flow.id && !flow.legacy) {
        const status = String(flow.status || "");
        const selection = flow.selection === "all" || flow.selection === "boss" || flow.selection === "zhilian"
          ? flow.selection : "boss";
        const tracks = Array.isArray(flow.tracks) ? flow.tracks : [];
        const runIds: Record<string, string> = {};
        for (const track of tracks) {
          if (track?.result_run_id) runIds[track.platform] = String(track.result_run_id);
        }
        const emptyCompleted = status === "done" || status === "stopped";
        return new Response(JSON.stringify({
          ok: true,
          profile_id: profileId,
          latest_round: {
            state: emptyCompleted ? "completed" : "active",
            flow_id: String(flow.id),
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
          },
        }), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      let legacy: any = null;
      try {
        const legacyResponse = await originalFetch(
          `/api/latest-pipeline-result?profile_id=${encodeURIComponent(profileId)}`,
          init,
        );
        legacy = await legacyResponse.clone().json();
      } catch { /* no legacy fixture */ }
      if (legacy?.has_result) {
        const inferredPlatform = legacy.platform
          || legacy.round_context?.platform
          || legacy.result?.jobs?.find((job: any) => job?.platform)?.platform
          || legacy.result?.dropped?.find((job: any) => job?.platform)?.platform;
        const platform: "boss" | "zhilian" = inferredPlatform === "zhilian" ? "zhilian" : "boss";
        const sourceRunId = String(legacy.source_run_id || "").trim();
        const baseFlowId = sourceRunId || `legacy-${++legacySeq}`;
        const existing = legacyLatestByFlow.get(baseFlowId);
        const flowId = existing && existing.profileId !== profileId
          ? `${baseFlowId}::${profileId}` : baseFlowId;
        legacyLatestByFlow.set(flowId, { payload: legacy, profileId, platform });
        return new Response(JSON.stringify({
          ok: true,
          profile_id: profileId,
          latest_round: {
            state: "completed",
            flow_id: flowId,
            selection: platform,
            legacy: true,
            status: legacy.status || "done",
            archived: null,
            result_run_ids: sourceRunId ? { [platform]: sourceRunId } : {},
            tracks: [{
              platform,
              status: legacy.result_status || legacy.status || "done",
              stage: null,
              result_run_id: sourceRunId || null,
            }],
          },
        }), { status: 200, headers: { "Content-Type": "application/json" } });
      }
      if (legacy && legacy.ok === false) {
        return new Response(JSON.stringify(legacy), {
          status: 200, headers: { "Content-Type": "application/json" },
        });
      }
      return new Response(JSON.stringify({
        ok: true, profile_id: profileId,
        latest_round: {
          state: "empty", flow_id: null, selection: null, legacy: false,
          status: null, archived: null, result_run_ids: {}, tracks: [],
        },
      }), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    const flowMatch = url.match(/\/api\/flows\/([^/]+)\/results/);
    if (flowMatch && legacyLatestByFlow.has(decodeURIComponent(flowMatch[1]))) {
      const flowId = decodeURIComponent(flowMatch[1]);
      const entry = legacyLatestByFlow.get(flowId)!;
      const raw = entry.payload;
      const jobs = (Array.isArray(raw.result?.jobs) ? raw.result.jobs : []).map(
        (job: any) => (job && typeof job === "object"
          ? { ...job, platform: job.platform || entry.platform } : job),
      );
      const dropped = (Array.isArray(raw.result?.dropped) ? raw.result.dropped : []).map(
        (job: any) => (job && typeof job === "object"
          ? { ...job, platform: job.platform || entry.platform } : job),
      );
      const resultStatus = raw.result_status
        || (raw.status === "scraped_only" ? "scraped_only" : raw.status === "done" ? "done" : undefined);
      return new Response(JSON.stringify({
        ok: true,
        results: {
          flow_id: flowId,
          profile_id: raw.profile_id || entry.profileId,
          selection: entry.platform,
          status: raw.status || "done",
          result_status: resultStatus,
          integrity: raw.integrity ?? null,
          notice_sent: raw.notice_sent,
          started_at: raw.started_at,
          finished_at: raw.finished_at,
          execution_config: raw.execution_config ?? null,
          round_context: raw.round_context ?? null,
          tracks: [{
            platform: entry.platform,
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
          screened_count: jobs.length + dropped.length,
        },
      }), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    return originalFetch(input, init);
  };
}

const originalStubGlobal = vi.stubGlobal.bind(vi);
(vi as any).stubGlobal = (name: string, value: any) => {
  if (name === "fetch") {
    legacyLatestByFlow.clear();
    return originalStubGlobal(name, adaptFetchForLatestRound(value));
  }
  return originalStubGlobal(name, value);
};

// 批四 T071：模块级测试替身跨用例复位（声明全部就绪后注册）。
// matchMedia 的窄屏/减少动效开关与已注册监听、以及 IntersectionObserver
// 假件实例都必须逐用例归零，否则前一用例的设置/实例会泄漏到后面的用例。
beforeEach(() => {
  narrowMedia = false;
  reducedMedia = true;
  mediaListeners.clear();
  mockIntersectionObservers.length = 0;
  legacyLatestByFlow.clear();
  legacySeq = 0;
});
