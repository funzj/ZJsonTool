# -*- coding: utf-8 -*-
"""改完 web/index.html 后运行本脚本：注入 HTML、打包 exe、覆盖到上级目录。"""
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

subprocess.run(
    [sys.executable, '-m', 'PyInstaller', '--clean', '--noconfirm',
     '--onefile', '--windowed', '--name', 'ZJsonTool', '--icon', ICON, 'app.py'],
    cwd=ROOT, check=True,
)

shutil.copyfile(EXE, TARGET)
print('已更新：%s' % TARGET)
