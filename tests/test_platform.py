# -*- coding: utf-8 -*-
"""Platform adaptation tests (macOS / Windows / Linux helpers), fully offline.

这些测试在任意平台都能跑：用 mock 切换 IS_MAC / IS_WINDOWS 并替换 subprocess，
不依赖真实 macOS 环境，也不会调用 launchctl / osascript。
"""
import os
import plistlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)

import app as appmod  # noqa: E402
import i18n  # noqa: E402
import webui  # noqa: E402


class DefaultDataDirTests(unittest.TestCase):
    def test_mac_uses_application_support(self):
        with mock.patch.object(appmod, "IS_MAC", True):
            p = appmod.default_data_dir()
        self.assertEqual(p, os.path.join(os.path.expanduser("~"), "Library", "Application Support", "AnnaSeed"))

    def test_windows_uses_localappdata(self):
        with mock.patch.object(appmod, "IS_MAC", False), \
                mock.patch.object(appmod, "IS_WINDOWS", True), \
                mock.patch.dict(os.environ, {"LOCALAPPDATA": os.path.join("C:\\Users\\x", "AppData", "Local")}):
            p = appmod.default_data_dir()
        self.assertEqual(p, os.path.join(os.path.join("C:\\Users\\x", "AppData", "Local"), "AnnaSeed"))

    def test_linux_uses_xdg(self):
        with mock.patch.object(appmod, "IS_MAC", False), \
                mock.patch.object(appmod, "IS_WINDOWS", False), \
                mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/home/x/.local/share"}):
            p = appmod.default_data_dir()
        self.assertEqual(p, os.path.join("/home/x/.local/share", "AnnaSeed"))


class AutostartTests(unittest.TestCase):
    def test_autostart_argv_ends_with_flag(self):
        argv = appmod.autostart_argv()
        self.assertEqual(argv[-1], "--autostart")
        self.assertGreaterEqual(len(argv), 2)

    def test_autostart_command_quotes_every_arg(self):
        cmd = appmod.autostart_command()
        self.assertTrue(cmd.startswith('"'))
        self.assertTrue(cmd.endswith('"--autostart"'))
        self.assertEqual(cmd.count('"') % 2, 0)

    def test_mac_plist_payload_is_valid_launch_agent(self):
        obj = plistlib.loads(appmod._mac_plist_bytes())
        self.assertEqual(obj["Label"], appmod.LAUNCH_AGENT_LABEL)
        self.assertEqual(obj["ProgramArguments"][-1], "--autostart")
        self.assertEqual(obj["ProgramArguments"][0], sys.executable)
        self.assertTrue(obj["RunAtLoad"])
        self.assertEqual(obj["LimitLoadToSessionType"], "Aqua")

    def test_mac_set_autostart_writes_and_removes_plist(self):
        with tempfile.TemporaryDirectory(prefix="annaseed_mac_test_") as tmp:
            plist = os.path.join(tmp, "Library", "LaunchAgents", appmod.LAUNCH_AGENT_LABEL + ".plist")
            with mock.patch.object(appmod, "IS_MAC", True), \
                    mock.patch.object(appmod, "IS_WINDOWS", False), \
                    mock.patch.object(appmod, "_mac_plist_path", return_value=plist):
                self.assertFalse(appmod.autostart_enabled())
                self.assertTrue(appmod.set_autostart(True))
                self.assertTrue(appmod.autostart_enabled())
                self.assertTrue(os.path.exists(plist))
                with open(plist, "rb") as f:
                    self.assertEqual(plistlib.loads(f.read())["Label"], appmod.LAUNCH_AGENT_LABEL)
                self.assertTrue(appmod.set_autostart(False))
                self.assertFalse(appmod.autostart_enabled())
                self.assertFalse(os.path.exists(plist))
                # 重复关闭不报错（幂等）
                self.assertTrue(appmod.set_autostart(False))

    def test_mac_autostart_path_is_under_launch_agents(self):
        with mock.patch.object(appmod, "IS_MAC", True):
            p = appmod._mac_plist_path()
        self.assertEqual(p, os.path.join(os.path.expanduser("~"), "Library", "LaunchAgents",
                                         appmod.LAUNCH_AGENT_LABEL + ".plist"))


