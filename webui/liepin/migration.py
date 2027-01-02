# -*- coding: utf-8 -*-
"""猎聘 043 迁移纯函数（054 树枝）。

放宽 ``flows.selection`` 与 ``flow_tracks.platform`` 的 CHECK 约束，允许
全部已注册平台键（054 起为 boss/zhilian/zhitong/qiancheng/liepin）。表重建保留
列/UNIQUE/外键/索引，历史数据原样保留；不改历史迁移文件。
"""

from __future__ import annotations

import sqlite3

from webui.platform_specs import PLATFORM_KEYS

LIEPIN_MIGRATION_VERSION = 43

_PLATFORM_SQL = ", ".join(f"'{key}'" for key in PLATFORM_KEYS)

_SELECTION_SQL = "'all', " + _PLATFORM_SQL

FLOWS_TABLE_DDL = f"""
CREATE TABLE flows_v43 (
    id TEXT PRIMARY KEY,
    profile_id TEXT NOT NULL,
    selection TEXT NOT NULL CHECK (selection IN ({_SELECTION_SQL})),
    start_key TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (profile_id) REFERENCES candidate_profiles(id) ON DELETE CASCADE
)
"""

FLOW_TRACKS_TABLE_DDL = f"""
CREATE TABLE flow_tracks_v43 (
    id TEXT PRIMARY KEY,
    flow_id TEXT NOT NULL,
    platform TEXT NOT NULL CHECK (platform IN ({_PLATFORM_SQL})),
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


def precheck_legacy_rows(conn: sqlite3.Connection) -> None:
    """迁移前预检：存量 selection/platform 必须落在当前已知平台域。"""
    placeholders = ", ".join("?" for _ in PLATFORM_KEYS)
    invalid_selection = conn.execute(
        f"SELECT COUNT(*) FROM flows WHERE selection IS NULL "
        f"OR selection NOT IN ('all', {placeholders})",
        tuple(PLATFORM_KEYS),
    ).fetchone()[0]
    if int(invalid_selection or 0):
        raise ValueError("flows.selection contains values outside known domain")
    invalid_platform = conn.execute(
        f"SELECT COUNT(*) FROM flow_tracks WHERE platform IS NULL "
        f"OR platform NOT IN ({placeholders})",
        tuple(PLATFORM_KEYS),
    ).fetchone()[0]
    if int(invalid_platform or 0):
        raise ValueError("flow_tracks.platform contains values outside known domain")


def rebuild_flow_tables(conn: sqlite3.Connection) -> None:
    """重建 flows/flow_tracks 以放宽 CHECK；保留全部行、外键与索引。"""
    precheck_legacy_rows(conn)
    conn.execute("DROP TABLE IF EXISTS flows_v43")
    conn.execute("DROP TABLE IF EXISTS flow_tracks_v43")
    conn.execute(FLOWS_TABLE_DDL)
    conn.execute(FLOW_TRACKS_TABLE_DDL)
    conn.execute(
        "INSERT INTO flows_v43 (id, profile_id, selection, start_key, created_at, updated_at) "
        "SELECT id, profile_id, selection, start_key, created_at, updated_at FROM flows"
    )
    conn.execute(
        "INSERT INTO flow_tracks_v43 (id, flow_id, platform, scrape_run_id, screen_run_id, "
        "result_run_id, confirmed_filters_snapshot, submission_snapshot_json, status, stage, "
        "error_code, reason, created_at, updated_at) "
        "SELECT id, flow_id, platform, scrape_run_id, screen_run_id, result_run_id, "
        "confirmed_filters_snapshot, submission_snapshot_json, status, stage, error_code, "
        "reason, created_at, updated_at FROM flow_tracks"
    )
    conn.execute("DROP TABLE flow_tracks")
    conn.execute("DROP TABLE flows")
    conn.execute("ALTER TABLE flows_v43 RENAME TO flows")
    conn.execute("ALTER TABLE flow_tracks_v43 RENAME TO flow_tracks")
    for statement in INDEX_DDL:
        conn.execute(statement)
