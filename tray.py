"""tray.py — 系统托盘（pystray + Pillow；缺库时静默跳过）。"""
from __future__ import annotations

import threading
import time
import webbrowser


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
    try:
        import pystray
    except Exception as e:  # noqa: BLE001
        app.log("托盘不可用（未安装 pystray / Pillow）：%s" % e)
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
            "AnnaSeed", image, "AnnaSeed · 半自动做种壳",
            menu=pystray.Menu(
                pystray.MenuItem("打开控制台", on_open, default=True),
                pystray.MenuItem("退出 AnnaSeed", on_quit),
            ),
        )
        icon.run_detached()
        app.tray_icon = icon

        def _verify():
            time.sleep(3.0)
            try:
                app.log("系统托盘：%s" % ("图标已显示（左键打开控制台，右键菜单）" if icon.visible
                                          else "图标未显示（系统托盘可能已收起，可在右下角查看）"))
            except Exception:  # noqa: BLE001
                pass

        threading.Thread(target=_verify, daemon=True, name="annaseed-tray-check").start()
        return icon
    except Exception as e:  # noqa: BLE001
        app.log("托盘启动失败：%s" % e)
        return None


def stop_tray(icon):
    if icon is None:
        return
    try:
        icon.stop()
    except Exception:  # noqa: BLE001
        pass
