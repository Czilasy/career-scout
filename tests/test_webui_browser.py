"""Static browser-safety and accessibility contracts for the Vue WebUI.

Runtime behavior lives in Vitest and the real-browser acceptance pass.  This
module intentionally reads source files rather than minified Vite output.
"""

from pathlib import Path
import tempfile
import unittest

from webui.app import create_app

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "webui" / "src"
ALL_VUE = "\n".join(path.read_text(encoding="utf-8") for path in SRC.rglob("*.vue"))

class BuiltFrontendEntryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.app = create_app({
            "TESTING": True,
            "START_TASKS": False,
            "RESULT_DIR": str(root / "results"),
            "DB_PATH": str(root / "state" / "webui.db"),
        })
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp.cleanup()

    def test_homepage_uses_local_hashed_assets_only(self):
        response = self.client.get("/")
        html = response.get_data(as_text=True)
        self.assertEqual(response.status_code, 200)
        self.assertRegex(html, r'src="/static/assets/index-[^"]+\.js"')
        self.assertRegex(html, r'href="/static/assets/index-[^"]+\.css"')
        self.assertNotIn("cdn", html.lower())
        self.assertNotRegex(html.lower(), r'(?:src|href)="http://')

class VueBrowserContractTests(unittest.TestCase):

    def test_untrusted_content_is_not_rendered_with_v_html(self):
        self.assertNotIn("v-html", ALL_VUE)
        self.assertNotIn("innerHTML", ALL_VUE)

    def test_product_does_not_claim_automatic_application_or_contact(self):
        # 覆盖全部 Vue 源码（含已并入 DiscoveryView 的原筛选工作台区域）
        self.assertNotIn("自动投递", ALL_VUE)
        self.assertNotIn("联系招聘者", ALL_VUE)
        self.assertNotIn("录用概率", ALL_VUE)

if __name__ == "__main__":
    unittest.main()
