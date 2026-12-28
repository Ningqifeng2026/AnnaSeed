#!/usr/bin/env bash
# 在 macOS 上执行：bash build_mac.sh
# 产物：dist/AnnaSeed.app（菜单栏小工具，无 Dock 图标）和 dist/AnnaSeed-macOS-<arch>.zip
#
# 注意：PyInstaller 不能交叉编译，macOS 包必须在 Mac 上构建；
#      Apple Silicon（arm64）和 Intel（x86_64）各打各的，产物不能通用。
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-python3}"
ARCH="$(uname -m)"                       # arm64 / x86_64
echo "== Python: $($PY --version)  架构: $ARCH"

$PY -m pip install --upgrade pip --disable-pip-version-check
$PY -m pip install -r requirements.txt pyinstaller --disable-pip-version-check

$PY -m PyInstaller --noconfirm --clean AnnaSeed.spec

APP="dist/AnnaSeed.app"
if [ ! -d "$APP" ]; then
  echo "构建失败：没找到 $APP" >&2
  exit 1
fi

# 未签名 / 未公证的 app 首次打开会被 Gatekeeper 拦：
# 去掉隔离属性 + ad-hoc 签名（本机自用够了；要公开分发需 Apple Developer 签名 + 公证）
xattr -cr "$APP" 2>/dev/null || true
codesign --force --deep --sign - "$APP" 2>/dev/null || echo "（ad-hoc 签名跳过：系统没有 codesign）"

ZIP="dist/AnnaSeed-macOS-${ARCH}.zip"
ditto -c -k --keepParent "$APP" "$ZIP"

echo ""
echo "构建完成：$APP"
echo "压缩包：$ZIP"
echo "首次打开：右键 AnnaSeed.app → 打开；或在终端执行 xattr -cr /Applications/AnnaSeed.app"
