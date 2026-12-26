"""tray.py — 系统托盘（pystray + Pillow；缺库时静默跳过）。

菜单与日志文案通过 i18n.app_tr(app, key, ...) 取当前语言。
"""
from __future__ import annotations

import threading
import time
import webbrowser

import i18n


def _make_icon_image():
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((2, 2, 62, 62), fill=(37, 99, 235, 255))
    # 一个白色 “A”
    d.line([(17, 50), (32, 13)], fill=(255, 255, 255, 255), width=7)
    d.line([(32, 13), (47, 50)], fill=(255, 255, 255, 255), width=7)
    d.line([(24, 38), (40, 38)], fill=(255, 255, 255, 255), width=6)
    return img


def start_tray(app, url):
    """尝试启动托盘图标；成功返回 icon 对象（挂到 app.tray_icon），否则返回 None。"""
    def tr(key, **kw):
        return i18n.app_tr(app, key, **kw)

    try:
        import pystray
    except Exception as e:  # noqa: BLE001
        app.log(tr("tray.unavailable", err=e))
        return None

    def on_open(icon, item):
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass

    def on_quit(icon, item):
        app.stop_event.set()
        try:
            icon.stop()
        except Exception:  # noqa: BLE001
            pass

    try:
        image = _make_icon_image()
        icon = pystray.Icon(
            "AnnaSeed", image, tr("tray.title"),
            menu=pystray.Menu(
                pystray.MenuItem(tr("tray.open"), on_open, default=True),
                pystray.MenuItem(tr("tray.quit"), on_quit),
            ),
        )
        icon.run_detached()
        app.tray_icon = icon

        def _verify():
            time.sleep(3.0)
            try:
                app.log(tr("tray.visible") if icon.visible else tr("tray.not_visible"))
            except Exception:  # noqa: BLE001
                pass

        threading.Thread(target=_verify, daemon=True, name="annaseed-tray-check").start()
        return icon
    except Exception as e:  # noqa: BLE001
        app.log(tr("tray.failed", err=e))
        return None


def stop_tray(icon):
    if icon is None:
        return
    try:
        icon.stop()
    except Exception:  # noqa: BLE001
        pass
