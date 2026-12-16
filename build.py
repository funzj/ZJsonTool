# -*- coding: utf-8 -*-
"""构建脚本：注入 HTML + 打包 exe。

用法：
    python build.py release   # 正式版（默认），输出 ZJsonTool.exe，无日志
    python build.py debug     # 调试版，输出 ZJsonTool-debug.exe，带诊断日志

正式版不改动 pywebview 源码；调试版仅额外注入加载链路日志探针。
两版均要求 WebView2 Runtime >= 105（见 README）。
"""
import glob
import importlib.util
import os
import re
import shutil
import subprocess
import sys

MODE = sys.argv[1] if len(sys.argv) > 1 else 'release'
if MODE not in ('release', 'debug'):
    raise SystemExit('用法: python build.py [release|debug]')
IS_DEBUG = MODE == 'debug'

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, 'app.py')
HTML = os.path.join(ROOT, 'web', 'index.html')
ICON = os.path.join(ROOT, 'app.ico')
NAME = 'ZJsonTool-debug' if IS_DEBUG else 'ZJsonTool'
EXE = os.path.join(ROOT, 'dist', NAME + '.exe')
TARGET = os.path.join(os.path.dirname(ROOT), NAME + '.exe')

with open(HTML, 'r', encoding='utf-8') as f:
    html = f.read()
with open(APP, 'r', encoding='utf-8') as f:
    source = f.read()

# 正式版剥离前端探针（debug 标记之间的内容）
if not IS_DEBUG:
    html, n = re.subn(
        r'\s*/\* DEBUG_PROBE_BEGIN \*/[\s\S]*?/\* DEBUG_PROBE_END \*/',
        '', html, count=1,
    )
    print('正式版：已剥离前端诊断探针（%d 处）' % n)

# 注入 HTML 到 app.py
new_source, count = re.subn(
    r'^EMBEDDED_HTML = .*$',
    lambda m: 'EMBEDDED_HTML = ' + repr(html),
    source, count=1, flags=re.MULTILINE,
)
if count != 1:
    raise RuntimeError('app.py 中未找到 EMBEDDED_HTML 赋值行')
source = new_source

# 设置调试开关
source, n = re.subn(
    r'^DEBUG_BUILD = .*$',
    'DEBUG_BUILD = ' + ('True' if IS_DEBUG else 'False'),
    source, count=1, flags=re.MULTILINE,
)
if n != 1:
    raise RuntimeError('app.py 中未找到 DEBUG_BUILD 赋值行')
print('%s：DEBUG_BUILD=%s' % (MODE, IS_DEBUG))

with open(APP, 'w', encoding='utf-8') as f:
    f.write(source)
print('HTML 已注入 app.py（%d 字符）' % len(html))

