"""Contracts for the shared frozen-browser activation boundary."""

from __future__ import annotations

import ast
import pathlib
import unittest
from unittest import mock

from webui import app_support
from webui.frozen_browser_identity import (
    FrozenBrowserBindingError,
    activate_frozen_browser_run,
)

class FrozenBrowserActivationContractTests(unittest.TestCase):
    def test_app_support_delegates_activation_without_platform_branches(self):
        import tempfile
        from webui.app import create_app

        with tempfile.TemporaryDirectory() as tmp:
            app = create_app({
                "TESTING": True,
                "START_TASKS": False,
                "RESULT_DIR": str(pathlib.Path(tmp) / "results"),
                "DB_PATH": str(pathlib.Path(tmp) / "state" / "webui.db"),
            })
            try:
                ctx = app.config["PIPELINE_CONTEXT"]
                self.assertTrue(callable(ctx.activate_run_browser))
                self.assertTrue(callable(ctx.activate_task_browser))
                with mock.patch("webui.frozen_browser_identity.activate_frozen_browser_run") as activate, \
                        mock.patch("webui.pipeline_exec.set_active_cdp_data_dir") as set_dir:
                    run = {"platform": "qiancheng", "browser_account": "acc-q", "profile_key": "qiancheng:acc-q"}
                    ctx.activate_run_browser(run)
                    ctx.tasks["task-br-1"] = {"task_id": "task-br-1", "platform": "boss", "browser_account": "old"}
                    ctx.activate_task_browser("task-br-1", platform="zhilian", browser_account="acc-z")
                self.assertEqual(activate.call_count, 2)
                first_arg = activate.call_args_list[0].args[0]
                self.assertEqual(first_arg["platform"], "qiancheng")
                self.assertEqual(first_arg["browser_account"], "acc-q")
                second_arg = activate.call_args_list[1].args[0]
                self.assertEqual(second_arg["platform"], "zhilian")
                self.assertEqual(second_arg["browser_account"], "acc-z")
                for call in activate.call_args_list:
                    self.assertEqual(call.kwargs["accounts_path"], app.config["BROWSER_ACCOUNTS_PATH"])
                    self.assertIs(call.kwargs["activate"], set_dir)
            finally:
                executor = app.config.get("PIPELINE_EXECUTOR")
                if executor is not None:
                    executor.shutdown(wait=False)

    def test_legacy_boss_account_and_account_profile_key_use_9222(self):
        activated: list[str] = []
        profile = activate_frozen_browser_run(
            {
                "platform": "boss",
                "execution_params": {
                    "platform": "boss",
                    "browser_account": "a",
                    "profile_key": "a",
                },
            },
            fallback_account=lambda _run: "unexpected-fallback",
            accounts_path="unused",
            resolve_account=lambda account, _path: f"/profiles/{account}",
            activate=activated.append,
        )

        self.assertEqual(profile.browser_account, "a")
        self.assertEqual(profile.profile_key, "boss:a")
        self.assertEqual(profile.cdp_port, 9222)
        self.assertEqual(activated, [profile.profile_dir])

    def test_complete_zhilian_identity_never_uses_boss_fallback(self):
        fallback = mock.Mock(side_effect=AssertionError("must not fallback"))
        activated: list[str] = []

        profile = activate_frozen_browser_run(
            {
                "platform": "zhilian",
                "execution_params": {
                    "platform": "zhilian",
                    "browser_account": "a",
                    "profile_key": "zhilian:a",
                    "cdp_port": 9223,
                    "execution_config": {},
                },
            },
            fallback_account=fallback,
            accounts_path="unused",
            resolve_account=lambda account, _path: f"/profiles/{account}",
            activate=activated.append,
        )

        self.assertEqual(profile.platform, "zhilian")
        self.assertEqual(profile.profile_key, "zhilian:a")
        self.assertEqual(profile.cdp_port, 9223)
        fallback.assert_not_called()
        self.assertEqual(activated, [profile.profile_dir])

    def test_missing_zhilian_identity_is_strict_and_does_not_fallback(self):
        fallback = mock.Mock(return_value="a")

        with self.assertRaises(FrozenBrowserBindingError):
            activate_frozen_browser_run(
                {
                    "platform": "zhilian",
                    "execution_params": {
                        "platform": "zhilian",
                        "execution_config": {},
                    },
                },
                fallback_account=fallback,
                accounts_path="unused",
                resolve_account=lambda account, _path: f"/profiles/{account}",
                activate=lambda _profile: None,
            )

        fallback.assert_not_called()

if __name__ == "__main__":
    unittest.main()
