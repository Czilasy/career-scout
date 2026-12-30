# -*- coding: utf-8 -*-
"""智通直聘 041 迁移纯函数（051 树枝）。

只做两件事：
1. 放宽 ``flows.selection`` 与 ``flow_tracks.platform`` 的 CHECK 约束以容纳
   ``zhitong``（表重建，保留列/UNIQUE/外键/索引，历史数据原样保留）；
2. 提供升级前备份判定纯函数，供 ``webui/store.py`` 查表调用。

历史迁移文件与历史函数体 0 改动（FR-047）。
"""

from __future__ import annotations

import sqlite3

ZHITONG_MIGRATION_VERSION = 41

#: 041 之前的备份目标版本（沿用历史 28）。
LEGACY_BACKUP_TARGET_VERSION = 28

_FLOW_PLATFORMS_SQL = "'all', 'boss', 'zhilian', 'zhitong'"

_FLOW_CHECK_SQL = "'boss', 'zhilian', 'zhitong'"

FLOWS_TABLE_DDL = f"""
CREATE TABLE flows_v41 (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    selection TEXT NOT NULL CHECK (selection IN ({_FLOW_PLATFORMS_SQL})),
    start_key TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (profile_id) REFERENCES candidate_profiles(id) ON DELETE CASCADE
)
"""

FLOW_TRACKS_TABLE_DDL = f"""
CREATE TABLE flow_tracks_v41 (
    id TEXT PRIMARY KEY,
    flow_id TEXT NOT NULL,
    platform TEXT NOT NULL CHECK (platform IN ({_FLOW_CHECK_SQL})),
    scrape_run_id TEXT,
    screen_run_id TEXT,
    result_run_id TEXT,
    confirmed_filters_snapshot TEXT NOT NULL DEFAULT '{{}}',
    submission_snapshot_json TEXT NOT NULL DEFAULT '{{}}',
    status TEXT NOT NULL DEFAULT 'queued',
    stage TEXT NOT NULL DEFAULT 'pending',
    error_code TEXT,
    reason TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (flow_id, platform),
    FOREIGN KEY (flow_id) REFERENCES flows(id) ON DELETE CASCADE,
    FOREIGN KEY (scrape_run_id) REFERENCES search_runs(id) ON DELETE SET NULL,
    FOREIGN KEY (screen_run_id) REFERENCES screening_runs(id) ON DELETE SET NULL,
    FOREIGN KEY (result_run_id) REFERENCES screening_runs(id) ON DELETE SET NULL
)
"""

INDEX_DDL: tuple[str, ...] = (
    """
    CREATE UNIQUE INDEX IF NOT EXISTS idx_flows_profile_start_key
    ON flows(profile_id, start_key)
    WHERE start_key IS NOT NULL AND start_key <> ''
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_flows_profile_updated
    ON flows(profile_id, updated_at DESC, created_at DESC)
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_flow_tracks_flow_status
    ON flow_tracks(flow_id, status, updated_at DESC)
    """,
)

_LEGAL_SELECTIONS = frozenset({"all", "boss", "zhilian"})

_LEGAL_PLATFORMS = frozenset({"boss", "zhilian"})


def should_backup_before_migration(source_version: int) -> bool:
    """升级前是否需要一致性备份：未建库/空库跳过，1~40 需要，≥41 不重复。"""
    try:
        version = int(source_version)
    except (TypeError, ValueError):
        return False
    return 1 <= version < ZHITONG_MIGRATION_VERSION


def migration_backup_target_version(source_version: int) -> int:
    """备份文件名中的目标版本：28 之前仍写 28，28~40 写 41。"""
    try:
        version = int(source_version)
    except (TypeError, ValueError):
        return LEGACY_BACKUP_TARGET_VERSION
    if version >= ZHITONG_MIGRATION_VERSION:
        return ZHITONG_MIGRATION_VERSION
    if version >= LEGACY_BACKUP_TARGET_VERSION:
        return ZHITONG_MIGRATION_VERSION
    return LEGACY_BACKUP_TARGET_VERSION


def precheck_legacy_rows(conn: sqlite3.Connection) -> None:
    """迁移前预检：存量 selection/platform 必须落在旧合法值域。"""
    invalid_selection = conn.execute(
        "SELECT COUNT(*) FROM flows WHERE selection IS NULL "
        "OR selection NOT IN ('all', 'boss', 'zhilian')"
    ).fetchone()[0]
    if int(invalid_selection or 0):
        raise ValueError("flows.selection contains values outside legacy domain")
    invalid_platform = conn.execute(
        "SELECT COUNT(*) FROM flow_tracks WHERE platform IS NULL "
        "OR platform NOT IN ('boss', 'zhilian')"
    ).fetchone()[0]
    if int(invalid_platform or 0):
        raise ValueError("flow_tracks.platform contains values outside legacy domain")


def rebuild_flow_tables(conn: sqlite3.Connection) -> None:
    """重建 flows/flow_tracks 以放宽 CHECK；保留全部行、外键与索引。

    调用方负责在事务外关闭/恢复 ``PRAGMA foreign_keys``；本函数只执行 SQL。
    """
    precheck_legacy_rows(conn)
    conn.execute("DROP TABLE IF EXISTS flows_v41")
    conn.execute("DROP TABLE IF EXISTS flow_tracks_v41")
    conn.execute(FLOWS_TABLE_DDL)
    conn.execute(FLOW_TRACKS_TABLE_DDL)
    conn.execute(
        "INSERT INTO flows_v41 (id, profile_id, selection, start_key, created_at, updated_at) "
        "SELECT id, profile_id, selection, start_key, created_at, updated_at FROM flows"
    )
    conn.execute(
        "INSERT INTO flow_tracks_v41 (id, flow_id, platform, scrape_run_id, screen_run_id, "
        "result_run_id, confirmed_filters_snapshot, submission_snapshot_json, status, stage, "
        "error_code, reason, created_at, updated_at) "
        "SELECT id, flow_id, platform, scrape_run_id, screen_run_id, result_run_id, "
        "confirmed_filters_snapshot, submission_snapshot_json, status, stage, error_code, "
        "reason, created_at, updated_at FROM flow_tracks"
    )
    conn.execute("DROP TABLE flow_tracks")
    conn.execute("DROP TABLE flows")
    conn.execute("ALTER TABLE flows_v41 RENAME TO flows")
    conn.execute("ALTER TABLE flow_tracks_v41 RENAME TO flow_tracks")
    for statement in INDEX_DDL:
        conn.execute(statement)
