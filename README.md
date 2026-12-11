# ZJsonTool

一个 Windows 本地 JSON 工具：格式化、Key 排序、数组排序、压缩、树形预览与节点操作。所有处理在本地完成，不联网。

- 版本：v1.0.0
- 作者：ZJ（909060453@qq.com）

## 功能

- **格式化**：按 2 / 4 空格缩进美化 JSON。
- **Key 排序**：递归排列每个对象的 key，字母 a→z 在前、数字 0→9 在后（自然排序，不区分大小写）。
- **数组排序**：对对象数组按指定字段排序，支持 `user.id` 这类嵌套路径，可选升降序、同时排 Key。
- **压缩**：移除空白与换行。
- **树形预览**：节点折叠/展开、全部展开/折叠、key/value 搜索与定位；右键节点可复制键名、键值、路径、节点内容、键名键值、MAP 式内容、同路径键值、带格式内容。
- **查找**：编辑区文本查找高亮、上/下一个定位。
- **文件菜单**：打开文件、载入示例、保存 JSON。
- **关于**：弹窗显示版本、作者与邮箱。

处理结果直接写回编辑区，不保留原始内容；树形预览与编辑区内容实时同步。

## 下载

从 [Releases](../../releases) 下载，双击运行，**无需安装 Python**。提供两个版本：

| 版本 | 文件名 | 用途 |
|------|--------|------|
| 正式版 | `ZJsonTool.exe` | 日常使用，不写任何日志 |
| 调试版 | `ZJsonTool-debug.exe` | 界面异常（如白屏）时排查用，会在 exe 同目录生成 `ZJsonTool-debug.log` |

两个版本功能完全一致，唯一区别是调试版会记录启动与渲染过程到日志文件。正常情况下请用正式版；遇到白屏等界面问题时改用调试版，把生成的日志发给作者即可定位。

## 运行环境依赖（必读）

- **操作系统**：Windows 10 / Windows 11（x64）。
- **Microsoft Edge WebView2 Runtime（必需，需 105 或更高）**：程序用它渲染界面。
  - 绝大多数 Windows 10/11 已随系统或 Edge 浏览器自带，但**版本过旧会导致白屏**，请按下方步骤确认并更新到最新版。
  - 若打开后**白屏/无界面**，多半是 WebView2 Runtime 缺失、损坏或版本过旧，参见「更新 WebView2 Runtime」。
- **无需联网**：所有 JSON 处理均在本地完成。
- **无需管理员权限**：双击即可运行。

### 更新 WebView2 Runtime

程序要求 **WebView2 Runtime 105 或更高**，建议直接装最新版。

1. **查看当前版本**：打开「设置 → 应用 → 已安装的应用」，找到 **Microsoft Edge WebView2 Runtime**，右侧显示版本号；或直接看目录 `C:\Program Files (x86)\Microsoft\EdgeWebView\Application\`，里面的文件夹名就是版本号。若低于 105，需更新。
2. **下载安装**：到微软官网下载 **WebView2 Runtime（Evergreen Standalone，x64）**，双击安装：
   https://developer.microsoft.com/microsoft-edge/webview2/
   - 离线云桌面无法联网时，在有网络的机器下载安装包，拷贝到目标机器再安装。
3. **安装提示"已为系统安装"但版本仍过低**：说明旧运行时没被替换。到「设置 → 应用 → 已安装的应用」卸载 **Microsoft Edge WebView2 Runtime**，重启后再运行安装包。
4. 也可通过 **Windows 更新 → 可选更新** 获取微软推送的 WebView2 Runtime 更新。

安装完成后重新运行程序即可。

### 白屏排查步骤

1. 改用 `ZJsonTool-debug.exe` 运行。
2. 查看 exe 同目录的 `ZJsonTool-debug.log`：
   - 若出现 `WebView2 初始化失败: ... ICoreWebView2Environment10 ...` 或 `E_NOINTERFACE ... 0x80004002`，说明运行时版本过旧，按上面「更新 WebView2 Runtime」升级。
   - 若卡在 `load_html` 或 `导航完成` 之前，把整份日志发给作者。
3. 日志只会写在 exe 所在目录，不上传、不包含 JSON 内容。

## 从源码构建

依赖（Python 3）：

```bash
pip install pywebview pyinstaller
```

构建脚本会把 `web/index.html` 注入 `app.py` 的 `EMBEDDED_HTML` 常量（避免运行时读取临时目录文件），再用 PyInstaller 打包，并把生成的 exe 复制到上级目录：

```bash
python build.py release   # 正式版 -> ZJsonTool.exe
python build.py debug     # 调试版 -> ZJsonTool-debug.exe
```

产物在 `dist/`，并分别复制到上级目录。正式版不改动本机 pywebview 源码；调试版会临时注入加载链路日志探针（打包后自动还原），用于排查白屏。两版都要求 WebView2 Runtime 105+。

> 图标 `app.ico` 为蓝底圆角 + `{Z}` 字样，由 Pillow 生成，已随源码提供，无需重新生成。

## 目录结构

```
JsonTool/
├── app.py          # 后端 API + 内嵌页面（PyInstaller 入口）
├── build.py        # 注入 HTML + 打包脚本
├── app.ico         # 应用图标
├── web/
│   └── index.html  # 前端界面（UI / 树形预览 / 查找 / 右键菜单）
└── README.md
```
