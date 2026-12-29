# ZJsonTool

一个 Windows 本地工具：JSON 处理（格式化、Key 排序、数组排序、压缩、树形预览与节点操作）与加解密（摘要、对称、非对称）。所有处理在本地完成，不联网。

- 版本：v1.12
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

顶部通过 **JSON / 加密** 菜单切换功能模块。

### 加密模块

- **摘要**：MD5、SM3；支持文本 / Hex / Base64 输入，Hex / Base64 / 文本输出。
- **对称加密**：AES、SM4、DES、3DES，以及 **Jasypt PBE**（v1.11 新增，用于解析 Spring 配置加密）。
  - 前四种：CBC / ECB 模式，PKCS#7 填充，可随机生成密钥与 IV（DES 密钥 8 字节、3DES 16/24 字节、IV 8 字节）。密钥与 IV 支持 Hex / 文本 / Base64 三种格式（右侧下拉选择），密文输入同样支持文本 / Hex / Base64。密钥长度默认严格校验（DES 8、3DES 16/24、AES 16/24/32、SM4 16 字节）；若遇到 Java `DESedeKeySpec` 那种传入超长密钥（如 32 字节）但实际只取前 24 字节的情况，把密钥旁的下拉切到「超长取前N位」即可，工具会自动截取到该算法的最大合法长度。
  - **Jasypt PBE**（v1.11 新增）：选中算法下拉的「Jasypt PBE」即可，参数区自动切换为口令 + 迭代次数（默认 1000）。算法为 `PBEWITHHMACSHA512ANDAES_256`：PBKDF2-HMAC-SHA512 派生密钥 + AES-256-CBC，随机盐与 IV，密文结构为 `base64(16字节salt + 16字节IV + 密文)`，与 jasypt-spring-boot-starter 默认参数一致。解密时会自动识别并剥掉输入外层的 `ENC(...)`。
- **非对称加密**：
  - RSA：生成 1024/2048 位密钥对，公钥加密 / 私钥解密、私钥签名 / 公钥验签（PKCS#1 v1.5，SHA-256）。操作下拉另含**私钥加密 / 公钥解密**两项（v1.11 新增），用于兼容 Druid ConfigTools、MyBatis-Plus 多数据源（dynamic-datasource）的 CryptoUtils 这类"私钥加密、公钥解密"反用 RSA 的 Java 配置加密：解密用公钥、加密用私钥，密钥填 PEM 或 Base64 DER 均可（自动识别），密文 Base64，输入外层的 `ENC(...)` 会自动剥掉。
  - SM2：生成密钥对，公钥加密 / 私钥解密、私钥签名 / 公钥验签（SM3 with SM2）。
- **项目预设**：不同项目常用不同算法与密钥，可把当前算法、模式、密钥 / IV 等参数存成一个项目预设，之后在下拉框选中并点「应用」即可一键回填并自动跳到对应页签。预设保存在 exe 同目录的 `ZJsonTool-config.json`，拷贝该文件即可在离线机器间迁移。注意：预设只保存算法参数，不保存输入与输出文本。

JSON 模块的处理结果直接写回编辑区，不保留原始内容；树形预览与编辑区内容实时同步。

## 版本说明

### v1.12

- 支持 JSON 多标签
- 优化了一些小细节

### v1.11

- **算法支持**：对称加密新增 Jasypt（支持多种 PBE 方案）；RSA 新增私钥加密、公钥解密操作。
- **Java 配置兼容**：兼容三类常见的 Java 配置的加解密——Druid 的 ConfigTools、MyBatis-Plus 多数据源（dynamic-datasource）的 CryptoUtils、Jasypt。
- **项目预设**：新增重命名与项目信息备注，以便管理多个项目、多个模块各自不同的加密方式。

### v1.10

在 v1.0.0 的 JSON 处理能力之上，新增「加密」模块并扩展到多个常用算法，把工具从单一 JSON 处理器升级为可切换的本地工具集。

- **新增加密工作区**：顶部菜单新增「加密」入口，与「JSON」并列切换。包含摘要、对称加密、非对称加密三个页签。
  - 摘要：MD5、SM3。
  - 对称加密：AES、SM4、DES、3DES，支持 CBC / ECB、PKCS#7 填充、随机生成密钥与 IV。
  - 非对称加密：RSA（1024/2048）、SM2，支持加解密与签名验签。
- **密钥 / IV 多格式**：支持 Hex、文本、Base64 三种输入格式，密文同样支持三种格式，适配不同系统导出的密钥。
- **Java DESede 兼容**：新增「超长取前N位」选项，兼容 Java `DESedeKeySpec` 传入 32 字节密钥但只取前 24 字节的行为（如 3DES 解密）。
- **项目预设**：把每个项目常用的算法、模式、密钥 / IV 保存成命名预设，选中点「应用」一键回填，并自动跳转到该预设所属的加密页签；预设存于 exe 同目录配置文件，便于离线迁移。
- **细节优化**：摘要与对称加密的「输出格式」下拉将「文本」调整为首选项。

### v1.0.0

首个版本，聚焦 JSON 处理：格式化、递归 Key 排序、按自定义路径（如 `user.id`）排序数组、压缩；树形折叠预览与节点右键操作（复制键名 / 键值 / 路径 / 节点内容 / MAP 式内容 / 同路径键值等）；编辑区文本查找高亮、打开文件 / 载入示例 / 保存、关于弹窗。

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
pip install pywebview pyinstaller pycryptodome gmssl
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
