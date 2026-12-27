# 社区教程 / Community tutorials / Руководства сообщества

本目录收录由社区成员制作的 AnnaSeed 使用教程，由项目维护者收集发布。**版权归各原作者所有**；如原作者希望修改、补充署名或下架，请开 issue 或联系仓库维护者，我们会尽快处理。

## AnnaSeed.exe 使用教程（作者：Echo）

| 项目 | 说明 |
|---|---|
| 文件 | [`annaseed-guide-echo.pdf`](annaseed-guide-echo.pdf) |
| 大小 / 页数 | 约 1.6 MB / 5 页（中文，图文） |
| 作者 | Echo（来自 PDF 元数据 `author` 字段） |
| 制作时间 | 2026-12-27（PDF 元数据 `creationDate`） |
| 制作工具 | WPS 文字（PDF 元数据 `creator`） |
| SHA-256 | `59b5b2dd9de5138d044aff2fbecbcc6128eeba53653d3e055cd9c0f2662b7704` |

**内容概要**

- 第 1 页（文字）：`AnnaSeed.exe` 不需要下载 qBittorrent 和 PeerBanHelper（PBH）；到 Releases 下载 exe 直接运行（或源码目录 `pip install -r requirements.txt` 后 `python app.py`）；浏览器自动打开本地控制台（只监听 127.0.0.1，随机端口）；首次运行先读「开始之前，请先看这 4 件事」并点同意；设置里选好保存位置、空间预算、选种方案、选种范围、上传/下载限速、并发下载数、监听端口 → 保存设置；选种点「生成推荐列表」→ 看列表（默认全选）→ 可取消勾选 → 点「开始做种选中项」；「我的任务」里看状态（排队中 / 获取元数据 / 下载中 / 做种中 / 已放弃）；关闭方式（右上角「退出程序」或托盘右键「退出 AnnaSeed」会先保存断点再停引擎；直接关黑色控制台窗口也能退出，但最多丢最近 60 秒断点）。
- 第 2 页（文字 + 截图）：GitHub Releases 地址与 v0.4.0 直链；① 新建文件夹下载 AnnaSeed；② 右键以管理员身份打开；③ 新建一个文件夹用于下载种子及内容（示例命名 "Annabit"）；④ 打开软件后在设置里选好保存位置、空间预算、选种方案、选种范围、上传/下载限速、并发下载数、监听端口 → 保存设置。
- 第 3–5 页（截图）：操作界面截图；第 5 页文字「开始下载种子链接内容，下载完成会自动做种，期间电脑不要休眠关机」。

**查看方式**

- GitHub Pages 主页「社区教程」区块：<https://ningqifeng2026.github.io/AnnaSeed/tutorials/annaseed-guide-echo.pdf>
- GitHub 仓库内：<https://github.com/Ningqifeng2026/AnnaSeed/blob/main/docs/tutorials/annaseed-guide-echo.pdf>

> 说明：教程中的界面以 v0.4.0 为准，后续版本界面可能略有变化；教程为社区成员个人制作，不代表项目官方文档（官方文档见 [README.md](../../README.md) / [README.en.md](../../README.en.md) / [README.ru.md](../../README.ru.md)）。发布前请作者自查截图中是否含本机路径、用户名等个人信息。

## 投稿

欢迎把自己的使用教程（PDF / Markdown / 截图 / 视频链接）通过 issue 或 PR 提交到本目录，会注明作者与来源。

---

## English

Community-made AnnaSeed tutorials, collected and published by the maintainers. **Copyright belongs to each author** — open an issue if you want a tutorial edited, credited differently or removed.

- `annaseed-guide-echo.pdf` — 5-page Chinese illustrated guide by **Echo** (2026-12-27, WPS): no qBittorrent/PBH needed, download links (Releases + v0.4.0 direct), create folders, run as administrator, first-run notice, save path / budget / strategy / scope / limits / concurrency / port, generate recommendations, start seeding, task states, how to quit, and "don't let the PC sleep while seeding".
- View: <https://ningqifeng2026.github.io/AnnaSeed/tutorials/annaseed-guide-echo.pdf>
- Want to contribute yours? Open an issue or PR — credit will be given.

## Русский

Руководства пользователей AnnaSeed, собранные мейнтейнерами. **Авторские права принадлежат авторам** — напишите issue, если нужно изменить, указать автора иначе или удалить материал.

- `annaseed-guide-echo.pdf` — иллюстрированное руководство на китайском (5 страниц), автор **Echo** (2026-12-27): qBittorrent и PBH не нужны, ссылки на скачивание (Releases и прямая на v0.4.0), создание папок, запуск от администратора, первое уведомление, путь сохранения / бюджет / стратегия / область / лимиты / одновременность / порт, рекомендации, запуск раздачи, состояния задач, выход, «не давайте ПК засыпать во время раздачи».
- Просмотр: <https://ningqifeng2026.github.io/AnnaSeed/tutorials/annaseed-guide-echo.pdf>
