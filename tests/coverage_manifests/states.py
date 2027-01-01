"""Spec 053 T052：任务状态与结果分桶清单（单一正本，FR-026）。

代码侧真值取自纯常量模块：
- 统一任务状态 ``webui.store_constants.TASK_STATUSES`` 及 ``TASK_TO_RUN_STATUS`` 映射；
- 运行状态 ``webui.store_constants.RUN_STATUSES``；
- 筛选结果分桶 ``webui.store_runs.SCREENING_VERDICT_VALUES``。

清单逐条登记守护该状态/分桶的现有测试文件与测试方法；守卫双向核对集合与
映射值，并用 AST 核验方法真实存在、方法体包含该值字面量且含断言。
"""

from __future__ import annotations

STATE_COVERAGE: dict[str, dict] = {
    'run:failed': {
        'domain': 'run',
        'value': 'failed',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_succeeded_without_round_downgrades_to_failed',),
    },
    'run:interrupted': {
        'domain': 'run',
        'value': 'interrupted',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_restart_marks_running_screening_run_interrupted', 'test_new_store_marks_unfinished_tasks_interrupted'),
    },
    'run:partial': {
        'domain': 'run',
        'value': 'partial',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_recount_pipeline_result_updates_counts_and_status', 'test_save_pipeline_result_with_pending_jobs_marks_partial'),
    },
    'run:paused': {
        'domain': 'run',
        'value': 'paused',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_non_succeeded_run_refuses_downgrade', 'test_claim_paused_screening_run_clears_block_reason'),
    },
    'run:queued': {
        'domain': 'run',
        'value': 'queued',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_screening_run_lifecycle', 'test_run_query_with_controlled_paths'),
    },
    'run:running': {
        'domain': 'run',
        'value': 'running',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_claim_paused_screening_run_clears_block_reason', 'test_restart_marks_running_screening_run_interrupted'),
    },
    'run:succeeded': {
        'domain': 'run',
        'value': 'succeeded',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_flow_with_visible_round_refuses_downgrade', 'test_screening_run_lifecycle'),
    },
    'task:cancelled': {
        'domain': 'task',
        'value': 'cancelled',
        'test_file': 'tests/test_flow_abandon.py',
        'test_names': ('test_durable_running_or_queued_task_blocks_abandon_but_paused_track_does_not', 'test_half_success_failed_flow_keeps_done_track_and_results'),
        'maps_to': 'interrupted',
    },
    'task:completed': {
        'domain': 'task',
        'value': 'completed',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_running_cannot_skip_evaluation_and_complete',),
        'maps_to': 'succeeded',
    },
    'task:completed_with_pending': {
        'domain': 'task',
        'value': 'completed_with_pending',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_save_pipeline_result_with_pending_jobs_marks_partial',),
        'maps_to': 'partial',
    },
    'task:failed': {
        'domain': 'task',
        'value': 'failed',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_succeeded_without_round_downgrades_to_failed',),
        'maps_to': 'failed',
    },
    'task:paused': {
        'domain': 'task',
        'value': 'paused',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_non_succeeded_run_refuses_downgrade', 'test_claim_paused_screening_run_clears_block_reason'),
        'maps_to': 'paused',
    },
    'task:running': {
        'domain': 'task',
        'value': 'running',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_claim_paused_screening_run_clears_block_reason', 'test_restart_marks_running_screening_run_interrupted'),
        'maps_to': 'running',
    },
    'task:waiting': {
        'domain': 'task',
        'value': 'waiting',
        'test_file': 'tests/test_task_state_elapsed_freeze.py',
        'test_names': ('test_not_started_queued_uses_durable_anchor_like_terminal_states',),
        'maps_to': 'queued',
    },
    'verdict:dropped': {
        'domain': 'verdict',
        'value': 'dropped',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_flow_with_visible_round_refuses_downgrade', 'test_global_and_platform_latest_share_filter'),
    },
    'verdict:kept': {
        'domain': 'verdict',
        'value': 'kept',
        'test_file': 'tests/test_screen_flow.py',
        'test_names': ('test_chain_fallback_checks_every_candidate', 'test_missing_context_does_not_assume_old_domain_verdicts'),
    },
    'verdict:match': {
        'domain': 'verdict',
        'value': 'match',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_flow_with_visible_round_refuses_downgrade', 'test_global_and_platform_latest_share_filter'),
    },
    'verdict:mismatch': {
        'domain': 'verdict',
        'value': 'mismatch',
        'test_file': 'tests/test_flow_aggregate_history.py',
        'test_names': ('test_flow_results_reads_archived_track_snapshots_jobs_and_dropped',),
    },
    'verdict:not_match': {
        'domain': 'verdict',
        'value': 'not_match',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_recount_pipeline_result_updates_counts_and_status', 'test_result_snapshot_verdict_writeback_keeps_reason_and_caveats'),
    },
    'verdict:uncertain': {
        'domain': 'verdict',
        'value': 'uncertain',
        'test_file': 'tests/webui_store/test_store_domains.py',
        'test_names': ('test_load_latest_pipeline_result_parses_legacy_json_verdict_cell', 'test_recount_pipeline_result_updates_counts_and_status'),
    },
}
