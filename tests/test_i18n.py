# -*- coding: utf-8 -*-
"""Localization tests: zh / en / ru completeness, language switching, rendered UI."""
import json
import os
import re
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import i18n  # noqa: E402
import selector  # noqa: E402
import webui  # noqa: E402

CJK = re.compile(r"[\u4e00-\u9fff]")


class TableTests(unittest.TestCase):
    def test_tables_complete_and_placeholders_match(self):
        self.assertEqual(i18n.validate(), [])
        self.assertEqual(set(i18n.MESSAGES), {"zh", "en", "ru"})
        self.assertGreater(len(i18n.MESSAGES["zh"]), 200)

    def test_no_cjk_left_in_en_and_ru(self):
        for lang in ("en", "ru"):
            for key, value in i18n.MESSAGES[lang].items():
                self.assertIsNone(CJK.search(value), "%s still contains Chinese: %s" % (lang, key))

    def test_unknown_lang_falls_back(self):
        self.assertEqual(i18n.t("xx", "app.log.exited"), i18n.MESSAGES["zh"]["app.log.exited"])
        self.assertEqual(i18n.t("en", "no.such.key"), "no.such.key")

    def test_language_aliases(self):
        self.assertEqual(i18n.normalize_lang("zh-CN"), "zh")
        self.assertEqual(i18n.normalize_lang("EN_us"), "en")
        self.assertEqual(i18n.normalize_lang("ru-RU"), "ru")
        self.assertEqual(i18n.normalize_lang("auto"), "auto")
        self.assertIsNone(i18n.normalize_lang("klingon"))

    def test_env_override(self):
        with mock.patch.dict(os.environ, {"ANNASEED_LANG": "ru"}):
            self.assertEqual(i18n.resolve_lang("auto"), "ru")
        with mock.patch.dict(os.environ, {"ANNASEED_LANG": "en"}):
            self.assertEqual(i18n.resolve_lang("auto"), "en")
        self.assertEqual(i18n.resolve_lang("zh"), "zh")
        self.assertEqual(i18n.resolve_lang("ru"), "ru")

    def test_state_labels(self):
        self.assertEqual(i18n.state_label("seeding", "zh"), "做种中")
        self.assertEqual(i18n.state_label("seeding", "en"), "Seeding")
        self.assertEqual(i18n.state_label("seeding", "ru"), "Раздача")
        self.assertEqual(i18n.state_label("weird", "en"), "weird")


class DataViewTests(unittest.TestCase):
    def test_baseline_warning_is_localized(self):
        meta = {"source": "内置基线", "fetched_at": "内置基线",
                "warning_key": "data.warn.baseline", "warning_args": {"n": 25520}}
        zh = i18n.data_view("zh", meta)
        en = i18n.data_view("en", meta)
        ru = i18n.data_view("ru", meta)
        self.assertEqual(zh["source"], "内置基线")
        self.assertEqual(en["source"], "Bundled baseline")
        self.assertEqual(ru["source"], "Встроенная база")
        self.assertIn("25520", en["warning"])
        self.assertIsNone(CJK.search(en["warning"]))
        self.assertIsNone(CJK.search(ru["warning"]))

    def test_refresh_failed_warning_localized(self):
        meta = {"source": "内置基线", "warning_key": "data.warn.refresh_failed",
                "warning_args": {"source": "内置基线", "n": 7}}
        en = i18n.data_view("en", meta)
        self.assertIn("Bundled baseline", en["warning"])
        self.assertIn("7", en["warning"])

    def test_selector_labels(self):
        self.assertEqual(selector.strategy_labels("en")["danger-first"],
                         i18n.MESSAGES["en"]["strategy.danger-first"])
        self.assertEqual(selector.scope_labels("ru")["critical"],
                         i18n.MESSAGES["ru"]["scope.critical"])
        self.assertEqual(selector.danger_labels("en")["critical"], "Endangered")
        # legacy zh maps stay intact
        self.assertEqual(selector.DANGER_ZH["dead"], "死种")


class AppLanguageTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="annaseed_i18n_test_")
        self.addCleanup(self.tmp.cleanup)
        # 固定初始语言为 zh：否则在英文系统（如 macOS runner）上初始语言就是 en，
        # 「切到 en」不会触发 lang_changed，测试会随宿主语言失败。
        env = mock.patch.dict(os.environ, {"ANNASEED_LANG": "zh"})
        env.start()
        self.addCleanup(env.stop)
        self.network = mock.patch.object(selector, "_fetch_url", side_effect=OSError("simulated offline"))
        self.network.start()
        self.addCleanup(self.network.stop)
        from app import App
        self.app = App(data_dir=self.tmp.name, listen_port=0)
        self.addCleanup(self.app.shutdown)

    def test_snapshot_labels_follow_language(self):
        res = self.app.update_settings({"lang": "en"})
        self.assertTrue(res["ok"])
        self.assertTrue(res.get("lang_changed"))
        snap = self.app.snapshot()
        self.assertEqual(snap["lang"], "en")
        self.assertEqual(snap["lang_setting"], "en")
        self.assertEqual(snap["strategies"]["danger-first"], i18n.MESSAGES["en"]["strategy.danger-first"])
        self.assertEqual(snap["scopes"]["critical"], i18n.MESSAGES["en"]["scope.critical"])
        self.assertEqual(snap["danger_zh"]["critical"], "Endangered")
        self.assertEqual(snap["data"]["source"], "Bundled baseline")
        self.assertIsNone(CJK.search(snap["data"]["warning"]))

        res = self.app.update_settings({"lang": "ru"})
        self.assertTrue(res.get("lang_changed"))
        snap = self.app.snapshot()
        self.assertEqual(snap["lang"], "ru")
        self.assertEqual(snap["danger_zh"]["dead"], "Мёртвый")
        self.assertEqual(snap["data"]["source"], "Встроенная база")

        res = self.app.update_settings({"lang": "zh"})
        self.assertTrue(res.get("lang_changed"))
        snap = self.app.snapshot()
        self.assertEqual(snap["lang"], "zh")
        self.assertEqual(snap["data"]["source"], "内置基线")
        self.assertEqual(snap["strategies"]["danger-first"], selector.STRATEGIES["danger-first"])

    def test_invalid_language_setting_becomes_auto(self):
        res = self.app.update_settings({"lang": "klingon"})
        self.assertTrue(res["ok"])
        self.assertEqual(self.app.settings["lang"], "auto")
        self.assertIn(self.app.lang, i18n.LANGS)

    def test_engine_language_is_updated(self):
        self.app.update_settings({"lang": "ru"})
        self.assertEqual(self.app.engine.lang, "ru")
        self.assertEqual(self.app.data.lang, "ru")


class RenderedUiTests(unittest.TestCase):
    def _parse(self, html):
        m = re.search(r"const I18N = (\{.*?\});\nconst LANG", html, re.S)
        self.assertIsNotNone(m, "I18N table not injected")
        return json.loads(m.group(1))

    def test_rendered_pages_have_no_placeholders_and_are_localized(self):
        for lang in i18n.LANGS:
            html = webui.render_html(lang)
            self.assertNotIn("{{", html, lang)
            self.assertNotIn("__I18N_JSON__", html)
            self.assertIn('<html lang="%s"' % webui._HTML_LANG[lang], html)
            title = re.search(r"<title>(.*?)</title>", html, re.S).group(1)
            self.assertEqual(title, i18n.MESSAGES[lang]["ui.title"])
            data = self._parse(html)
            self.assertEqual(data["ui.title"], i18n.MESSAGES[lang]["ui.title"])
            self.assertIn('const LANG = "%s"' % lang, html)
            if lang != "zh":
                stripped = html.replace('<option value="zh">简体中文</option>', "")
                self.assertIsNone(CJK.search(stripped), "Chinese left in %s page" % lang)

    def test_template_placeholders_all_exist(self):
        keys = set(re.findall(r"\{\{([a-zA-Z0-9_.]+)\}\}", webui.UI_HTML))
        self.assertGreater(len(keys), 60)
        for lang in i18n.LANGS:
            for key in keys:
                self.assertIn(key, i18n.MESSAGES[lang], "%s missing %s" % (lang, key))

    def test_js_keys_exist(self):
        keys = set(re.findall(r"""\bT\(\s*['"]([a-zA-Z0-9_.]+)['"]""", webui.UI_HTML))
        self.assertGreater(len(keys), 40)
        for lang in i18n.LANGS:
            for key in keys:
                self.assertIn(key, i18n.MESSAGES[lang], "%s missing %s" % (lang, key))


if __name__ == "__main__":
    unittest.main()
