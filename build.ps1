# 在 annaseed 目录执行：.\build.ps1
# 产物：dist\AnnaSeed.exe
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
python -m pip install -r requirements.txt pyinstaller --disable-pip-version-check
python -m PyInstaller --noconfirm --clean --onefile --console --name AnnaSeed `
  --hidden-import libtorrent --hidden-import pystray._win32 `
  --add-data "data;data" app.py
Write-Host "`n构建完成：dist\AnnaSeed.exe"
Get-Item .\dist\AnnaSeed.exe | Select-Object FullName, Length, LastWriteTime | Format-List
