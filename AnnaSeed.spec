# -*- mode: python ; coding: utf-8 -*-
# 同一份 spec 同时用于 Windows（AnnaSeed.exe）和 macOS（AnnaSeed.app）。
# 注意：不要再用 `pyinstaller app.py` 这种命令行方式打包 —— 它会按命令行参数重写本文件。
# Windows 打包：.\build.ps1（走本 spec）；macOS 打包：bash build_mac.sh（走本 spec）。
import re
import sys

is_mac = sys.platform == 'darwin'
is_win = sys.platform == 'win32'

# 版本号直接读 app.py 的 VERSION，写进 .app 的 Info.plist（否则 Finder 显示 0.0.0）
_ver = re.search(r'^VERSION\s*=\s*"([^"]+)"', open('app.py', encoding='utf-8').read(), re.M)
VERSION = _ver.group(1) if _ver else '0.0.0'

if is_mac:
    hidden = ['libtorrent', 'pystray._darwin', 'AppKit', 'Foundation', 'PyObjCTools']
elif is_win:
    hidden = ['libtorrent', 'pystray._win32']
else:
    hidden = ['libtorrent', 'pystray._xorg']

a = Analysis(
    ['app.py'],
    pathex=[],
    binaries=[],
    datas=[('data', 'data')],
    hiddenimports=hidden,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name='AnnaSeed',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=not is_mac,          # macOS 上不用 UPX（对签名/公证不友好）
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

if is_mac:
    app = BUNDLE(
        exe,
        name='AnnaSeed.app',
        icon=None,
        bundle_identifier='com.annaseed.app',
        info_plist={
            # 菜单栏小工具：不出现在 Dock
            'LSUIElement': True,
            'CFBundleName': 'AnnaSeed',
            'CFBundleDisplayName': 'AnnaSeed',
            'CFBundleShortVersionString': VERSION,
            'CFBundleVersion': VERSION,
            'NSHighResolutionCapable': True,
            'NSHumanReadableCopyright': "AnnaSeed - Anna's Archive seeding helper",
        },
    )
