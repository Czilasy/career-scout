"""Spec 053 T051：用户可见入口清单（单一正本，FR-025）。

代码侧发现口径（守卫按同一规则枚举，新增未登记入口即报红）：
1. ``webui/src/views/**/*.vue`` 下全部页面视图；
2. ``webui/src/components/**/*Dialog.vue`` 与 ``*Drawer.vue`` 下全部弹窗与抽屉；
3. ``webui/src/App.vue`` 中带静态 ``data-testid`` 的 ``<button>`` 顶栏按钮。

清单只回答「入口在哪、由哪个测试文件负责、用什么选择器守可见性与可点性」，
守卫只做双向比对与测试块存在性核对，不修改任何产品代码。
"""

from __future__ import annotations

ENTRIES: dict[str, dict] = {
    'button:history-trigger': {
        'kind': 'button',
        'source': 'webui/src/App.vue',
        'testid': 'history-trigger',
        'test_file': 'webui/src/__tests__/App.spec.ts',
        'visible_markers': ('history-trigger',),
        'click_markers': ('history-trigger',),
    },
    'button:reminder-trigger': {
        'kind': 'button',
        'source': 'webui/src/App.vue',
        'testid': 'reminder-trigger',
        'test_file': 'webui/src/__tests__/App.spec.ts',
        'visible_markers': ('reminder-trigger',),
        'click_markers': ('reminder-trigger',),
    },
    'button:settings-trigger': {
        'kind': 'button',
        'source': 'webui/src/App.vue',
        'testid': 'settings-trigger',
        'test_file': 'webui/src/__tests__/App.spec.ts',
        'visible_markers': ('settings-trigger',),
        'click_markers': ('settings-trigger',),
    },
    'button:theme-toggle': {
        'kind': 'button',
        'source': 'webui/src/App.vue',
        'testid': 'theme-toggle',
        'test_file': 'webui/src/__tests__/App.spec.ts',
        'visible_markers': ('theme-toggle',),
        'click_markers': ('theme-toggle',),
    },
    'component:webui/src/components/AiSettingsDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/AiSettingsDialog.vue',
        'test_file': 'webui/src/components/__tests__/AiSettingsDialog.spec.ts',
        'visible_markers': ('.ai-local-notice', 'form'),
        'click_markers': ('.ai-local-notice',),
    },
    'component:webui/src/components/BaseDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/BaseDialog.vue',
        'test_file': 'webui/src/components/__tests__/BaseDialog.spec.ts',
        'visible_markers': ('.dialog-header button', '.dialog-panel', '[role="dialog"]'),
        'click_markers': ('.dialog-header button', '[role="dialog"]'),
    },
    'component:webui/src/components/BrowserAccountsDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/BrowserAccountsDialog.vue',
        'test_file': 'webui/src/components/__tests__/BrowserAccountsDialog.spec.ts',
        'visible_markers': ('[data-testid="account-platforms-a"]', '[data-platform="boss"]', '[data-platform="zhilian"]'),
        'click_markers': ('[data-testid="account-state-b-boss"]', '[data-testid="open-boss-a"]', '[data-testid="open-zhilian-a"]'),
    },
    'component:webui/src/components/EnvCheckDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/EnvCheckDialog.vue',
        'test_file': 'webui/src/components/__tests__/EnvCheckDialog.spec.ts',
        'visible_markers': ('[data-testid="env-group-ai"]', '[data-testid="env-group-browser"]', '[data-testid="env-group-local"]'),
        'click_markers': ('[data-testid="env-ai-test"]', '[data-testid="env-check-rerun"]', '[data-testid="env-item-ai_key"] button'),
    },
    'component:webui/src/components/JobLifecycleDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/JobLifecycleDialog.vue',
        'test_file': 'webui/src/components/__tests__/JobLifecycleDialog.spec.ts',
        'visible_markers': ('[data-testid="lifecycle-dialog"]', '[data-testid="lifecycle-dialog-close"]', '[role="dialog"]'),
        'click_markers': ('[data-testid="lifecycle-dialog"]', '[data-testid="lifecycle-dialog-close"]'),
    },
    'component:webui/src/components/LogViewerDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/LogViewerDialog.vue',
        'test_file': 'webui/src/components/__tests__/LogViewerDialog.spec.ts',
        'visible_markers': ('[data-testid="log-go-bottom"]', '[data-testid="log-viewer"]', '.log-line'),
        'click_markers': ('[data-testid="log-body"]', '[data-testid="log-go-bottom"]', '.log-line'),
    },
    'component:webui/src/components/OneClickScreenDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/OneClickScreenDialog.vue',
        'test_file': 'webui/src/components/__tests__/OneClickScreenDialog.spec.ts',
        'visible_markers': ('[data-testid="one-click-confirm"]', '[data-testid="one-click-old-result-hint"]', '[role="dialog"]'),
        'click_markers': ('[data-testid="one-click-cancel"]', '[data-testid="one-click-confirm"]', '[role="tab"]'),
    },
    'component:webui/src/components/PauseBatchChoiceDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/PauseBatchChoiceDialog.vue',
        'test_file': 'webui/src/components/__tests__/PauseBatchChoiceDialog.spec.ts',
        'visible_markers': ('[data-testid="pause-graceful"]', '[data-testid="pause-immediate"]', '[role="dialog"]'),
        'click_markers': ('[data-testid="pause-graceful"]', '[data-testid="pause-immediate"]', '.dialog-header .icon-button'),
    },
    'component:webui/src/components/ReminderDrawer.vue': {
        'kind': 'drawer',
        'source': 'webui/src/components/ReminderDrawer.vue',
        'test_file': 'webui/src/components/__tests__/ReminderDrawer.spec.ts',
        'visible_markers': ('[data-testid="reminder-close"]', '[data-testid="reminder-drawer"]', '[data-testid="reminder-loading"]'),
        'click_markers': ('[data-testid="reminder-error"]', '[data-testid="reminder-list"]', '[data-testid="reminder-retry"]'),
    },
    'component:webui/src/components/ResultHistoryDrawer.vue': {
        'kind': 'drawer',
        'source': 'webui/src/components/ResultHistoryDrawer.vue',
        'test_file': 'webui/src/components/__tests__/ResultHistoryDrawer.spec.ts',
        'visible_markers': ('[data-testid="history-close"]', '[data-testid="history-delete-trigger"]', '.history-drawer'),
        'click_markers': ('[data-testid="history-close"]', '[data-testid="history-delete-trigger"]', '.history-drawer'),
    },
    'component:webui/src/components/UpdateDialog.vue': {
        'kind': 'dialog',
        'source': 'webui/src/components/UpdateDialog.vue',
        'test_file': 'webui/src/components/__tests__/UpdateDialog.spec.ts',
        'visible_markers': ('[data-testid="update-error"]', '[data-testid="update-notes"]', 'li'),
        'click_markers': ('[data-testid="update-download"]', '[data-testid="update-error"]', '[data-testid="update-restart"]'),
    },
    'component:webui/src/views/DiscoveryView.vue': {
        'kind': 'view',
        'source': 'webui/src/views/DiscoveryView.vue',
        'test_file': 'webui/src/views/__tests__/DiscoveryView.spec.ts',
        'visible_markers': ('[data-testid="job-row"]', '.job-detail-actions .button.danger', '.job-row'),
        'click_markers': ('[data-testid="job-row"]', '.job-detail-actions .button.danger', '.job-row'),
    },
}