@unittest.skipUnless(hasattr(os, "getuid"), "POSIX only (flock)")
class FileLockTests(unittest.TestCase):
    def _release(self):
        if appmod._lock_fd is not None:
            try:
                os.close(appmod._lock_fd)
            except OSError:
                pass
            appmod._lock_fd = None

    def tearDown(self):
        self._release()

    def test_second_acquire_fails_until_released(self):
        with tempfile.TemporaryDirectory(prefix="annaseed_lock_test_") as tmp:
            self.assertTrue(appmod._acquire_file_lock(tmp))
            self.assertTrue(os.path.exists(os.path.join(tmp, "annaseed.lock")))
            self.assertFalse(appmod._acquire_file_lock(tmp))
            self._release()
            self.assertTrue(appmod._acquire_file_lock(tmp))

    def test_acquire_single_instance_dispatches_to_file_lock(self):
        with tempfile.TemporaryDirectory(prefix="annaseed_lock_test_") as tmp:
            with mock.patch.object(appmod, "IS_WINDOWS", False):
                self.assertTrue(appmod.acquire_single_instance(tmp))
            self._release()


class PickDirectoryMacTests(unittest.TestCase):
    def test_uses_osascript_and_escapes_quotes(self):
        calls = []

        def fake_run(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="/Users/x/My Torrents/\n", stderr="")

        with mock.patch.object(webui.i18n, "t", return_value='Choose "save" dir'), \
                mock.patch.object(webui.subprocess, "run", side_effect=fake_run):
            p = webui._pick_directory_mac("", "en")

        self.assertEqual(p, os.path.normpath("/Users/x/My Torrents"))
        self.assertEqual(calls[0][0], "osascript")
        self.assertEqual(calls[0][1], "-e")
        script = calls[0][2]
        self.assertIn("choose folder", script)
        self.assertIn("POSIX path of", script)
        self.assertIn('\\"save\\"', script)   # 标题里的引号被转义，不会破坏 AppleScript 字符串

    def test_cancel_returns_empty(self):
        with mock.patch.object(webui.i18n, "t", return_value="x"), \
                mock.patch.object(webui.subprocess, "run",
                                  return_value=subprocess.CompletedProcess(["osascript"], 1, stdout="", stderr="User canceled")):
            self.assertEqual(webui._pick_directory_mac("", "zh"), "")

    def test_pick_directory_dispatches_on_mac(self):
        with mock.patch.object(webui.sys, "platform", "darwin"), \
                mock.patch.object(webui, "_pick_directory_mac", return_value="/tmp/chosen") as m:
            self.assertEqual(webui.pick_directory("", "zh"), "/tmp/chosen")
        m.assert_called_once()


class SystemLangMacTests(unittest.TestCase):
    def test_detects_from_apple_locale(self):
        def fake_run(cmd, **kw):
            key = cmd[-1]
            if key == "AppleLocale":
                return subprocess.CompletedProcess(cmd, 0, stdout="ru_RU\n", stderr="")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch("subprocess.run", side_effect=fake_run):
            self.assertEqual(i18n._detect_mac_lang(), "ru")

    def test_detects_from_apple_languages_array(self):
        def fake_run(cmd, **kw):
            key = cmd[-1]
            if key == "AppleLanguages":
                return subprocess.CompletedProcess(
                    cmd, 0, stdout='(\n    "zh-Hans-CN",\n    "en-US"\n)\n', stderr="")
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch("subprocess.run", side_effect=fake_run):
            self.assertEqual(i18n._detect_mac_lang(), "zh")

    def test_defaults_missing_falls_through(self):
        with mock.patch("subprocess.run", side_effect=FileNotFoundError("defaults")):
            self.assertIsNone(i18n._detect_mac_lang())


class CliHelpTests(unittest.TestCase):
    def test_data_dir_help_renders_on_every_platform(self):
        for lang in ("zh", "en", "ru"):
            for mac in (True, False):
                with mock.patch.object(appmod, "IS_MAC", mac):
                    s = i18n.t(lang, "cli.data_dir", path=appmod.default_data_dir())
                self.assertNotIn("{path}", s)
                self.assertIn("AnnaSeed", s)


if __name__ == "__main__":
    unittest.main()
