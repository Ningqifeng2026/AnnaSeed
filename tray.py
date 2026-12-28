"""tray.py — 系统托盘（pystray + Pillow；缺库时静默跳过）。

菜单与日志文案通过 i18n.app_tr(app, key, ...) 取当前语言。

平台差异：
- Windows / Linux：pystray 用 run_detached() 在后台线程跑托盘事件循环（start_tray）。
- macOS：pystray 的 NSStatusItem 必须在主线程 run()，run_detached() 会抛 NotImplementedError；
  所以用 run_tray_main() 在主线程阻塞运行（app.py 里把 tick 循环放到后台线程）。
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


def _build_icon(app, url):
    """创建 pystray.Icon 对象（不启动事件循环）。缺库 / 失败时返回 None。"""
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
        return pystray.Icon(
            "AnnaSeed", image, tr("tray.title"),
            menu=pystray.Menu(
                pystray.MenuItem(tr("tray.open"), on_open, default=True),
                pystray.MenuItem(tr("tray.quit"), on_quit),
            ),
        )
    except Exception as e:  # noqa: BLE001
        app.log(tr("tray.failed", err=e))
        return None


def _verify_visible(app, icon):
    """3 秒后回读一次图标可见性并写日志（pystray 在 Windows 上可能静默失败）。"""
    def _verify():
        time.sleep(3.0)
        try:
            visible = False
            try:
                visible = bool(icon.visible)
            except Exception:  # noqa: BLE001
                visible = False
            app.log(i18n.app_tr(app, "tray.visible") if visible
                    else i18n.app_tr(app, "tray.not_visible"))
        except Exception:  # noqa: BLE001
            pass

    threading.Thread(target=_verify, daemon=True, name="annaseed-tray-check").start()


def start_tray(app, url):
    """Windows / Linux：run_detached() 后台线程启动托盘；成功返回 icon 对象，否则 None。"""
    icon = _build_icon(app, url)
    if icon is None:
        return None
    try:
        icon.run_detached()
        app.tray_icon = icon
        _verify_visible(app, icon)
        return icon
    except Exception as e:  # noqa: BLE001
        app.log(i18n.app_tr(app, "tray.failed", err=e))
        return None


def run_tray_main(app, url):
    """macOS：在主线程阻塞运行托盘事件循环（NSStatusItem 必须主线程）。

    阻塞直到托盘被停止：菜单「退出」、或 /api/quit 置位 stop_event 后由看门线程调用 icon.stop()。
    返回 True 表示托盘事件循环跑过（已正常退出）；False 表示托盘不可用，
    调用方需要自己等 stop_event（主线程空转等待即可）。
    """
    icon = _build_icon(app, url)
    if icon is None:
        return False
    app.tray_icon = icon

    def _setup(ic):
        # pystray 在独立线程里调用 setup：这里起一个看门线程，等 stop_event 后停掉托盘主循环
        def _watch():
            app.stop_event.wait()
            stop_tray(icon)

        threading.Thread(target=_watch, daemon=True, name="annaseed-tray-watch").start()
        _verify_visible(app, icon)

    try:
        icon.run(setup=_setup)
        return True
    except Exception as e:  # noqa: BLE001
        app.log(i18n.app_tr(app, "tray.failed", err=e))
        app.tray_icon = None
        return False


def stop_tray(icon):
    if icon is None:
        return
    try:
        icon.stop()
    except Exception:  # noqa: BLE001
        pass
