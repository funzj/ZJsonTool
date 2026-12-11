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

可直接从 [Releases](../../releases) 下载 `ZJsonTool.exe`，双击运行，无需安装 Python。

## 从源码构建

依赖（Python 3）：

```bash
pip install pywebview pyinstaller
```

构建脚本会把 `web/index.html` 注入 `app.py` 的 `EMBEDDED_HTML` 常量（避免运行时读取临时目录文件），再用 PyInstaller 打包，并把生成的 exe 复制到上级目录：

```bash
python build.py
```

产物：`dist/ZJsonTool.exe`，同时覆盖到上级目录的 `ZJsonTool.exe`。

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
