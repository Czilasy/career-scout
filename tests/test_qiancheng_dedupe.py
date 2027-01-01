# -*- coding: utf-8 -*-
"""052 T017：跨平台去重对手表与未知平台拦截测试。"""

from __future__ import annotations

import unittest

from webui.cross_platform_dedupe import DEDUPE_PEER_PLATFORMS
from webui.platform_specs import PLATFORM_SPECS, platform_keys


class QianchengDedupeTests(unittest.TestCase):
    def test_old_platform_peer_tables_are_unchanged(self):
        self.assertEqual(DEDUPE_PEER_PLATFORMS["boss"], ("zhilian",))
        self.assertEqual(DEDUPE_PEER_PLATFORMS["zhilian"], ("boss",))
        self.assertEqual(DEDUPE_PEER_PLATFORMS["zhitong"], ("boss", "zhilian"))

    def test_qiancheng_compares_three_platforms(self):
        self.assertEqual(
            DEDUPE_PEER_PLATFORMS["qiancheng"], ("boss", "zhilian", "zhitong")
        )

    def test_every_known_platform_has_peer_config(self):
        for key in platform_keys():
            self.assertIn(key, DEDUPE_PEER_PLATFORMS)
            self.assertTrue(DEDUPE_PEER_PLATFORMS[key], key)

    def test_peer_table_is_derived_from_single_registry(self):
        for spec in PLATFORM_SPECS:
            self.assertEqual(DEDUPE_PEER_PLATFORMS[spec.key], spec.dedupe_peers)


if __name__ == "__main__":
    unittest.main()
