# -*- coding: utf-8 -*-
"""改完 web/index.html 后运行本脚本：注入 HTML、打包 exe、覆盖到上级目录。"""
import glob
import importlib.util
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, 'app.py')
HTML = os.path.join(ROOT, 'web', 'index.html')
ICON = os.path.join(ROOT, 'app.ico')
EXE = os.path.join(ROOT, 'dist', 'ZJsonTool.exe')
TARGET = os.path.join(os.path.dirname(ROOT), 'ZJsonTool.exe')

with open(HTML, 'r', encoding='utf-8') as f:
    html = f.read()
with open(APP, 'r', encoding='utf-8') as f:
    source = f.read()

# 只替换 app.py 中 EMBEDDED_HTML 那一行；用 lambda 避免 repr 里的反斜杠被 re.sub 再次解释
new_source, count = re.subn(
    r'^EMBEDDED_HTML = .*$',
    lambda m: 'EMBEDDED_HTML = ' + repr(html),
    source,
    count=1,
    flags=re.MULTILINE,
)
if count != 1:
    raise RuntimeError('app.py 中未找到 EMBEDDED_HTML 赋值行')

with open(APP, 'w', encoding='utf-8') as f:
    f.write(new_source)

print('HTML 已注入 app.py（%d 字符）' % len(html))

# --- 无 GPU 云桌面兼容补丁 ---
# pywebview 6.2.1 把 WebView2 启动参数硬编码在 edgechromium.py 里，
# 用环境变量会被覆盖，所以打包前临时改写该模块，强制 SwiftShader 软件渲染，
# 并关闭 RDP 下会误判"窗口被遮挡"而不绘制的 CalculateNativeWinOcclusion。
EDGE = importlib.util.find_spec('webview.platforms.edgechromium').origin
OLD = "props.AdditionalBrowserArguments = '--disable-features=ElasticOverscroll'"
NEW = (
    "props.AdditionalBrowserArguments = "
    "'--disable-features=ElasticOverscroll,CalculateNativeWinOcclusion "
    "--disable-gpu --disable-gpu-compositing "
    "--use-angle=swiftshader --enable-unsafe-swiftshader'"
)
with open(EDGE, 'r', encoding='utf-8') as f:
    edge_original = f.read()
if OLD in edge_original:
    with open(EDGE, 'w', encoding='utf-8') as f:
        f.write(edge_original.replace(OLD, NEW, 1))
    print('已启用无 GPU 兼容渲染参数（SwiftShader）')
else:
    print('警告：未找到渲染参数注入点，兼容补丁未生效')
# 删除旧 pyc，确保 PyInstaller 读取的是改写后的源码
for pyc in glob.glob(os.path.join(os.path.dirname(EDGE), '__pycache__', 'edgechromium*.pyc')):
    os.remove(pyc)

try:
    subprocess.run(
        [sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm',
         '--onefile', '--windowed', '--name', 'ZJsonTool', '--icon', ICON, 'app.py'],
        cwd=ROOT, check=True,
    )
finally:
    # 无论打包成功与否都恢复 site-packages，避免污染本机环境
    with open(EDGE, 'w', encoding='utf-8') as f:
        f.write(edge_original)
    print('已恢复 pywebview 原始模块')

shutil.copyfile(EXE, TARGET)
print('已更新：%s' % TARGET)