# --- 仅 debug 版：注入 WebView2 加载链路探针（不改变渲染行为）---
EDGE = importlib.util.find_spec('webview.platforms.edgechromium').origin
edge_original = None
if IS_DEBUG:
    with open(EDGE, 'r', encoding='utf-8') as f:
        edge_original = f.read()
    patched_edge = edge_original

    ZLOG_DEF = '''
def _zlog(msg):
    try:
        import sys as _s, os as _o
        from datetime import datetime as _d
        _p = _o.path.join(_o.path.dirname(_o.path.abspath(_s.executable)), 'ZJsonTool-debug.log')
        with open(_p, 'a', encoding='utf-8') as _f:
            _f.write('[%s] %s\\n' % (_d.now().strftime('%Y-%m-%d %H:%M:%S'), msg))
    except Exception:
        pass
'''
    ANCHOR = "import json\nimport logging\nimport os\nimport shutil\nimport webbrowser\nimport winreg\n"
    if ANCHOR in patched_edge:
        patched_edge = patched_edge.replace(ANCHOR, ANCHOR + ZLOG_DEF, 1)

    probes = [
        ("    def on_webview_ready(self, sender, args):\n        if not args.IsSuccess:",
         "    def on_webview_ready(self, sender, args):\n"
         "        _zlog('Webview 初始化回调触发, IsSuccess=%s' % args.IsSuccess)\n"
         "        if not args.IsSuccess:\n"
         "            _zlog('WebView2 初始化失败: %s' % args.InitializationException)"),
        ("    def load_html(self, content, _):\n        self.html = content\n        self.ishtml = True\n",
         "    def load_html(self, content, _):\n"
         "        _zlog('load_html 调用, 内容长度=%d' % (len(content) if content else 0))\n"
         "        self.html = content\n"
         "        self.ishtml = True\n"),
        ("        if self.webview.CoreWebView2:\n            self.webview.CoreWebView2.NavigateToString(self.html)\n        else:\n            self.webview.EnsureCoreWebView2Async(None)\n",
         "        if self.webview.CoreWebView2:\n"
         "            _zlog('执行 NavigateToString, CoreWebView2 已就绪')\n"
         "            self.webview.CoreWebView2.NavigateToString(self.html)\n"
         "        else:\n"
         "            _zlog('CoreWebView2 为空, 调用 EnsureCoreWebView2Async(回退路径!)')\n"
         "            self.webview.EnsureCoreWebView2Async(None)\n"),
        ("    def on_navigation_completed(self, sender, _):\n        url = str(sender.Source)\n",
         "    def on_navigation_completed(self, sender, _):\n"
         "        _zlog('导航完成 on_navigation_completed, url=%s' % str(sender.Source))\n"
         "        url = str(sender.Source)\n"),
        ("    def on_script_notify(self, _, args):\n        try:\n            return_value = args.get_WebMessageAsJson()\n",
         "    def on_script_notify(self, _, args):\n"
         "        _zlog('收到 JS 消息 on_script_notify')\n"
         "        try:\n"
         "            return_value = args.get_WebMessageAsJson()\n"),
    ]
    ok = 0
    for old, new in probes:
        if old in patched_edge:
            patched_edge = patched_edge.replace(old, new, 1)
            ok += 1
        else:
            print('警告：未找到探针注入点: %s' % old.split('\n')[0].strip())
    print('debug 版：已注入 %d/%d 个加载链路探针' % (ok, len(probes)))

    with open(EDGE, 'w', encoding='utf-8') as f:
        f.write(patched_edge)
    # 删除旧 pyc，确保 PyInstaller 读取改写后的源码
    for pyc in glob.glob(os.path.join(os.path.dirname(EDGE), '__pycache__', 'edgechromium*.pyc')):
        os.remove(pyc)

# 加解密库：PyInstaller 静态分析抓不全 Crypto 的算法子模块，显式声明
HIDDEN = [
    'Crypto.Hash.MD5', 'Crypto.Cipher.AES', 'Crypto.Cipher.DES', 'Crypto.Cipher.DES3',
    'Crypto.PublicKey.RSA',
    'Crypto.Cipher.PKCS1_v1_5', 'Crypto.Cipher.PKCS1_OAEP',
    'Crypto.Signature.pkcs1_15', 'Crypto.Hash.SHA1', 'Crypto.Hash.SHA224',
    'Crypto.Hash.SHA256', 'Crypto.Hash.SHA384', 'Crypto.Hash.SHA512',
    'gmssl.sm2', 'gmssl.sm3', 'gmssl.sm4', 'gmssl.func',
]
hidden_args = []
for h in HIDDEN:
    hidden_args += ['--hidden-import', h]

try:
    subprocess.run(
        [sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm',
         '--onefile', '--windowed', '--name', NAME, '--icon', ICON]
        + hidden_args + ['app.py'],
        cwd=ROOT, check=True,
    )
finally:
    if edge_original is not None:
        with open(EDGE, 'w', encoding='utf-8') as f:
            f.write(edge_original)
        print('已恢复 pywebview 原始模块')
    source, _ = re.subn(r'^DEBUG_BUILD = .*$', 'DEBUG_BUILD = True', source, count=1, flags=re.MULTILINE)
    with open(APP, 'w', encoding='utf-8') as f:
        f.write(source)
    print('已恢复源码开关')

shutil.copyfile(EXE, TARGET)
print('[%s] 已更新：%s' % (MODE, TARGET))
