# 在 annaseed 目录执行：.\build.ps1
# 产物：dist\AnnaSeed.exe
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install -r requirements.txt pyinstaller --disable-pip-version-check
# 走 AnnaSeed.spec（跨平台；Windows 下产出单文件 dist\AnnaSeed.exe）。
# 不要改成 `pyinstaller app.py` —— 命令行方式会按参数重写 spec，把 macOS 的 BUNDLE 配置冲掉。
python -m PyInstaller --noconfirm --clean AnnaSeed.spec
Write-Host "`n构建完成：dist\AnnaSeed.exe"
Get-Item .\dist\AnnaSeed.exe | Select-Object FullName, Length, LastWriteTime | Format-List
