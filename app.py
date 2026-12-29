# -*- coding: utf-8 -*-
"""JSON Tool - 格式化 / Key 排序 / 数组排序 / 压缩"""
import json
import os
import re
import sys
import traceback
import webview
from datetime import datetime

# 加解密依赖：pycryptodome（MD5/AES/DES/3DES/RSA）、gmssl（SM2/SM3/SM4）
import base64
import binascii
from Crypto.Hash import MD5
from Crypto.Cipher import AES, DES, DES3
from Crypto.PublicKey import RSA
from Crypto.Cipher import PKCS1_v1_5 as RSA_PKCS1_v1_5, PKCS1_OAEP as RSA_OAEP
from Crypto.Signature import pkcs1_15 as RSA_PKCS1_15
from Crypto.Hash import SHA256 as RSA_SHA256, SHA512, SHA1, SHA224, SHA384
from Crypto.Protocol.KDF import PBKDF2
from Crypto.Util.number import bytes_to_long, long_to_bytes
from gmssl import sm2 as gm_sm2, sm3 as gm_sm3, sm4 as gm_sm4, func as gm_func

# 构建脚本会改写此开关：debug 版 True（写日志），正式版 False（完全静默）。
DEBUG_BUILD = True

# 诊断日志：--windowed 没有控制台，远程机器上只能靠日志文件排障。
def _log_file():
    if not DEBUG_BUILD:
        return None
    try:
        base = os.path.dirname(os.path.abspath(sys.executable))
        path = os.path.join(base, 'ZJsonTool-debug.log')
        with open(path, 'a', encoding='utf-8'):
            pass
        return path
    except Exception:
        import tempfile
        return os.path.join(tempfile.gettempdir(), 'ZJsonTool-debug.log')


LOG_FILE = _log_file()


def diag(msg):
    if not DEBUG_BUILD or not LOG_FILE:
        return
    try:
        with open(LOG_FILE, 'a', encoding='utf-8') as f:
            f.write('[%s] %s\n' % (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), msg))
    except Exception:
        pass


def _config_path():
    """项目预设配置路径：打包后放 exe 同目录，源码运行放项目目录。"""
    if getattr(sys, 'frozen', False):
        base = os.path.dirname(os.path.abspath(sys.executable))
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, 'ZJsonTool-config.json')


def webview2_status():
    """从注册表读取 WebView2 Runtime 版本，用于诊断白屏。"""
    try:
        import winreg
    except ImportError:
        return ['winreg 不可用']
    guid = '{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}'
    roots = [(winreg.HKEY_LOCAL_MACHINE, 'HKLM'), (winreg.HKEY_CURRENT_USER, 'HKCU')]
    subs = [r'SOFTWARE\Microsoft\EdgeUpdate\Clients\%s' % guid,
            r'SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\%s' % guid]
    found = []
    for root, label in roots:
        for sub in subs:
            try:
                key = winreg.OpenKey(root, sub)
                ver, _ = winreg.QueryValueEx(key, 'pv')
                found.append('%s\\EdgeUpdate\\Clients -> %s' % (label, ver))
            except Exception:
                pass
    # 注册表里有版本不代表运行时文件完整，再确认可执行文件是否真的存在
    import glob
    files = []
    for base in (r'C:\Program Files (x86)\Microsoft\EdgeWebView\Application',
                 r'C:\Program Files\Microsoft\EdgeWebView\Application'):
        files.extend(glob.glob(os.path.join(base, '*', 'msedgewebview2.exe')))
    found.append('运行时文件: ' + (', '.join(files[:2]) if files else '未找到 msedgewebview2.exe'))
    return found or ['未找到 WebView2 Runtime 注册表项']


# 构建时由脚本把 web/index.html 的内容替换进来，
# 避免运行时从 PyInstaller 临时目录读取文件（可能遇到权限/占用问题）。
EMBEDDED_HTML = '<!DOCTYPE html>\n<html lang="zh-CN">\n<head>\n<meta charset="UTF-8">\n<meta name="viewport" content="width=device-width, initial-scale=1.0">\n<title>ZJsonTool</title>\n<style>\n  :root {\n    --bg: #f5f6f8; --panel: #ffffff; --border: #dcdfe6;\n    --text: #1f2329; --muted: #8a9099;\n    --primary: #2f6fed; --primary-hover: #245cd0;\n    --danger: #d92b2b; --success: #1a9b57;\n    --code-bg: #fafbfc;\n    --key: #8b5cf6; --string: #0a8a5f; --number: #b5510a;\n    --boolean: #0b6bb5; --null: #8a9099;\n  }\n  * { box-sizing: border-box; }\n  html, body { height: 100%; margin: 0; }\n  body {\n    font-family: "Microsoft YaHei", "Segoe UI", sans-serif;\n    background: var(--bg); color: var(--text);\n    display: flex; flex-direction: column; overflow: hidden; font-size: 13px;\n  }\n  header {\n    display: flex; align-items: center; justify-content: space-between;\n    padding: 10px 16px; background: var(--panel);\n    border-bottom: 1px solid var(--border); flex: none;\n  }\n  .menubar { display: flex; align-items: stretch; gap: 2px; }\n  .header-desc { color: var(--muted); font-size: 12px; }\n  .menu { position: relative; }\n  .menu-label {\n    font-size: 13px; padding: 6px 14px; border-radius: 4px;\n    cursor: pointer; user-select: none; color: var(--text);\n  }\n  .menu-label:hover, .menu.open > .menu-label { background: #eef3ff; color: var(--primary); }\n  .menu-dropdown {\n    display: none; position: absolute; top: 100%; left: 0; z-index: 80;\n    min-width: 170px; background: #fff; border: 1px solid var(--border);\n    border-radius: 5px; box-shadow: 0 6px 20px rgba(0,0,0,.16); padding: 4px 0;\n  }\n  .menu.open > .menu-dropdown { display: block; }\n  .menu-dropdown .menu-item { padding: 7px 14px; cursor: pointer; white-space: nowrap; font-size: 12px; }\n  .menu-dropdown .menu-item:hover { background: var(--primary); color: #fff; }\n  .menu-dropdown .sep { height: 1px; background: var(--border); margin: 4px 0; }\n\n  .actionbar {\n    background: var(--panel); border-bottom: 1px solid var(--border);\n    padding: 9px 16px; display: flex; flex-wrap: wrap;\n    align-items: center; gap: 8px; flex: none;\n  }\n  .actionbar-tag {\n    font-size: 11px; color: var(--primary); background: #eef3ff;\n    padding: 3px 8px; border-radius: 4px; margin-right: 2px;\n  }\n\n  .toolbar {\n    background: var(--panel); border-bottom: 1px solid var(--border);\n    padding: 10px 16px; display: flex; flex-wrap: wrap;\n    align-items: center; gap: 8px 14px; flex: none;\n  }\n  .group { display: flex; align-items: center; gap: 6px; }\n  .divider { width: 1px; height: 24px; background: var(--border); margin: 0 2px; }\n  button {\n    font-family: inherit; font-size: 13px; padding: 7px 13px;\n    border: 1px solid var(--border); border-radius: 5px;\n    background: #fff; color: var(--text); cursor: pointer;\n    transition: .12s; white-space: nowrap;\n  }\n  button:hover { border-color: var(--primary); color: var(--primary); }\n  button:active { transform: translateY(1px); }\n  button.primary { background: var(--primary); border-color: var(--primary); color: #fff; }\n  button.primary:hover { background: var(--primary-hover); border-color: var(--primary-hover); color: #fff; }\n  button.ghost { background: transparent; }\n  input[type=text], select {\n    font-family: inherit; font-size: 13px; padding: 6px 9px;\n    border: 1px solid var(--border); border-radius: 5px;\n    background: #fff; color: var(--text); outline: none;\n  }\n  input[type=text]:focus, select:focus { border-color: var(--primary); }\n  input[type=text] { width: 150px; }\n  label { color: #4e5969; cursor: pointer; user-select: none; }\n  input[type=checkbox] { accent-color: var(--primary); cursor: pointer; vertical-align: -1px; margin-right: 3px; }\n  .hint { color: var(--muted); font-size: 11px; }\n\n  main { flex: 1; display: flex; gap: 12px; padding: 12px 16px; min-height: 0; }\n  .pane {\n    flex: 1; min-width: 0; display: flex; flex-direction: column;\n    background: var(--panel); border: 1px solid var(--border);\n    border-radius: 7px; overflow: hidden;\n  }\n  .pane-head {\n    display: flex; align-items: center; justify-content: space-between;\n    padding: 8px 12px; background: #fbfcfd;\n    border-bottom: 1px solid var(--border);\n    font-weight: 600; font-size: 12px; color: #4e5969; flex: none;\n  }\n  .pane-head .meta { font-weight: 400; color: var(--muted); }\n\n  .view { flex: 1; min-height: 0; display: flex; flex-direction: column; overflow: hidden; }\n  /* 代码编辑区：高亮层在下、可编辑 textarea 在上，排版参数必须完全一致 */\n  .code-stack { position: relative; flex: 1; min-height: 0; }\n  .code-layer {\n    position: absolute; inset: 0; overflow: hidden; pointer-events: none;\n    background: var(--code-bg); z-index: 0;\n  }\n  .code-inner {\n    box-sizing: border-box; width: max-content; min-width: 100%;\n    padding: 12px 14px;\n    font-family: Consolas, "Cascadia Mono", "Courier New", monospace;\n    font-size: 13px; line-height: 1.6; tab-size: 2;\n    white-space: pre; word-wrap: normal; color: var(--text);\n  }\n  .code-inner mark { background: #ffe08a; color: inherit; border-radius: 2px; }\n  .code-inner mark.current { background: #ff9f43; }\n  .code-inner .key { color: var(--key); }\n  .code-inner .string { color: var(--string); }\n  .code-inner .number { color: var(--number); }\n  .code-inner .boolean { color: var(--boolean); }\n  .code-inner .null { color: var(--muted); }\n  textarea.code-input {\n    position: absolute; inset: 0; z-index: 1; width: 100%; height: 100%;\n    margin: 0; padding: 12px 14px; border: 0; outline: none;\n    resize: none; background: transparent; color: transparent; -webkit-text-fill-color: transparent;\n    caret-color: var(--text);\n    font-family: Consolas, "Cascadia Mono", "Courier New", monospace;\n    font-size: 13px; line-height: 1.6; tab-size: 2;\n    overflow: auto; white-space: pre; word-wrap: normal;\n  }\n  textarea.code-input::placeholder { color: #b6bcc4; -webkit-text-fill-color: #b6bcc4; }\n  textarea.code-input::selection { background: rgba(47, 111, 237, .28); }\n  .empty { color: var(--muted); font-family: inherit; }\n\n  .tree-toolbar {\n    display: flex; align-items: center; gap: 6px;\n    padding: 7px 10px; border-bottom: 1px solid var(--border); background: #fff; flex: none;\n  }\n  .tree-toolbar button { padding: 4px 10px; font-size: 12px; }\n  .tree-toolbar input { width: 170px; font-size: 12px; padding: 4px 8px; }\n  .find-bar {\n    display: flex; align-items: center; gap: 5px;\n    padding: 7px 10px; border-bottom: 1px solid var(--border); background: #fff; flex: none;\n  }\n  .find-bar input { width: 180px; font-size: 12px; padding: 4px 8px; }\n  .find-count { color: var(--muted); font-size: 11px; min-width: 38px; text-align: center; }\n  .find-btn { padding: 4px 9px !important; font-size: 12px !important; }\n  .goto-match { outline: 2px solid var(--primary); outline-offset: -2px; background: #fff3b0 !important; }\n  .tree-view {\n    flex: 1; overflow: auto; padding: 6px 0; background: var(--code-bg);\n    font-family: Consolas, "Cascadia Mono", "Courier New", monospace; font-size: 13px;\n  }\n  .tree-row {\n    display: flex; align-items: center; gap: 4px;\n    padding: 2px 10px; white-space: nowrap; min-height: 20px;\n  }\n  .tree-row:hover { background: #eef4ff; }\n  .tree-row.container { cursor: pointer; }\n  .tree-row.match { background: #fff3b0; }\n  .tree-toggle {\n    display: inline-block; width: 14px; flex: none; text-align: center;\n    color: #6b7280; cursor: pointer; user-select: none;\n  }\n  .tree-toggle.leaf { color: #c8cdd4; cursor: default; }\n  .tree-key { color: var(--key); }\n  .tree-type { color: var(--muted); font-style: italic; }\n  .tree-value.string { color: var(--string); }\n  .tree-value.number { color: var(--number); }\n  .tree-value.boolean { color: var(--boolean); }\n  .tree-value.null { color: var(--null); }\n  .tree-error { color: var(--danger); padding: 12px 14px; white-space: pre-wrap; }\n\n  .ctx-menu {\n    position: fixed; display: none; z-index: 1000; min-width: 156px;\n    background: #fff; border: 1px solid var(--border); border-radius: 5px;\n    box-shadow: 0 6px 20px rgba(0,0,0,.16); padding: 4px 0; font-size: 12px;\n  }\n  .ctx-menu .item { padding: 5px 14px; cursor: pointer; white-space: nowrap; }\n  .ctx-menu .item:hover { background: var(--primary); color: #fff; }\n  .ctx-menu .sep { height: 1px; background: var(--border); margin: 4px 0; }\n\n  footer {\n    flex: none; padding: 7px 16px; background: var(--panel);\n    border-top: 1px solid var(--border); color: var(--muted);\n    display: flex; justify-content: space-between; gap: 16px; font-size: 12px;\n  }\n  /* 关于弹窗 */\n  .modal-backdrop {\n    display: none; position: fixed; inset: 0; z-index: 2000;\n    background: rgba(15, 23, 42, .45);\n    align-items: center; justify-content: center; padding: 24px;\n  }\n  .modal-backdrop.open { display: flex; }\n  .modal {\n    width: 560px; max-width: 100%; max-height: 88vh; display: flex; flex-direction: column;\n    background: var(--panel); border: 1px solid var(--border); border-radius: 9px;\n    box-shadow: 0 20px 60px rgba(0,0,0,.28); overflow: hidden;\n  }\n  .modal-head {\n    display: flex; align-items: center; justify-content: space-between;\n    padding: 12px 18px; border-bottom: 1px solid var(--border);\n    font-size: 14px; font-weight: 600; flex: none;\n  }\n  .modal-close {\n    border: 0; background: transparent; font-size: 22px; line-height: 1;\n    color: var(--muted); padding: 0 4px; cursor: pointer;\n  }\n  .modal-close:hover { color: var(--danger); }\n  /* 关于页 */\n  .help-page { flex: 1; overflow: auto; padding: 26px 30px; background: var(--code-bg); }\n  .help-page h2 { font-size: 20px; margin: 0 0 4px; color: var(--text); }\n  .help-page .version { color: var(--primary); font-size: 13px; font-weight: 600; margin-bottom: 20px; }\n  .help-page h3 { font-size: 13px; color: var(--text); margin: 18px 0 8px; padding-bottom: 5px; border-bottom: 1px solid var(--border); }\n  .help-page p, .help-page li { color: #4e5969; font-size: 13px; line-height: 1.9; margin: 0; }\n  .help-page ul { margin: 0; padding-left: 18px; }\n  .help-page .kv { display: flex; gap: 8px; margin: 3px 0; }\n  .help-page .kv .k { color: var(--muted); min-width: 56px; }\n  .help-page a { color: var(--primary); text-decoration: none; }\n  .help-page a:hover { text-decoration: underline; }\n  .help-page .brandmark {\n    font-family: Consolas, monospace; font-size: 15px; color: var(--primary);\n    background: #eef3ff; border: 1px solid #d6e2ff; border-radius: 5px;\n    padding: 2px 8px; display: inline-block;\n  }\n  #status.ok { color: var(--success); }\n  #status.error { color: var(--danger); }\n  #loading {\n    position: fixed; inset: 0; background: var(--bg);\n    display: flex; align-items: center; justify-content: center;\n    color: var(--muted); font-size: 14px; z-index: 99;\n  }\n\n  /* 模块切换：工作区 */\n  .workspace { display: none; flex: 1; min-height: 0; flex-direction: column; }\n  .workspace.active { display: flex; }\n  .menu-label.active { background: #eef3ff; color: var(--primary); font-weight: 600; }\n\n  /* JSON 多标签 */\n  .doc-tabs {\n    display: flex; align-items: stretch; gap: 2px; flex: none;\n    padding: 6px 16px 0; background: var(--panel);\n    border-bottom: 1px solid var(--border);\n    overflow-x: auto; overflow-y: hidden; white-space: nowrap;\n  }\n  .doc-tab {\n    display: flex; align-items: center; gap: 6px; flex: none;\n    max-width: 220px; padding: 6px 8px 6px 12px; margin-bottom: -1px;\n    font-size: 12px; color: #4e5969; cursor: pointer; user-select: none;\n    background: transparent; border: 1px solid transparent; border-bottom: none;\n    border-radius: 6px 6px 0 0;\n  }\n  .doc-tab:hover { background: #eef3ff; color: var(--primary); }\n  .doc-tab.active {\n    background: var(--bg); color: var(--text); font-weight: 600;\n    border-color: var(--border); border-bottom-color: var(--bg);\n  }\n  .doc-tab .doc-title { overflow: hidden; text-overflow: ellipsis; }\n  .doc-title-edit {\n    width: 130px; padding: 1px 4px; font-size: 12px; font-weight: 400;\n    color: var(--text); background: #fff; border: 1px solid var(--primary);\n    border-radius: 3px; outline: none;\n  }\n  .doc-tab .doc-close {\n    flex: none; width: 16px; height: 16px; line-height: 15px; text-align: center;\n    border-radius: 3px; font-size: 13px; color: var(--muted);\n  }\n  .doc-tab .doc-close:hover { background: #e5e7eb; color: var(--danger); }\n  .doc-tab .doc-close.disabled { visibility: hidden; }\n  .doc-tab-rename {\n    flex: none; align-self: center; margin-left: 8px; padding: 3px 8px;\n    font-size: 11px; color: var(--muted); background: transparent;\n    border: 1px solid var(--border); border-radius: 4px; cursor: pointer;\n  }\n  .doc-tab-rename:hover { background: #eef3ff; color: var(--primary); border-color: #bfd4ff; }\n  .doc-tab-add {\n    flex: none; align-self: center; width: 24px; height: 24px; margin-left: 4px;\n    line-height: 22px; text-align: center; font-size: 16px; color: var(--muted);\n    border-radius: 4px; cursor: pointer; user-select: none;\n  }\n  .doc-tab-add:hover { background: #eef3ff; color: var(--primary); }\n  /* 每个标签一块独立工作区，切换只切显示 */\n  .doc-stage { flex: 1; min-height: 0; display: flex; flex-direction: column; }\n  .doc-view { display: none; flex: 1; min-height: 0; flex-direction: column; }\n  .doc-view.active { display: flex; }\n\n  /* 加密模块 */\n  .crypto-wrap { padding: 16px; overflow: auto; flex: 1; }\n  .preset-bar {\n    display: flex; align-items: center; gap: 8px; flex-wrap: wrap;\n    background: var(--panel); border: 1px solid var(--border); border-radius: 6px;\n    padding: 10px 12px; margin-bottom: 14px;\n  }\n  .preset-bar .preset-title { font-size: 12px; font-weight: 600; color: var(--text); }\n  .preset-bar select { min-width: 150px; max-width: 240px; margin-right: 28px; }\n  .preset-bar input[type=text] { min-width: 130px; max-width: 200px; margin-left: 12px; }\n  .preset-bar .preset-msg { font-size: 11px; margin-left: auto; }\n  .preset-bar .preset-danger { color: var(--danger); }\n  .preset-note-view {\n    display: none; margin: -6px 2px 12px; padding: 7px 11px;\n    background: var(--panel); border: 1px solid var(--border); border-radius: 6px;\n    font-size: 12px; color: var(--muted); white-space: pre-wrap; word-break: break-word;\n  }\n  .preset-note-view.show { display: block; }\n  .preset-note-view b { color: var(--text); font-weight: 600; margin-right: 6px; }\n  .note-modal textarea {\n    width: 100%; min-height: 120px; resize: vertical; box-sizing: border-box;\n    font-family: "Microsoft YaHei", "Segoe UI", sans-serif; font-size: 13px; line-height: 1.6;\n    padding: 9px; border: 1px solid var(--border); border-radius: 5px;\n    background: var(--bg); color: var(--text);\n  }\n  .note-modal .note-foot {\n    display: flex; justify-content: flex-end; gap: 8px;\n    padding: 12px 18px; border-top: 1px solid var(--border); flex: none;\n  }\n  .crypto-tabs { display: flex; gap: 4px; margin-bottom: 14px; border-bottom: 1px solid var(--border); }\n  .crypto-tab {\n    padding: 8px 18px; cursor: pointer; border: none; background: transparent;\n    color: var(--muted); border-bottom: 2px solid transparent; border-radius: 0;\n    font-size: 13px;\n  }\n  .crypto-tab:hover { color: var(--primary); border-color: transparent; }\n  .crypto-tab.active { color: var(--primary); border-bottom-color: var(--primary); font-weight: 600; }\n  .crypto-panel { display: none; }\n  .crypto-panel.active { display: block; }\n  .crypto-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; width: 100%; }\n  .crypto-card {\n    background: var(--panel); border: 1px solid var(--border); border-radius: 6px;\n    padding: 14px; display: flex; flex-direction: column; gap: 10px;\n  }\n  .crypto-card.wide { grid-column: 1 / -1; }\n  .crypto-card h4 { margin: 0 0 2px; font-size: 13px; color: var(--text); }\n  .crypto-row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }\n  .crypto-row label { font-size: 12px; color: var(--muted); min-width: 52px; }\n  .crypto-row input[type=text], .crypto-row select { flex: 1; min-width: 90px; }\n  .crypto-row input[type=text].key-input { font-family: Consolas, monospace; font-size: 12px; }\n  .crypto-io {\n    width: 100%; min-height: 110px; resize: vertical; box-sizing: border-box;\n    font-family: Consolas, "Microsoft YaHei", monospace; font-size: 12px;\n    padding: 9px; border: 1px solid var(--border); border-radius: 5px;\n    background: #fff; color: var(--text); outline: none; line-height: 1.5;\n  }\n  .crypto-io:focus { border-color: var(--primary); }\n  .crypto-actions { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }\n  .crypto-hint { color: var(--muted); font-size: 11px; }\n  .crypto-result-ok { color: var(--success); }\n  .crypto-result-bad { color: var(--danger); }\n</style>\n</head>\n<body>\n\n<div id="loading">正在启动…</div>\n\n<header>\n  <div class="menubar">\n    <div class="menu" id="menuFile">\n      <div class="menu-label" id="menuFileLabel">文件</div>\n      <div class="menu-dropdown">\n        <div class="menu-item" data-act="open">打开文件</div>\n        <div class="menu-item" data-act="sample">载入示例</div>\n        <div class="sep"></div>\n        <div class="menu-item" data-act="save">保存 JSON</div>\n      </div>\n    </div>\n    <div class="menu" id="menuJson">\n      <div class="menu-label module-switch active" id="menuJsonLabel" data-ws="wsJson">JSON</div>\n    </div>\n    <div class="menu" id="menuCrypto">\n      <div class="menu-label module-switch" id="menuCryptoLabel" data-ws="wsCrypto">加密</div>\n    </div>\n    <div class="menu" id="menuAbout">\n      <div class="menu-label" id="menuAboutLabel">关于</div>\n    </div>\n  </div>\n</header>\n\n<div class="workspace active" id="wsJson">\n<div class="doc-tabs" id="docTabs"></div>\n<div class="doc-stage" id="docStage"></div>\n</div><!-- /wsJson -->\n\n<!-- 每个标签克隆一份完整独立的工作区：操作条 + 排序工具栏 + 编辑区 + 树形预览 -->\n<template id="docTpl">\n<div class="doc-view">\n  <div class="actionbar">\n    <span class="actionbar-tag">JSON</span>\n    <button class="primary" data-act="format">格式化</button>\n    <button data-act="minify">压缩</button>\n    <button data-act="sortkeys">Key 排序</button>\n    <button data-act="sortarray">数组排序</button>\n    <div class="divider"></div>\n    <button data-el="btnCopy" class="ghost">复制 JSON</button>\n    <button data-el="btnClear" class="ghost">清空</button>\n  </div>\n\n  <div class="toolbar">\n    <div class="group">\n      <span class="hint">排序字段</span>\n      <input type="text" data-el="sortKey" placeholder="id 或 user.name" title="填数组元素内部的字段，支持嵌套（点分隔）；外层数组路径可省略，填了带下标的完整路径也会自动识别">\n      <select data-el="sortDir" title="排序方向">\n        <option value="asc">升序</option><option value="desc">降序</option>\n      </select>\n    </div>\n    <div class="divider"></div>\n    <div class="group">\n      <label title="数组排序时同时按 a-z 0-9 排列对象 key"><input type="checkbox" data-el="arrAlsoSort">同时排 Key</label>\n      <select data-el="indent" title="缩进空格数">\n        <option value="2">缩进 2</option><option value="4">缩进 4</option>\n      </select>\n    </div>\n  </div>\n\n  <main>\n    <section class="pane">\n      <div class="pane-head"><span>JSON 编辑区</span><span class="meta" data-el="inputMeta">0 字符 · 0 B · 0 行</span></div>\n      <div class="find-bar">\n        <input type="text" data-el="textFind" placeholder="查找文本…">\n        <button class="find-btn" data-el="btnFindPrev" title="上一个">‹</button>\n        <button class="find-btn" data-el="btnFindNext" title="下一个">›</button>\n        <span class="find-count" data-el="findCount">0/0</span>\n      </div>\n      <div class="code-stack">\n        <div class="code-layer" aria-hidden="true"><div class="code-inner" data-el="inputHighlight"></div></div>\n        <textarea data-el="input" class="code-input" spellcheck="false" placeholder="在这里粘贴 JSON，或用顶部菜单“文件 → 打开文件”…"></textarea>\n      </div>\n    </section>\n    <section class="pane">\n      <div class="pane-head"><span>树形预览</span><span class="meta" data-el="treeMeta">0 节点</span></div>\n      <div class="view">\n        <div class="tree-toolbar">\n          <button data-el="btnExpandAll">展开全部</button>\n          <button data-el="btnCollapseAll">折叠全部</button>\n          <input type="text" data-el="treeSearch" placeholder="搜索 key / value">\n          <button class="find-btn" data-el="btnNodePrev" title="上一节点">‹</button>\n          <button class="find-btn" data-el="btnNodeNext" title="下一节点">›</button>\n          <span class="find-count" data-el="nodeCount">0/0</span>\n          <button data-el="btnRefreshTree">刷新</button>\n        </div>\n        <div class="tree-view" data-el="tree"><div class="empty" style="padding:12px">暂无内容，请在左侧输入 JSON</div></div>\n      </div>\n    </section>\n  </main>\n</div>\n</template>\n\n<div class="workspace" id="wsCrypto">\n  <div class="crypto-wrap">\n    <!-- 项目预设：把常用算法与参数存成项目，一键切换 -->\n    <div class="preset-bar">\n      <span class="preset-title">项目预设</span>\n      <select id="presetSel" title="选择项目"><option value="">— 未选择项目 —</option></select>\n      <button id="presetApply" class="ghost">应用</button>\n      <button id="presetDelete" class="ghost preset-danger" title="删除选中项目">删除</button>\n      <input type="text" id="presetName" placeholder="项目名称">\n      <button id="presetRename" class="ghost" title="把选中项目改名为输入框中的名字">重命名</button>\n      <button id="presetNote" class="ghost" title="添加或修改选中项目的备注">备注</button>\n      <button id="presetSave" class="primary">保存当前参数</button>\n      <span id="presetMsg" class="preset-msg crypto-hint"></span>\n    </div>\n    <div class="preset-note-view" id="presetNoteView" title="选中项目的备注"></div>\n    <div class="crypto-tabs">\n      <button class="crypto-tab active" data-tab="tabDigest">摘要</button>\n      <button class="crypto-tab" data-tab="tabSymmetric">对称加密</button>\n      <button class="crypto-tab" data-tab="tabAsymmetric">非对称加密</button>\n    </div>\n\n    <!-- 摘要 -->\n    <div class="crypto-panel active" id="tabDigest">\n      <div class="crypto-grid">\n        <div class="crypto-card">\n          <h4>参数</h4>\n          <div class="crypto-row">\n            <label>算法</label>\n            <select id="dgAlgo">\n              <option value="md5">MD5</option>\n              <option value="sm3">SM3</option>\n            </select>\n          </div>\n          <div class="crypto-row">\n            <label>输入格式</label>\n            <select id="dgInFmt">\n              <option value="text">文本</option>\n              <option value="hex">Hex</option>\n              <option value="base64">Base64</option>\n            </select>\n            <label style="min-width:auto">输出</label>\n            <select id="dgOutFmt">\n              <option value="text">文本</option>\n              <option value="hex">Hex</option>\n              <option value="base64">Base64</option>\n            </select>\n          </div>\n          <div class="crypto-actions">\n            <button id="dgRun" class="primary">计算摘要</button>\n            <button id="dgCopy" class="ghost">复制结果</button>\n          </div>\n          <div id="dgMsg" class="crypto-hint"></div>\n        </div>\n        <div class="crypto-card">\n          <h4>输入</h4>\n          <textarea id="dgInput" class="crypto-io" spellcheck="false" placeholder="输入待摘要的内容…"></textarea>\n        </div>\n        <div class="crypto-card wide">\n          <h4>摘要结果</h4>\n          <textarea id="dgOutput" class="crypto-io" spellcheck="false" readonly></textarea>\n        </div>\n      </div>\n    </div>\n\n    <!-- 对称加密 -->\n    <div class="crypto-panel" id="tabSymmetric">\n      <div class="crypto-grid">\n        <div class="crypto-card">\n          <h4>参数</h4>\n          <div class="crypto-row">\n            <label>算法</label>\n            <select id="syAlgo">\n              <option value="aes">AES</option>\n              <option value="sm4">SM4</option>\n              <option value="des">DES</option>\n              <option value="3des">3DES</option>\n              <option value="jasypt">Jasypt PBE（配置加密）</option>\n            </select>\n            <label id="syJasyptAlgoLabel" style="min-width:auto;display:none">方案</label>\n            <select id="syJasyptAlgo" title="Jasypt 算法套件（jasypt.encryptor.algorithm）" style="display:none;flex:1.6">\n              <option value="PBEWithMD5AndDES">MD5 + DES（老算法）</option>\n              <option value="PBEWITHHMACSHA512ANDAES_256">HMAC-SHA512 + AES-256（默认）</option>\n              <option value="PBEWITHHMACSHA256ANDAES_256">HMAC-SHA256 + AES-256</option>\n              <option value="PBEWITHHMACSHA512ANDAES_128">HMAC-SHA512 + AES-128</option>\n              <option value="PBEWITHHMACSHA256ANDAES_128">HMAC-SHA256 + AES-128</option>\n              <option value="PBEWITHHMACSHA1ANDAES_128">HMAC-SHA1 + AES-128</option>\n              <option value="PBEWITHHMACSHA384ANDAES_256">HMAC-SHA384 + AES-256</option>\n            </select>\n            <label style="min-width:auto">操作</label>\n            <select id="syOp">\n              <option value="encrypt">加密</option>\n              <option value="decrypt">解密</option>\n            </select>\n          </div>\n          <div class="crypto-row" id="syModeRow">\n            <label id="syModeLabel">模式</label>\n            <select id="syMode">\n              <option value="cbc">CBC</option>\n              <option value="ecb">ECB</option>\n            </select>\n            <label style="min-width:auto" id="syInLabel">输入</label>\n            <select id="syInFmt">\n              <option value="text">文本</option>\n              <option value="hex">Hex</option>\n              <option value="base64">Base64</option>\n            </select>\n            <label style="min-width:auto">输出</label>\n            <select id="syOutFmt">\n              <option value="text">文本</option>\n              <option value="hex">Hex</option>\n              <option value="base64">Base64</option>\n            </select>\n          </div>\n          <div class="crypto-row" id="syJasyptRow" style="display:none">\n            <label>迭代次数</label>\n            <input type="text" id="syIter" class="key-input" value="1000" placeholder="密钥派生迭代次数，默认 1000">\n          </div>\n          <div class="crypto-row">\n            <label id="syKeyLabel">密钥</label>\n            <input type="text" id="syKey" class="key-input" placeholder="16/24/32 字节密钥（Hex）">\n            <select id="syKeyFmt" title="密钥格式">\n              <option value="hex">Hex</option>\n              <option value="text">文本</option>\n              <option value="base64">Base64</option>\n            </select>\n            <select id="syKeyTrim" title="密钥超长时：严格校验 / 取前N位（兼容 Java DESede）">\n              <option value="strict">严格</option>\n              <option value="trim">超长取前N位</option>\n            </select>\n          </div>\n          <div class="crypto-row" id="syIvRow">\n            <label>IV</label>\n            <input type="text" id="syIv" class="key-input" placeholder="16 字节 IV（Hex），ECB 模式不需填">\n            <select id="syIvFmt" title="IV 格式">\n              <option value="hex">Hex</option>\n              <option value="text">文本</option>\n              <option value="base64">Base64</option>\n            </select>\n          </div>\n          <div class="crypto-actions">\n            <button id="syRun" class="primary">执行</button>\n            <button id="syRandomKey" class="ghost">随机密钥/IV</button>\n            <button id="syCopy" class="ghost">复制结果</button>\n          </div>\n          <div id="syMsg" class="crypto-hint">AES 密钥 16/24/32 字节，SM4 密钥 16 字节；均为 Hex 格式。PKCS#7 填充。</div>\n        </div>\n        <div class="crypto-card">\n          <h4>输入</h4>\n          <textarea id="syInput" class="crypto-io" spellcheck="false" placeholder="输入明文或密文…"></textarea>\n        </div>\n        <div class="crypto-card wide">\n          <h4>结果</h4>\n          <textarea id="syOutput" class="crypto-io" spellcheck="false" readonly></textarea>\n        </div>\n      </div>\n    </div>\n\n    <!-- 非对称加密 -->\n    <div class="crypto-panel" id="tabAsymmetric">\n      <div class="crypto-grid">\n        <div class="crypto-card">\n          <h4>算法与操作</h4>\n          <div class="crypto-row">\n            <label>算法</label>\n            <select id="asAlgo">\n              <option value="rsa">RSA</option>\n              <option value="sm2">SM2</option>\n            </select>\n            <label style="min-width:auto">操作</label>\n            <select id="asOp">\n              <option value="encrypt">公钥加密</option>\n              <option value="priv_encrypt">私钥加密</option>\n              <option value="pub_decrypt">公钥解密</option>\n              <option value="decrypt">私钥解密</option>\n              <option value="sign">私钥签名</option>\n              <option value="verify">公钥验签</option>\n            </select>\n          </div>\n          <div class="crypto-row" id="asBitsRow">\n            <label id="asBitsLabel">密钥位数</label>\n            <select id="asBits">\n              <option value="1024">1024</option>\n              <option value="2048" selected>2048</option>\n            </select>\n            <button id="asGenKey" class="ghost">生成密钥对</button>\n          </div>\n          <div class="crypto-actions">\n            <button id="asRun" class="primary">执行</button>\n            <button id="asSwap" class="ghost">复制结果</button>\n          </div>\n          <div id="asMsg" class="crypto-hint"></div>\n        </div>\n        <div class="crypto-card">\n          <h4>密钥</h4>\n          <div class="crypto-row"><label>公钥</label></div>\n          <textarea id="asPub" class="crypto-io" spellcheck="false" placeholder="公钥（RSA 为 PEM，SM2 为 Hex）" style="min-height:80px"></textarea>\n          <div class="crypto-row"><label>私钥</label></div>\n          <textarea id="asPriv" class="crypto-io" spellcheck="false" placeholder="私钥（RSA 为 PEM，SM2 为 Hex）" style="min-height:80px"></textarea>\n        </div>\n        <div class="crypto-card">\n          <h4>输入 / 待签名消息</h4>\n          <textarea id="asInput" class="crypto-io" spellcheck="false" placeholder="输入明文、密文或待签名消息…"></textarea>\n        </div>\n        <div class="crypto-card">\n          <h4>输出 / 签名 / 待验签数据</h4>\n          <textarea id="asOutput" class="crypto-io" spellcheck="false" placeholder="结果，或验签时粘贴签名到这里…"></textarea>\n        </div>\n      </div>\n    </div>\n  </div>\n</div>\n\n<div class="ctx-menu" id="ctxMenu">\n  <div class="item" data-action="key">复制 键名</div>\n  <div class="item" data-action="value">复制 键值</div>\n  <div class="item" data-action="path">复制 路径</div>\n  <div class="sep"></div>\n  <div class="item" data-action="content">复制 节点内容</div>\n  <div class="item" data-action="keyvalue">复制 键名键值</div>\n  <div class="item" data-action="mapvalue">复制 MAP式内容</div>\n  <div class="sep"></div>\n  <div class="item" data-action="samepath">复制 同路径键值</div>\n  <div class="item" data-action="pretty">复制 节点内容带格式</div>\n</div>\n\n<div class="modal-backdrop" id="noteModal">\n  <div class="modal note-modal" style="width:460px">\n    <div class="modal-head">\n      <span id="noteModalTitle">编辑备注</span>\n      <button class="modal-close" id="btnNoteClose" title="关闭">×</button>\n    </div>\n    <div style="padding:14px 18px">\n      <textarea id="noteText" class="crypto-io" style="width:100%;min-height:120px" placeholder="备注内容：模块名、加密方式说明等。留空可清除备注。"></textarea>\n    </div>\n    <div style="display:flex;justify-content:flex-end;gap:8px;padding:0 18px 16px">\n      <button id="btnNoteCancel" class="ghost">取消</button>\n      <button id="btnNoteOk" class="primary">保存备注</button>\n    </div>\n  </div>\n</div>\n\n<div class="modal-backdrop" id="aboutModal">\n  <div class="modal">\n    <div class="modal-head">\n      <span>关于 ZJsonTool</span>\n      <button class="modal-close" id="btnAboutClose" title="关闭">×</button>\n    </div>\n    <div class="help-page">\n      <h2>ZJsonTool</h2>\n      <div class="version">版本 v1.12</div>\n\n      <h3>作者</h3>\n      <div class="kv"><span class="k">作者</span><span>ZJ</span></div>\n      <div class="kv"><span class="k">邮箱</span><span><a href="mailto:909060453@qq.com">909060453@qq.com</a></span></div>\n      <div class="kv"><span class="k">GitHub</span><span><a href="https://github.com/funzj/ZJsonTool" target="_blank">github.com/funzj/ZJsonTool</a></span></div>\n\n      <h3>简介</h3>\n      <p>一个本地 JSON 工具：格式化、Key 排序、数组排序、压缩、树形预览与节点操作。</p>\n    </div>\n  </div>\n</div>\n\n<footer>\n  <span id="status">就绪</span>\n  <span>ZJsonTool v1.12 · Key 排序：字母 a→z 在前，数字 0→9 在后（自然排序，不区分大小写）</span>\n</footer>\n\n<script>\n(function () {\n  const $ = (id) => document.getElementById(id);\n  const status = $(\'status\');\n  const ctxMenu = $(\'ctxMenu\');\n  const docTpl = $(\'docTpl\');\n  const docStage = $(\'docStage\');\n  const nodeInfo = new WeakMap();\n  let menuInfo = null;\n\n  function setStatus(msg, type) {\n    status.textContent = msg;\n    status.className = type || \'\';\n  }\n  const utf8Encoder = new TextEncoder();\n  function utf8Size(s) { return utf8Encoder.encode(s).length; }\n  function formatSize(bytes) {\n    if (bytes < 1024) return bytes + \' B\';\n    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + \' KB\';\n    return (bytes / (1024 * 1024)).toFixed(1) + \' MB\';\n  }\n\n  // ---------------- JSON 多标签文档 ----------------\n  // 每个标签拥有整套独立的 JSON 工作区：操作条、排序设置、编辑区、查找栏、树形预览\n  // （含展开状态与滚动位置）互不影响；切换标签只切换显示，不做共用状态搬运。\n  let docs = [];\n  let activeDocId = null;\n  let docSeq = 0;\n  let unnamedSeq = 0;\n\n  function activeDoc() {\n    return docs.find(function (d) { return d.id === activeDocId; }) || null;\n  }\n  function baseName(path) {\n    return String(path || \'\').split(/[\\\\/]/).pop() || \'未命名\';\n  }\n  function updateMeta(d) {\n    const t = d.el.input.value;\n    d.el.inputMeta.textContent = t.length + \' 字符 · \' + formatSize(utf8Size(t)) + \' · \' + (t ? t.split(\'\\n\').length : 0) + \' 行\';\n  }\n\n  // 从模板克隆一套独立的工作区 DOM，并绑定该标签自己的事件\n  function newDoc(opts) {\n    opts = opts || {};\n    const root = docTpl.content.firstElementChild.cloneNode(true);\n    const el = {};\n    root.querySelectorAll(\'[data-el]\').forEach(function (n) { el[n.getAttribute(\'data-el\')] = n; });\n    const d = {\n      id: \'doc\' + (++docSeq),\n      title: opts.title || (\'未命名 \' + (++unnamedSeq)),\n      filePath: opts.filePath || null,\n      root: root,\n      el: el,\n      treeRoot: null,\n      nodeHits: [],\n      nodeHitIndex: -1,\n      textHits: [],\n      textHitIndex: -1,\n      treeTimer: null,\n      scroll: { top: 0, left: 0, tree: 0 },\n      undo: [],\n      redo: [],\n      lastText: \'\',\n      lastCaret: { start: 0, end: 0, top: 0 },\n      composing: false,\n    };\n    docStage.appendChild(root);\n    bindDocEvents(d);\n    return d;\n  }\n\n  // ---------------- 编辑区撤销 / 重做（每个标签独立） ----------------\n  // 程序写回编辑区会清空 textarea 原生撤销栈，因此统一维护内容快照栈。\n  const UNDO_MAX_STEPS = 60;\n  const UNDO_MAX_CHARS = 8000000;\n  const UNDO_KIND_LABEL = {\n    format: \'格式化\', sortkeys: \'Key 排序\', sortarray: \'数组排序\', minify: \'压缩\',\n    clear: \'清空\', sample: \'载入示例\', open: \'打开文件\', input: \'输入\',\n  };\n\n  function captureCaret(d) {\n    const input = d.el.input;\n    d.lastCaret = {\n      start: input.selectionStart || 0,\n      end: input.selectionEnd || 0,\n      top: input.scrollTop || 0,\n    };\n  }\n  function syncContentState(d) {\n    d.lastText = d.el.input.value;\n    captureCaret(d);\n  }\n  function trimStacks(d) {\n    while (d.undo.length > UNDO_MAX_STEPS) d.undo.shift();\n    while (d.redo.length > UNDO_MAX_STEPS) d.redo.shift();\n    let total = 0;\n    for (let i = 0; i < d.undo.length; i++) total += d.undo[i].text.length;\n    while (d.undo.length > 1 && total > UNDO_MAX_CHARS) {\n      total -= d.undo.shift().text.length;\n    }\n  }\n  // 程序化修改编辑区之前调用：保存修改前的快照，并清空重做栈\n  function recordBefore(d, kind) {\n    captureCaret(d);\n    d.undo.push({\n      text: d.lastText,\n      caret: d.lastCaret,\n      kind: kind || \'\',\n      time: Date.now(),\n    });\n    d.redo = [];\n    trimStacks(d);\n  }\n  // 连续输入合并为一步，避免每敲一个字符都占一条撤销记录\n  function recordInput(d, force) {\n    const now = Date.now();\n    const top = d.undo.length ? d.undo[d.undo.length - 1] : null;\n    if (!force && top && top.kind === \'input\' && (top.composing || now - top.time < 700)) {\n      top.time = now;\n    } else {\n      captureCaret(d);\n      d.undo.push({\n        text: d.lastText,\n        caret: d.lastCaret,\n        kind: \'input\',\n        time: now,\n      });\n    }\n    d.redo = [];\n    trimStacks(d);\n  }\n  function restoreSnapshot(d, entry) {\n    const input = d.el.input;\n    input.value = entry.text;\n    if (entry.caret) {\n      const max = input.value.length;\n      const start = Math.min(entry.caret.start || 0, max);\n      const end = Math.min(entry.caret.end === undefined ? start : entry.caret.end, max);\n      try { input.setSelectionRange(start, end); } catch (e) {}\n      input.scrollTop = entry.caret.top || 0;\n    }\n    syncContentState(d);\n    updateMeta(d);\n    if (d.el.textFind.value) refreshTextFindOnEdit(d);\n    else renderInputHighlight(d);\n    renderTree(d);\n  }\n  function stepUndo(d, from, to, actionLabel) {\n    if (!from.length) return;\n    captureCaret(d);\n    const entry = from.pop();\n    to.push({ text: d.el.input.value, caret: d.lastCaret, kind: entry.kind, time: Date.now() });\n    restoreSnapshot(d, entry);\n    trimStacks(d);\n    const label = UNDO_KIND_LABEL[entry.kind] || \'编辑\';\n    setStatus(actionLabel + (label ? \'：\' + label : \'\'));\n  }\n  function undoDoc(d) { stepUndo(d, d.undo, d.redo, \'已撤销\'); }\n  function redoDoc(d) { stepUndo(d, d.redo, d.undo, \'已重做\'); }\n\n  function bindDocEvents(d) {\n    const el = d.el;\n\n    // 编辑区输入：记录撤销点，有查找词时重算命中（保留序号），否则仅同步高亮；树延迟刷新\n    el.input.addEventListener(\'input\', function () {\n      if (d.lastText !== el.input.value) {\n        recordInput(d);\n        syncContentState(d);\n      }\n      updateMeta(d);\n      if (el.textFind.value) refreshTextFindOnEdit(d);\n      else renderInputHighlight(d);\n      clearTimeout(d.treeTimer);\n      d.treeTimer = setTimeout(function () { renderTree(d); }, 400);\n    });\n    el.input.addEventListener(\'compositionstart\', function () {\n      recordInput(d, true);\n      const top = d.undo[d.undo.length - 1];\n      if (top) top.composing = true;\n    });\n    el.input.addEventListener(\'compositionend\', function () {\n      const top = d.undo[d.undo.length - 1];\n      if (top && top.kind === \'input\') { top.composing = false; top.time = Date.now(); }\n    });\n    el.input.addEventListener(\'select\', function () { if (document.activeElement === el.input) captureCaret(d); });\n    el.input.addEventListener(\'click\', function () { captureCaret(d); });\n    el.input.addEventListener(\'scroll\', function () { renderInputHighlight(d); });\n\n    // 文本查找\n    el.textFind.addEventListener(\'input\', function () { runTextFind(d); });\n    el.btnFindPrev.onclick = function () { gotoTextHit(d, d.textHitIndex - 1); };\n    el.btnFindNext.onclick = function () { gotoTextHit(d, d.textHitIndex + 1); };\n\n    // 切换排序方向：已填排序字段时直接按新方向重排，不用再点一次「数组排序」\n    el.sortDir.addEventListener(\'change\', function () {\n      if (el.sortKey.value.trim()) doSortArray();\n    });\n\n    // 树形预览工具栏\n    el.btnExpandAll.onclick = function () { setAllCollapsed(d, false); };\n    el.btnCollapseAll.onclick = function () { setAllCollapsed(d, true); };\n    el.btnRefreshTree.onclick = function () { renderTree(d); setStatus(\'树已刷新\', \'ok\'); };\n    el.treeSearch.addEventListener(\'input\', function () { applySearch(d, this.value); });\n    el.btnNodePrev.onclick = function () { gotoNodeHit(d, d.nodeHitIndex - 1); };\n    el.btnNodeNext.onclick = function () { gotoNodeHit(d, d.nodeHitIndex + 1); };\n\n    // 节点右键菜单\n    el.tree.addEventListener(\'contextmenu\', function (e) {\n      const row = e.target.closest ? e.target.closest(\'.tree-row\') : null;\n      if (!row) return;\n      e.preventDefault();\n      menuInfo = nodeInfo.get(row) || null;\n      if (!menuInfo) return;\n      const w = 170, h = 280;\n      ctxMenu.style.left = Math.min(e.clientX, window.innerWidth - w - 8) + \'px\';\n      ctxMenu.style.top = Math.min(e.clientY, window.innerHeight - h - 8) + \'px\';\n      ctxMenu.style.display = \'block\';\n    });\n\n    // 常驻操作条：格式化/压缩/排序走统一分发\n    d.root.querySelectorAll(\'[data-act]\').forEach(function (btn) {\n      btn.onclick = function () { dispatchAct(btn.getAttribute(\'data-act\')); };\n    });\n    el.btnCopy.onclick = async function () {\n      const content = el.input.value;\n      if (!content.trim()) { setStatus(\'没有可复制的 JSON\', \'error\'); return; }\n      await copyText(content);\n      setStatus(\'已复制到剪贴板\', \'ok\');\n    };\n    el.btnClear.onclick = function () {\n      if (!el.input.value) { setStatus(\'编辑区本来就是空的\'); return; }\n      recordBefore(d, \'clear\');\n      el.input.value = \'\';\n      el.textFind.value = \'\';\n      syncContentState(d);\n      updateMeta(d);\n      runTextFind(d);\n      renderTree(d);\n      setStatus(\'已清空\');\n    };\n  }\n\n  function showDoc(d) {\n    d.root.classList.add(\'active\');\n    // 隐藏时滚动位置会丢，显示后恢复\n    requestAnimationFrame(function () {\n      if (activeDocId !== d.id) return;\n      d.el.input.scrollTop = d.scroll.top;\n      d.el.input.scrollLeft = d.scroll.left;\n      d.el.tree.scrollTop = d.scroll.tree;\n      renderInputHighlight(d);\n    });\n  }\n  function hideDoc(d) {\n    d.scroll.top = d.el.input.scrollTop;\n    d.scroll.left = d.el.input.scrollLeft;\n    d.scroll.tree = d.el.tree.scrollTop;\n    d.root.classList.remove(\'active\');\n  }\n\n  function tabTitleTip(d) {\n    return d.title + (d.filePath ? \' — \' + d.filePath : \'\') + \'（双击可改名）\';\n  }\n  function beginRenameTab(id) {\n    const d = docs.find(function (x) { return x.id === id; });\n    if (!d) return;\n    const tab = $(\'docTabs\').querySelector(\'.doc-tab[data-doc-id="\' + id + \'"]\');\n    if (!tab) return;\n    const titleEl = tab.querySelector(\'.doc-title\');\n    if (!titleEl || titleEl.querySelector(\'input\')) return;\n    const input = document.createElement(\'input\');\n    input.type = \'text\';\n    input.className = \'doc-title-edit\';\n    input.value = d.title;\n    input.maxLength = 60;\n    titleEl.textContent = \'\';\n    titleEl.appendChild(input);\n    input.focus();\n    input.select();\n    let done = false;\n    function commit(ok) {\n      if (done) return;\n      done = true;\n      if (ok) {\n        const v = input.value.trim();\n        if (v && v !== d.title) {\n          d.title = v;\n          setStatus(\'标签已重命名为「\' + v + \'」\');\n        }\n      }\n      titleEl.textContent = d.title;\n      tab.title = tabTitleTip(d);\n    }\n    input.onclick = function (e) { e.stopPropagation(); };\n    input.ondblclick = function (e) { e.stopPropagation(); };\n    input.onkeydown = function (e) {\n      e.stopPropagation();\n      if (e.key === \'Enter\') { e.preventDefault(); commit(true); }\n      else if (e.key === \'Escape\') { e.preventDefault(); commit(false); }\n    };\n    input.onblur = function () { commit(true); };\n  }\n  function renderDocTabs() {\n    const bar = $(\'docTabs\');\n    bar.innerHTML = \'\';\n    docs.forEach(function (d) {\n      const tab = document.createElement(\'div\');\n      tab.className = \'doc-tab\' + (d.id === activeDocId ? \' active\' : \'\');\n      tab.setAttribute(\'data-doc-id\', String(d.id));\n      tab.title = tabTitleTip(d);\n      const title = document.createElement(\'span\');\n      title.className = \'doc-title\';\n      title.textContent = d.title;\n      tab.appendChild(title);\n      const x = document.createElement(\'span\');\n      x.className = \'doc-close\' + (docs.length <= 1 ? \' disabled\' : \'\');\n      x.textContent = \'×\';\n      x.title = \'关闭标签\';\n      x.onclick = function (e) { e.stopPropagation(); closeDoc(d.id); };\n      tab.appendChild(x);\n      tab.onclick = function () { switchDoc(d.id); };\n      title.ondblclick = function (e) { e.stopPropagation(); beginRenameTab(d.id); };\n      bar.appendChild(tab);\n    });\n    const ren = document.createElement(\'button\');\n    ren.type = \'button\';\n    ren.className = \'doc-tab-rename\';\n    ren.textContent = \'改名\';\n    ren.title = \'重命名当前标签（也可双击标签名）\';\n    ren.onclick = function () { beginRenameTab(activeDocId); };\n    bar.appendChild(ren);\n    const add = document.createElement(\'div\');\n    add.className = \'doc-tab-add\';\n    add.textContent = \'+\';\n    add.title = \'新建标签（Ctrl+T）\';\n    add.onclick = function () { createDoc(); setStatus(\'已新建标签\'); };\n    bar.appendChild(add);\n  }\n  function switchDoc(id) {\n    if (id === activeDocId) return;\n    const d = docs.find(function (x) { return x.id === id; });\n    if (!d) return;\n    const prev = activeDoc();\n    if (prev) hideDoc(prev);\n    activeDocId = id;\n    showDoc(d);\n    renderDocTabs();\n    closeMenus();\n  }\n  function createDoc(opts) {\n    opts = opts || {};\n    const prev = activeDoc();\n    if (prev) hideDoc(prev);\n    const d = newDoc(opts);\n    if (opts.content) d.el.input.value = opts.content;\n    docs.push(d);\n    activeDocId = d.id;\n    showDoc(d);\n    renderDocTabs();\n    updateMeta(d);\n    runTextFind(d);\n    renderTree(d);\n    return d;\n  }\n  function closeDoc(id) {\n    if (docs.length <= 1) return;\n    const idx = docs.findIndex(function (x) { return x.id === id; });\n    if (idx < 0) return;\n    const wasActive = id === activeDocId;\n    const d = docs[idx];\n    if (wasActive) hideDoc(d);\n    docs.splice(idx, 1);\n    d.root.remove();\n    if (wasActive) {\n      const next = docs[Math.min(idx, docs.length - 1)];\n      activeDocId = next.id;\n      showDoc(next);\n    }\n    renderDocTabs();\n    setStatus(\'已关闭标签\');\n  }\n  function escapeHtml(s) {\n    return String(s).replace(/&/g, \'&amp;\').replace(/</g, \'&lt;\').replace(/>/g, \'&gt;\');\n  }\n\n  // 处理结果直接写回该标签的编辑区；写回前保存撤销点。\n  function showResult(d, r, kind) {\n    if (!r || !d) return;\n    if (r.result !== d.el.input.value) recordBefore(d, kind);\n    d.el.input.value = r.result;\n    syncContentState(d);\n    updateMeta(d);\n    runTextFind(d);\n    renderTree(d);\n    setStatus(\'处理完成\', \'ok\');\n  }\n  async function call(method) {\n    const args = Array.prototype.slice.call(arguments, 1);\n    try {\n      const api = window.pywebview.api;\n      if (!api) { setStatus(\'后端尚未就绪\', \'error\'); return null; }\n      if (typeof api[method] !== \'function\') {\n        setStatus(\'后端方法不可用：\' + method + \'（请重启程序）\', \'error\'); return null;\n      }\n      const r = await api[method].apply(api, args);\n      if (!r || !r.ok) { setStatus((r && r.error) || \'处理失败\', \'error\'); return null; }\n      return r;\n    } catch (e) {\n      setStatus(\'调用失败：\' + e, \'error\'); return null;\n    }\n  }\n\n  function valueClass(v) {\n    if (v === null) return \'null\';\n    if (typeof v === \'string\') return \'string\';\n    if (typeof v === \'number\') return \'number\';\n    if (typeof v === \'boolean\') return \'boolean\';\n    return \'other\';\n  }\n  function displayValue(v) {\n    if (v === null) return \'null\';\n    if (typeof v === \'string\') return \'"\' + v.replace(/\\n/g, \'\\\\n\') + \'"\';\n    return String(v);\n  }\n  function pathString(path) {\n    let s = \'\';\n    for (const p of path) {\n      if (typeof p === \'number\') s += \'[\' + p + \']\';\n      else s += (s ? \'.\' : \'\') + p;\n    }\n    return s;\n  }\n\n  // 把路径里的数组下标换成 *，用于收集同路径节点\n  function pathPattern(path) {\n    return path.map(function (p) { return typeof p === \'number\' ? \'*\' : String(p); }).join(\'\\u0001\');\n  }\n  function collectByPattern(node, path, pattern, out) {\n    if (node === null || node === undefined) return;\n    // 先判命中再判类型：叶子节点（字符串/数字/布尔）也可能是目标，不能被 typeof 检查挡掉\n    if (path.length > 0 && pathPattern(path) === pattern) { out.push(node); return; }\n    if (typeof node !== \'object\') return;\n    for (const k of Object.keys(node)) {\n      const seg = Array.isArray(node) ? Number(k) : k;\n      collectByPattern(node[k], path.concat(seg), pattern, out);\n    }\n  }\n\n  function buildNode(key, value, path, parent, depth) {\n    const wrapper = document.createElement(\'div\');\n    wrapper.className = \'tree-node\';\n    const isContainer = value !== null && typeof value === \'object\';\n    const row = document.createElement(\'div\');\n    row.className = \'tree-row\' + (isContainer ? \' container\' : \'\');\n    row.style.paddingLeft = (8 + depth * 18) + \'px\';\n    nodeInfo.set(row, { key: key, value: value, path: path, parent: parent });\n\n    const toggle = document.createElement(\'span\');\n    toggle.className = \'tree-toggle\' + (isContainer ? \'\' : \' leaf\');\n    toggle.textContent = isContainer ? \'▼\' : \'·\';\n    row.appendChild(toggle);\n\n    const keySpan = document.createElement(\'span\');\n    keySpan.className = \'tree-key\';\n    keySpan.textContent = String(key) + \': \';\n    row.appendChild(keySpan);\n\n    if (isContainer) {\n      const isArray = Array.isArray(value);\n      const count = Object.keys(value).length;\n      const typeSpan = document.createElement(\'span\');\n      typeSpan.className = \'tree-type\';\n      typeSpan.textContent = (isArray ? \'Array\' : \'Object\') + \' (\' + count + \')\';\n      row.appendChild(typeSpan);\n      const children = document.createElement(\'div\');\n      children.className = \'tree-children\';\n      for (const k of Object.keys(value)) {\n        // 数组下标统一存为数字：pathString 才能输出 [1]、pathPattern 才能转成 * 收集同路径节点\n        const seg = Array.isArray(value) ? Number(k) : k;\n        children.appendChild(buildNode(k, value[k], path.concat(seg), value, depth + 1));\n      }\n      const doToggle = function (e) {\n        if (e && e.target === toggle) e.stopPropagation();\n        const collapsed = children.style.display === \'none\';\n        children.style.display = collapsed ? \'\' : \'none\';\n        toggle.textContent = collapsed ? \'▼\' : \'▶\';\n      };\n      row.onclick = doToggle;\n      toggle.onclick = doToggle;\n      wrapper.appendChild(row);\n      wrapper.appendChild(children);\n    } else {\n      const valSpan = document.createElement(\'span\');\n      valSpan.className = \'tree-value \' + valueClass(value);\n      valSpan.textContent = displayValue(value);\n      row.appendChild(valSpan);\n      wrapper.appendChild(row);\n    }\n    return wrapper;\n  }\n\n  function renderTree(d) {\n    const tree = d.el.tree;\n    const raw = d.el.input.value.trim();\n    d.treeRoot = null;\n    d.nodeHits = [];\n    d.nodeHitIndex = -1;\n    if (!raw) {\n      tree.innerHTML = \'<div class="empty" style="padding:12px">暂无内容，请在左侧输入 JSON</div>\';\n      d.el.treeMeta.textContent = \'0 节点\';\n      d.el.nodeCount.textContent = \'0/0\';\n      return;\n    }\n    let data;\n    try {\n      data = JSON.parse(raw);\n    } catch (e) {\n      tree.innerHTML = \'<div class="tree-error">JSON 解析失败：\' + escapeHtml(e.message) + \'</div>\';\n      d.el.treeMeta.textContent = \'0 节点\';\n      d.el.nodeCount.textContent = \'0/0\';\n      return;\n    }\n    tree.innerHTML = \'\';\n    d.treeRoot = data;\n    tree.appendChild(buildNode(\'root\', data, [], null, 0));\n    d.el.treeMeta.textContent = tree.querySelectorAll(\'.tree-row\').length + \' 节点\';\n    applySearch(d, d.el.treeSearch.value);\n  }\n\n  function setAllCollapsed(d, collapsed) {\n    const groups = d.el.tree.querySelectorAll(\'.tree-children\');\n    groups.forEach(function (g) { g.style.display = collapsed ? \'none\' : \'\'; });\n    const toggles = d.el.tree.querySelectorAll(\'.tree-toggle:not(.leaf)\');\n    toggles.forEach(function (t) { t.textContent = collapsed ? \'▶\' : \'▼\'; });\n  }\n\n  function applySearch(d, term) {\n    const tree = d.el.tree;\n    term = (term || \'\').trim().toLowerCase();\n    d.nodeHits = [];\n    d.nodeHitIndex = -1;\n    tree.querySelectorAll(\'.tree-row\').forEach(function (r) {\n      r.classList.remove(\'match\');\n      r.classList.remove(\'goto-match\');\n    });\n    if (!term) { d.el.nodeCount.textContent = \'0/0\'; return; }\n    tree.querySelectorAll(\'.tree-row\').forEach(function (r) {\n      if (r.textContent.toLowerCase().indexOf(term) === -1) return;\n      r.classList.add(\'match\');\n      d.nodeHits.push(r);\n      let p = r.parentElement;\n      while (p && p !== tree) {\n        if (p.classList && p.classList.contains(\'tree-children\')) {\n          p.style.display = \'\';\n          const pr = p.previousElementSibling;\n          if (pr) {\n            const t = pr.querySelector(\'.tree-toggle\');\n            if (t) t.textContent = \'▼\';\n          }\n        }\n        p = p.parentElement;\n      }\n    });\n    d.el.nodeCount.textContent = d.nodeHits.length ? \'1/\' + d.nodeHits.length : \'0/0\';\n    if (d.nodeHits.length) gotoNodeHit(d, 0);\n  }\n\n  function gotoNodeHit(d, i) {\n    if (!d.nodeHits.length) return;\n    d.nodeHits.forEach(function (r) { r.classList.remove(\'goto-match\'); });\n    d.nodeHitIndex = (i + d.nodeHits.length) % d.nodeHits.length;\n    const row = d.nodeHits[d.nodeHitIndex];\n    row.classList.add(\'goto-match\');\n    row.scrollIntoView({ block: \'center\' });\n    d.el.nodeCount.textContent = (d.nodeHitIndex + 1) + \'/\' + d.nodeHits.length;\n  }\n\n  // 计算每个字符的语法类别（key/string/number/boolean/null），供语法着色与查找高亮叠加使用\n  function syntaxClasses(text) {\n    const classes = new Array(text.length).fill(null);\n    const re = /("(?:\\\\u[a-zA-Z0-9]{4}|\\\\[^u]|[^\\\\"])*"(\\s*:)?|\\b(?:true|false)\\b|\\bnull\\b|-?\\d+(?:\\.\\d*)?(?:[eE][+\\-]?\\d+)?)/g;\n    let m;\n    while ((m = re.exec(text)) !== null) {\n      const token = m[1];\n      let cls = \'number\';\n      if (token.charAt(0) === \'"\') cls = /:$/.test(token) ? \'key\' : \'string\';\n      else if (/^(true|false)$/.test(token)) cls = \'boolean\';\n      else if (token === \'null\') cls = \'null\';\n      for (let i = m.index; i < m.index + token.length; i++) classes[i] = cls;\n    }\n    return classes;\n  }\n\n  // 编辑区高亮层：JSON 语法着色 + 查找命中色块精准叠加。\n  // 按「语法类 + 是否命中 + 是否当前项」把文本切成连续片段分别包裹，避免 <mark> 破坏 <span> 结构。\n  function renderInputHighlight(d) {\n    const layer = d.el.inputHighlight;\n    const input = d.el.input;\n    if (!layer) return;\n    const text = input.value;\n    if (!text) { layer.innerHTML = \'\\u200b\'; layer.style.transform = \'translate(\' + (-input.scrollLeft) + \'px,\' + (-input.scrollTop) + \'px)\'; return; }\n\n    const classes = syntaxClasses(text);\n    const termLen = d.el.textFind.value.length;\n    const marked = new Array(text.length).fill(-1);\n    for (let i = 0; i < d.textHits.length; i++) {\n      for (let p = d.textHits[i]; p < d.textHits[i] + termLen && p < text.length; p++) marked[p] = i;\n    }\n\n    let html = \'\', start = 0;\n    while (start < text.length) {\n      const cls = classes[start], hit = marked[start];\n      let end = start + 1;\n      while (end < text.length && classes[end] === cls && marked[end] === hit) end++;\n      let piece = escapeHtml(text.slice(start, end));\n      if (hit >= 0) piece = \'<mark\' + (hit === d.textHitIndex ? \' class="current"\' : \'\') + \'>\' + piece + \'</mark>\';\n      if (cls) piece = \'<span class="\' + cls + \'">\' + piece + \'</span>\';\n      html += piece;\n      start = end;\n    }\n    layer.innerHTML = html + \'\\u200b\';\n    layer.style.transform = \'translate(\' + (-input.scrollLeft) + \'px,\' + (-input.scrollTop) + \'px)\';\n  }\n\n  function computeTextHits(d) {\n    const term = d.el.textFind.value.toLowerCase();\n    const hay = d.el.input.value.toLowerCase();\n    d.textHits = [];\n    if (term) {\n      let from = 0;\n      while (from <= hay.length) {\n        const pos = hay.indexOf(term, from);\n        if (pos === -1) break;\n        d.textHits.push(pos);\n        from = pos + Math.max(term.length, 1);\n      }\n    }\n  }\n\n  function runTextFind(d) {\n    computeTextHits(d);\n    d.textHitIndex = d.textHits.length ? 0 : -1;\n    d.el.findCount.textContent = d.textHits.length ? \'1/\' + d.textHits.length : \'0/0\';\n    if (d.textHits.length) gotoTextHit(d, 0);\n    else renderInputHighlight(d);\n  }\n\n  // 编辑 JSON 时重算命中但保留当前命中序号，不滚动、不抢焦点，保证可连续输入\n  function refreshTextFindOnEdit(d) {\n    computeTextHits(d);\n    if (!d.textHits.length) d.textHitIndex = -1;\n    else d.textHitIndex = Math.max(0, Math.min(d.textHitIndex < 0 ? 0 : d.textHitIndex, d.textHits.length - 1));\n    d.el.findCount.textContent = d.textHits.length ? (d.textHitIndex + 1) + \'/\' + d.textHits.length : \'0/0\';\n    renderInputHighlight(d);\n  }\n\n  function gotoTextHit(d, i) {\n    if (!d.textHits.length) return;\n    const input = d.el.input;\n    d.textHitIndex = (i + d.textHits.length) % d.textHits.length;\n    renderInputHighlight(d);\n    // 只滚动、不 focus / setSelectionRange —— 焦点必须留在查找框，保证可连续输入\n    const start = d.textHits[d.textHitIndex];\n    const line = input.value.slice(0, start).split(\'\\n\').length - 1;\n    input.scrollTop = Math.max(0, line * 20 - input.clientHeight / 2);\n    d.el.findCount.textContent = (d.textHitIndex + 1) + \'/\' + d.textHits.length;\n  }\n\n  async function copyText(s) {\n    try {\n      await navigator.clipboard.writeText(s);\n    } catch (e) {\n      const ta = document.createElement(\'textarea\');\n      ta.value = s; ta.style.position = \'fixed\'; ta.style.opacity = \'0\';\n      document.body.appendChild(ta); ta.select();\n      document.execCommand(\'copy\'); document.body.removeChild(ta);\n    }\n  }\n\n  function scalarValue(v) {\n    if (v === null) return \'null\';\n    if (typeof v === \'object\') return JSON.stringify(v);\n    return String(v);\n  }\n\n  async function doMenuAction(action) {\n    if (!menuInfo) return;\n    const key = menuInfo.key, value = menuInfo.value;\n    const path = menuInfo.path;\n    const d = activeDoc();\n    let out = \'\';\n    switch (action) {\n      case \'key\': out = String(key); break;\n      case \'value\': out = scalarValue(value); break;\n      case \'path\': out = path.length ? pathString(path) : String(key); break;\n      case \'content\': out = JSON.stringify(value); break;\n      case \'keyvalue\': out = String(key) + \' : \' + JSON.stringify(value); break;\n      case \'mapvalue\': out = String(key) + \'=\' + scalarValue(value); break;\n      case \'samepath\': {\n        const found = [];\n        if (d && d.treeRoot !== null) {\n          collectByPattern(d.treeRoot, [], pathPattern(path), found);\n        }\n        out = found.map(scalarValue).join(\'\\n\');\n        break;\n      }\n      case \'pretty\': out = JSON.stringify(value, null, 2); break;\n    }\n    await copyText(out);\n    setStatus(\'已复制：\' + action, \'ok\');\n  }\n\n  ctxMenu.addEventListener(\'click\', function (e) {\n    const item = e.target.closest ? e.target.closest(\'.item\') : null;\n    if (!item) return;\n    const action = item.getAttribute(\'data-action\');\n    ctxMenu.style.display = \'none\';\n    doMenuAction(action);\n  });\n\n  document.addEventListener(\'click\', function (e) {\n    if (ctxMenu.style.display === \'block\' && !ctxMenu.contains(e.target)) {\n      ctxMenu.style.display = \'none\';\n    }\n  });\n\n  const aboutModal = $(\'aboutModal\');\n  function openAbout() { aboutModal.classList.add(\'open\'); }\n  function closeAbout() { aboutModal.classList.remove(\'open\'); }\n  $(\'btnAboutClose\').onclick = closeAbout;\n  aboutModal.onclick = function (e) { if (e.target === aboutModal) closeAbout(); };\n  document.addEventListener(\'keydown\', function (e) {\n    if (e.key === \'Escape\' && aboutModal.classList.contains(\'open\')) closeAbout();\n  });\n\n  async function doFormat() {\n    const d = activeDoc(); if (!d) return;\n    showResult(d, await call(\'format\', d.el.input.value, false, parseInt(d.el.indent.value, 10)), \'format\');\n  }\n  async function doSortKeys() {\n    const d = activeDoc(); if (!d) return;\n    showResult(d, await call(\'format\', d.el.input.value, true, parseInt(d.el.indent.value, 10)), \'sortkeys\');\n  }\n  async function doSortArray() {\n    const d = activeDoc(); if (!d) return;\n    const key = d.el.sortKey.value.trim();\n    const r = await call(\'sort_arrays\', d.el.input.value, key,\n      d.el.sortDir.value === \'desc\', d.el.arrAlsoSort.checked, parseInt(d.el.indent.value, 10));\n    if (!r) return;\n    showResult(d, r, \'sortarray\');\n    const used = r.sort_key || key;\n    const note = (used !== key) ? \'（已按元素内字段「\' + used + \'」计算，自动忽略外层数组路径）\' : \'\';\n    setStatus(\'已按「\' + used + \'」排序：\' + r.sorted_arrays + \' 个数组 / \' + r.sorted_items + \' 个元素\' + note, \'ok\');\n  }\n  async function doMinify() {\n    const d = activeDoc(); if (!d) return;\n    showResult(d, await call(\'minify\', d.el.input.value, false), \'minify\');\n  }\n  async function openFile() {\n    const r = await call(\'open_file\');\n    if (r && r.content !== undefined) {\n      const cur = activeDoc();\n      const name = baseName(r.path);\n      // 当前还是空白的新标签时直接复用它；否则新开标签承载该文件\n      if (cur && !cur.filePath && !cur.el.input.value && !cur.el.textFind.value) {\n        cur.title = name;\n        cur.filePath = r.path;\n        recordBefore(cur, \'open\');\n        cur.el.input.value = r.content;\n        cur.el.textFind.value = \'\';\n        cur.el.treeSearch.value = \'\';\n        syncContentState(cur);\n        updateMeta(cur);\n        runTextFind(cur);\n        renderTree(cur);\n        cur.el.input.scrollTop = 0;\n        cur.el.input.scrollLeft = 0;\n        cur.el.tree.scrollTop = 0;\n        cur.scroll = { top: 0, left: 0, tree: 0 };\n        renderDocTabs();\n      } else {\n        createDoc({ title: name, content: r.content, filePath: r.path });\n      }\n      setStatus(\'已打开 \' + r.path, \'ok\');\n    }\n  }\n  async function saveJson() {\n    const d = activeDoc(); if (!d) return;\n    const content = d.el.input.value;\n    if (!content.trim()) { setStatus(\'没有可保存的 JSON\', \'error\'); return; }\n    const r = await call(\'save_file\', content);\n    if (r) {\n      d.title = baseName(r.path);\n      d.filePath = r.path;\n      renderDocTabs();\n      setStatus(\'已保存 \' + r.path, \'ok\');\n    }\n  }\n  function loadSample() {\n    const d = activeDoc(); if (!d) return;\n    recordBefore(d, \'sample\');\n    d.el.input.value = JSON.stringify({\n      zebra: 3,\n      alpha: { zeta: 1, "10": "ten", beta: [3, 1, 2] },\n      items: [\n        { id: 3, name: "Charlie", user: { id: 2, name: "Zed" } },\n        { id: 1, name: "Alpha", user: { id: 9, name: "Bob" } },\n        { id: 2, name: "Bravo", user: { id: 1, name: "Amy" } }\n      ],\n      "2key": "数字键排在字母后",\n      enabled: true\n    }, null, 2);\n    syncContentState(d);\n    updateMeta(d);\n    runTextFind(d);\n    renderTree(d);\n    setStatus(\'示例已载入\', \'ok\');\n  }\n\n  // 头部菜单：文件（下拉）/ JSON、加密（模块切换）/ 关于（弹窗）\n  function closeMenus() {\n    $(\'menuFile\').classList.remove(\'open\');\n  }\n  // 统一动作分发：文件菜单项与 JSON 常驻按钮条共用\n  function dispatchAct(act) {\n    if (act === \'open\') openFile();\n    else if (act === \'sample\') loadSample();\n    else if (act === \'save\') saveJson();\n    else if (act === \'format\') doFormat();\n    else if (act === \'minify\') doMinify();\n    else if (act === \'sortkeys\') doSortKeys();\n    else if (act === \'sortarray\') doSortArray();\n  }\n  // 文件下拉菜单\n  $(\'menuFileLabel\').onclick = function (e) {\n    e.stopPropagation();\n    const wasOpen = $(\'menuFile\').classList.contains(\'open\');\n    closeMenus();\n    if (!wasOpen) $(\'menuFile\').classList.add(\'open\');\n  };\n  $(\'menuFile\').querySelectorAll(\'.menu-item\').forEach(function (item) {\n    item.onclick = function (e) {\n      e.stopPropagation();\n      closeMenus();\n      dispatchAct(item.getAttribute(\'data-act\'));\n    };\n  });\n  // 模块切换：JSON / 加密\n  const moduleLabels = document.querySelectorAll(\'.module-switch\');\n  function switchWorkspace(wsId, label) {\n    document.querySelectorAll(\'.workspace\').forEach(function (w) { w.classList.remove(\'active\'); });\n    $(wsId).classList.add(\'active\');\n    moduleLabels.forEach(function (l) { l.classList.toggle(\'active\', l === label); });\n    closeMenus();\n  }\n  moduleLabels.forEach(function (label) {\n    label.onclick = function (e) {\n      e.stopPropagation();\n      switchWorkspace(label.getAttribute(\'data-ws\'), label);\n    };\n  });\n  $(\'menuAboutLabel\').onclick = function (e) {\n    e.stopPropagation();\n    closeMenus();\n    openAbout();\n  };\n  document.addEventListener(\'click\', function (e) {\n    if ($(\'menuFile\').classList.contains(\'open\') && !$(\'menuFile\').contains(e.target)) closeMenus();\n  });\n\n  // ---------------- 加密模块 ----------------\n  function cryptoMsg(id, text, ok) {\n    const el = $(id);\n    el.textContent = text || \'\';\n    el.className = \'crypto-hint\' + (ok === true ? \' crypto-result-ok\' : ok === false ? \' crypto-result-bad\' : \'\');\n  }\n  async function cryptoCall(action, params, outId, msgId, fmtKey) {\n    const r = await call(\'crypto\', action, params);\n    if (!r) return null;\n    if (msgId) cryptoMsg(msgId, \'完成\', true);\n    return r;\n  }\n  // Tab 切换\n  function activateCryptoTab(tabId) {\n    if (!tabId) return;\n    document.querySelectorAll(\'.crypto-tab\').forEach(function (t) {\n      t.classList.toggle(\'active\', t.getAttribute(\'data-tab\') === tabId);\n    });\n    document.querySelectorAll(\'.crypto-panel\').forEach(function (p) { p.classList.remove(\'active\'); });\n    if ($(tabId)) $(tabId).classList.add(\'active\');\n  }\n  function currentCryptoTab() {\n    const active = document.querySelector(\'.crypto-tab.active\');\n    return active ? active.getAttribute(\'data-tab\') : \'tabDigest\';\n  }\n  document.querySelectorAll(\'.crypto-tab\').forEach(function (tab) {\n    tab.onclick = function () { activateCryptoTab(tab.getAttribute(\'data-tab\')); };\n  });\n\n  // 摘要\n  $(\'dgRun\').onclick = async function () {\n    const r = await call(\'crypto\', \'digest\', {\n      algo: $(\'dgAlgo\').value, text: $(\'dgInput\').value,\n      in_fmt: $(\'dgInFmt\').value, out_fmt: $(\'dgOutFmt\').value,\n    });\n    if (!r) return;\n    $(\'dgOutput\').value = r.result;\n    cryptoMsg(\'dgMsg\', \'摘要已计算\', true);\n  };\n  $(\'dgCopy\').onclick = async function () {\n    if (!$(\'dgOutput\').value) { cryptoMsg(\'dgMsg\', \'没有可复制的结果\', false); return; }\n    await copyText($(\'dgOutput\').value);\n    cryptoMsg(\'dgMsg\', \'已复制\', true);\n  };\n\n  // 对称加密\n  // 各算法：密钥长度（字节，0 表示多值可选）、IV 长度（字节）\n  const SY_SPECS = {\n    aes:  { key: [16, 24, 32], iv: 16, hint: \'AES 密钥 16/24/32 字节\' },\n    sm4:  { key: [16],         iv: 16, hint: \'SM4 密钥 16 字节\' },\n    des:  { key: [8],          iv: 8,  hint: \'DES 密钥 8 字节\' },\n    \'3des\':{ key: [16, 24],    iv: 8,  hint: \'3DES 密钥 16/24 字节\' },\n  };\n  function syModeChanged() {\n    const isJasypt = $(\'syAlgo\').value === \'jasypt\';\n    $(\'syIvRow\').style.display = (!isJasypt && $(\'syMode\').value === \'cbc\') ? \'\' : \'none\';\n  }\n  const FMT_LABEL = { hex: \'Hex\', text: \'文本\', base64: \'Base64\' };\n  function syAlgoChanged() {\n    const algo = $(\'syAlgo\').value;\n    const isJasypt = algo === \'jasypt\';\n    // Jasypt 是口令派生的对称加密，不需要模式 / IV / 密钥格式 / 随机密钥\n    $(\'syModeLabel\').style.display = isJasypt ? \'none\' : \'\';\n    $(\'syMode\').style.display = isJasypt ? \'none\' : \'\';\n    $(\'syInLabel\').style.display = isJasypt ? \'none\' : \'\';\n    $(\'syInFmt\').style.display = isJasypt ? \'none\' : \'\';\n    $(\'syJasyptRow\').style.display = isJasypt ? \'\' : \'none\';\n    $(\'syJasyptAlgoLabel\').style.display = isJasypt ? \'\' : \'none\';\n    $(\'syJasyptAlgo\').style.display = isJasypt ? \'\' : \'none\';\n    $(\'syKeyLabel\').textContent = isJasypt ? \'口令\' : \'密钥\';\n    $(\'syKeyFmt\').style.display = isJasypt ? \'none\' : \'\';\n    $(\'syKeyTrim\').style.display = isJasypt ? \'none\' : \'\';\n    $(\'syRandomKey\').style.display = isJasypt ? \'none\' : \'\';\n    syModeChanged();\n    if (isJasypt) {\n      const suite = $(\'syJasyptAlgo\').value;\n      const iters = parseInt($(\'syIter\').value, 10) || 1000;\n      $(\'syKey\').placeholder = \'Jasypt 主密码（jasypt.encryptor.password）\';\n      if (/^PBEWITHMD5ANDDES$/i.test(suite)) {\n        $(\'syMsg\').textContent = \'Jasypt PBEWithMD5AndDES：PBKDF1-MD5（\' + iters +\n          \' 次）派生 16 字节（前 8 字节 DES 密钥 / 后 8 字节 IV），DES-CBC，随机 8 字节盐前置，密文为 Base64。方案须与项目 jasypt.encryptor.algorithm 一致。\';\n      } else {\n        const hashM = (suite.match(/HMAC(SHA\\d+)/) || [])[1] || \'SHA512\';\n        const bitsM = (suite.match(/AES_(\\d+)/) || [])[1] || \'256\';\n        $(\'syMsg\').textContent = \'Jasypt \' + suite + \'：PBKDF2-HMAC-\' + hashM + \'（\' + iters +\n          \' 次）派生密钥 + AES-\' + bitsM +\n          \'-CBC，随机盐/IV，密文为 Base64。方案须与项目 jasypt.encryptor.algorithm 一致。\';\n      }\n      $(\'syMsg\').className = \'crypto-hint\';\n      return;\n    }\n    const spec = SY_SPECS[algo] || SY_SPECS.aes;\n    const kf = FMT_LABEL[$(\'syKeyFmt\').value] || \'Hex\';\n    const vf = FMT_LABEL[$(\'syIvFmt\').value] || \'Hex\';\n    $(\'syKey\').placeholder = spec.key.join(\'/\') + \' 字节密钥（\' + kf + \'）\';\n    $(\'syIv\').placeholder = spec.iv + \' 字节 IV（\' + vf + \'），ECB 模式不需填\';\n    $(\'syMsg\').textContent = spec.hint + \'，IV \' + spec.iv + \' 字节（CBC）；密钥/IV 格式见右侧下拉，超长密钥可切「超长取前N位」兼容 Java DESede。PKCS#7 填充。\';\n    $(\'syMsg\').className = \'crypto-hint\';\n  }\n  $(\'syMode\').onchange = syModeChanged;\n  $(\'syAlgo\').onchange = syAlgoChanged;\n  $(\'syJasyptAlgo\').onchange = syAlgoChanged;\n  $(\'syKeyFmt\').onchange = syAlgoChanged;\n  $(\'syIvFmt\').onchange = syAlgoChanged;\n  $(\'syIter\').onchange = syAlgoChanged;\n  syModeChanged();\n  syAlgoChanged();\n  $(\'syRun\').onclick = async function () {\n    let action = \'symmetric\', params;\n    if ($(\'syAlgo\').value === \'jasypt\') {\n      action = \'jasypt\';\n      params = {\n        op: $(\'syOp\').value, text: $(\'syInput\').value,\n        password: $(\'syKey\').value.trim(),\n        iterations: parseInt($(\'syIter\').value, 10) || 1000,\n        out_fmt: $(\'syOutFmt\').value,\n        algorithm: $(\'syJasyptAlgo\').value,\n      };\n    } else {\n      params = {\n        op: $(\'syOp\').value, algo: $(\'syAlgo\').value, text: $(\'syInput\').value,\n        key: $(\'syKey\').value.trim(), iv: $(\'syIv\').value.trim(), mode: $(\'syMode\').value,\n        in_fmt: $(\'syInFmt\').value, out_fmt: $(\'syOutFmt\').value,\n        key_fmt: $(\'syKeyFmt\').value, iv_fmt: $(\'syIvFmt\').value,\n        key_trim: $(\'syKeyTrim\').value === \'trim\',\n      };\n    }\n    const r = await call(\'crypto\', action, params);\n    if (!r) return;\n    $(\'syOutput\').value = r.result;\n    cryptoMsg(\'syMsg\', ($(\'syOp\').value === \'encrypt\' ? \'加密\' : \'解密\') + \'完成\', true);\n  };\n  $(\'syRandomKey\').onclick = function () {\n    function randHex(bytes) {\n      const a = new Uint8Array(bytes);\n      (window.crypto || window.msCrypto).getRandomValues(a);\n      return Array.from(a).map(function (b) { return (\'0\' + b.toString(16)).slice(-2); }).join(\'\');\n    }\n    const spec = SY_SPECS[$(\'syAlgo\').value] || SY_SPECS.aes;\n    const keyLen = spec.key[spec.key.length - 1];  // 取最长合法长度\n    $(\'syKey\').value = randHex(keyLen);\n    $(\'syIv\').value = randHex(spec.iv);\n    cryptoMsg(\'syMsg\', \'已生成随机密钥与 IV\', true);\n  };\n  $(\'syCopy\').onclick = async function () {\n    if (!$(\'syOutput\').value) { cryptoMsg(\'syMsg\', \'没有可复制的结果\', false); return; }\n    await copyText($(\'syOutput\').value);\n    cryptoMsg(\'syMsg\', \'已复制\', true);\n  };\n\n  // 非对称加密\n  function asAlgoChanged() {\n    const algo = $(\'asAlgo\').value;\n    const isRsa = algo === \'rsa\';\n    const opSel = $(\'asOp\');\n    const prevOp = opSel.value;\n    // RSA 的「私钥加密 / 公钥解密」对应 Druid ConfigTools 那类 Java 配置加密\n    opSel.innerHTML = isRsa\n      ? \'<option value="encrypt">公钥加密</option><option value="priv_encrypt">私钥加密</option>\' +\n        \'<option value="pub_decrypt">公钥解密</option><option value="decrypt">私钥解密</option>\' +\n        \'<option value="sign">私钥签名</option><option value="verify">公钥验签</option>\'\n      : \'<option value="encrypt">公钥加密</option><option value="decrypt">私钥解密</option>\' +\n        \'<option value="sign">私钥签名</option><option value="verify">公钥验签</option>\';\n    if (Array.prototype.some.call(opSel.options, function (o) { return o.value === prevOp; })) opSel.value = prevOp;\n    $(\'asBitsRow\').style.display = isRsa ? \'\' : \'none\';\n    $(\'asPub\').placeholder = isRsa\n      ? \'RSA 公钥（PEM 或 Base64 DER，公钥解密时用于解密）\'\n      : \'SM2 公钥（Hex，128 字符）\';\n    $(\'asPriv\').placeholder = isRsa\n      ? \'RSA 私钥（PEM 或 Base64 DER，私钥加密时用于加密）\'\n      : \'SM2 私钥（Hex，32 字节）\';\n    $(\'asMsg\').textContent = isRsa\n      ? \'「私钥加密 / 公钥解密」用于 ConfigTools 类 Java 配置加密，密钥填 PEM 或 Base64 DER 均可（自动识别），密文为 Base64。\'\n      : \'\';\n    $(\'asMsg\').className = \'crypto-hint\';\n  }\n  $(\'asAlgo\').onchange = asAlgoChanged;\n  asAlgoChanged();\n  $(\'asGenKey\').onclick = async function () {\n    const action = $(\'asAlgo\').value === \'rsa\' ? \'rsa_keygen\' : \'sm2_keygen\';\n    const params = action === \'rsa_keygen\' ? { bits: parseInt($(\'asBits\').value, 10) } : {};\n    const r = await call(\'crypto\', action, params);\n    if (!r) return;\n    $(\'asPub\').value = r.public;\n    $(\'asPriv\').value = r.private;\n    cryptoMsg(\'asMsg\', \'密钥对已生成\', true);\n  };\n  $(\'asRun\').onclick = async function () {\n    const algo = $(\'asAlgo\').value;\n    const op = $(\'asOp\').value;\n    const pub = $(\'asPub\').value.trim();\n    const priv = $(\'asPriv\').value.trim();\n    const text = $(\'asInput\').value;\n    let action, params;\n    if (op === \'priv_encrypt\' || op === \'pub_decrypt\') {\n      // 私钥加密 / 公钥解密（ConfigTools 类 Java 配置加密），密钥自动识别 PEM / Base64 DER\n      const key = op === \'priv_encrypt\' ? priv : pub;\n      const keyFmt = /-----BEGIN/.test(key) ? \'pem\' : \'base64\';\n      action = \'java_rsa\';\n      params = { op: op === \'priv_encrypt\' ? \'encrypt\' : \'decrypt\', text: text,\n                 key: key, key_fmt: keyFmt, in_fmt: \'text\',\n                 out_fmt: op === \'priv_encrypt\' ? \'base64\' : \'text\' };\n    } else if (algo === \'rsa\') {\n      if (op === \'encrypt\' || op === \'decrypt\') {\n        action = \'rsa_crypt\';\n        params = { op: op, text: text, key: op === \'encrypt\' ? pub : priv,\n                   in_fmt: op === \'encrypt\' ? \'text\' : \'hex\', out_fmt: \'hex\' };\n      } else if (op === \'sign\') {\n        action = \'rsa_sign\'; params = { text: text, priv: priv };\n      } else {\n        action = \'rsa_verify\'; params = { text: text, sig: $(\'asOutput\').value.trim(), pub: pub };\n      }\n    } else { // sm2\n      if (op === \'encrypt\' || op === \'decrypt\') {\n        action = \'sm2_crypt\';\n        params = { op: op, text: text, key: priv, pub: pub,\n                   in_fmt: op === \'encrypt\' ? \'text\' : \'hex\', out_fmt: \'hex\' };\n      } else if (op === \'sign\') {\n        action = \'sm2_sign\'; params = { text: text, priv: priv, pub: pub };\n      } else {\n        action = \'sm2_verify\'; params = { text: text, sig: $(\'asOutput\').value.trim(), pub: pub };\n      }\n    }\n    const r = await call(\'crypto\', action, params);\n    if (!r) return;\n    if (action.indexOf(\'verify\') >= 0) {\n      cryptoMsg(\'asMsg\', r.verified ? \'验签通过 ✓\' : \'验签失败 ✗\', r.verified);\n    } else {\n      $(\'asOutput\').value = r.result;\n      cryptoMsg(\'asMsg\', \'执行完成\', true);\n    }\n  };\n  $(\'asSwap\').onclick = async function () {\n    if (!$(\'asOutput\').value) { cryptoMsg(\'asMsg\', \'没有可复制的结果\', false); return; }\n    await copyText($(\'asOutput\').value);\n    cryptoMsg(\'asMsg\', \'已复制结果\', true);\n  };\n\n  // ---------------- 项目预设 ----------------\n  // 保存的是「算法与参数」（含密钥/IV），不保存输入与输出文本。\n  const PRESET_FIELDS = [\n    \'dgAlgo\', \'dgInFmt\', \'dgOutFmt\',\n    \'syAlgo\', \'syOp\', \'syMode\', \'syInFmt\', \'syOutFmt\', \'syKeyFmt\', \'syIvFmt\', \'syKeyTrim\', \'syKey\', \'syIv\',\n    \'syIter\', \'syJasyptAlgo\',\n    \'asAlgo\', \'asOp\', \'asBits\', \'asPub\', \'asPriv\',\n  ];\n  let presetList = [];\n\n  // 退出确认：把「预设参数是否有未保存修改」实时同步给后端\n  let exitSyncTimer = null;\n  function syncExitState(dirty) {\n    const api = window.pywebview && window.pywebview.api;\n    if (!api || typeof api.exit_state !== \'function\') return;\n    try {\n      api.exit_state(dirty, dirty ? presetList : null);\n    } catch (e) { /* 后端未就绪时忽略 */ }\n  }\n  function markExitDirty() {\n    clearTimeout(exitSyncTimer);\n    exitSyncTimer = setTimeout(function () { syncExitState(true); }, 120);\n  }\n  function markExitClean() {\n    clearTimeout(exitSyncTimer);\n    syncExitState(false);\n  }\n  PRESET_FIELDS.forEach(function (id) {\n    const el = $(id);\n    if (el) {\n      el.addEventListener(\'input\', markExitDirty);\n      el.addEventListener(\'change\', markExitDirty);\n    }\n  });\n\n  function presetMsg(text, ok) {\n    const el = $(\'presetMsg\');\n    el.textContent = text || \'\';\n    el.className = \'preset-msg crypto-hint\' + (ok === true ? \' crypto-result-ok\' : ok === false ? \' crypto-result-bad\' : \'\');\n  }\n  function collectPresetConfig() {\n    const cfg = {};\n    PRESET_FIELDS.forEach(function (id) { cfg[id] = $(id).value; });\n    cfg._tab = currentCryptoTab();  // 记住保存时所在的加密页签\n    return cfg;\n  }\n  function applyPresetConfig(cfg) {\n    // 兼容早期「Java 配置」页签存的预设：把 jv* 字段映射到所属分类\n    if (cfg._tab === \'tabJava\' || cfg.jvSource) {\n      if (cfg.jvSource === \'jasypt\') {\n        cfg.syAlgo = \'jasypt\';\n        cfg.syKey = cfg.jvKey;\n        cfg.syIter = cfg.jvIter;\n        cfg.syOutFmt = cfg.jvOutFmt;\n      } else if (cfg.jvSource === \'druid\' || cfg.jvSource === \'datasource\') {\n        cfg.asAlgo = \'rsa\';\n        // 早期单一密钥框：放进对应公/私钥框，操作映射到 RSA 的两个选项\n        cfg.asOp = cfg.jvOp === \'encrypt\' ? \'priv_encrypt\' : \'pub_decrypt\';\n        cfg.asPub = cfg.jvKey;\n        cfg.asPriv = cfg.jvKey;\n      }\n    }\n    // 兼容上一版 druid / datasource 算法选项：映射到 RSA + 私钥加密/公钥解密\n    if (cfg.asAlgo === \'druid\' || cfg.asAlgo === \'datasource\') {\n      cfg.asAlgo = \'rsa\';\n      cfg.asOp = cfg.asOp === \'encrypt\' ? \'priv_encrypt\' : \'pub_decrypt\';\n    }\n    PRESET_FIELDS.forEach(function (id) {\n      if (Object.prototype.hasOwnProperty.call(cfg, id)) $(id).value = cfg[id];\n    });\n    syModeChanged();\n    syAlgoChanged();\n    asAlgoChanged();\n    // 跳回保存时所在的页签；旧预设没有 _tab 时按「非默认参数」推断\n    let tab = cfg._tab;\n    if (tab === \'tabJava\') tab = null;  // 该页签已取消，按字段重新推断\n    if (!tab) {\n      const syTouched = (cfg.syAlgo && cfg.syAlgo === \'jasypt\') ||\n        !!(cfg.syKey || cfg.syIv) ||\n        (cfg.syAlgo && cfg.syAlgo !== \'aes\') ||\n        (cfg.syOp && cfg.syOp !== \'encrypt\') ||\n        (cfg.syMode && cfg.syMode !== \'cbc\') ||\n        (cfg.syOutFmt && cfg.syOutFmt !== \'hex\');\n      const asTouched = (cfg.asOp && (cfg.asOp === \'priv_encrypt\' || cfg.asOp === \'pub_decrypt\')) ||\n        !!(cfg.asPub || cfg.asPriv) ||\n        (cfg.asAlgo && cfg.asAlgo !== \'rsa\') ||\n        (cfg.asOp && cfg.asOp !== \'encrypt\');\n      if (syTouched) tab = \'tabSymmetric\';\n      else if (asTouched) tab = \'tabAsymmetric\';\n      else tab = \'tabDigest\';\n    }\n    activateCryptoTab(tab);\n  }\n  function renderPresetOptions(keepName) {\n    const sel = $(\'presetSel\');\n    const prev = keepName || sel.value;\n    sel.innerHTML = \'<option value="">— 未选择项目 —</option>\';\n    presetList.forEach(function (p) {\n      const opt = document.createElement(\'option\');\n      opt.value = p.name;\n      opt.textContent = p.name;\n      sel.appendChild(opt);\n    });\n    if (prev && presetList.some(function (p) { return p.name === prev; })) sel.value = prev;\n  }\n  async function loadPresets() {\n    const r = await call(\'config\', \'load\');\n    if (!r) return;\n    presetList = Array.isArray(r.presets) ? r.presets : [];\n    renderPresetOptions();\n    renderNoteView();\n    if (!presetList.length) presetMsg(\'暂无项目预设，填写名称后点「保存当前参数」\', null);\n  }\n  async function savePreset() {\n    let name = $(\'presetName\').value.trim() || $(\'presetSel\').value;\n    if (!name) { presetMsg(\'请填写项目名称\', false); return; }\n    const cfg = collectPresetConfig();\n    const exist = presetList.findIndex(function (p) { return p.name === name; });\n    const note = exist >= 0 ? (presetList[exist].note || \'\') : \'\';\n    const item = { name: name, note: note, config: cfg, updated: new Date().toLocaleString(\'zh-CN\') };\n    if (exist >= 0) presetList[exist] = item; else presetList.push(item);\n    const r = await call(\'config\', \'save\', { presets: presetList });\n    if (!r) return;\n    $(\'presetName\').value = \'\';\n    renderPresetOptions(name);\n    markExitClean();\n    presetMsg((exist >= 0 ? \'已更新项目「\' : \'已保存项目「\') + name + \'」\', true);\n  }\n  $(\'presetSave\').onclick = savePreset;\n  $(\'presetApply\').onclick = function () {\n    const name = $(\'presetSel\').value;\n    if (!name) { presetMsg(\'请先选择项目\', false); return; }\n    const item = presetList.find(function (p) { return p.name === name; });\n    if (!item || !item.config) { presetMsg(\'该项目没有已保存的参数\', false); return; }\n    applyPresetConfig(item.config);\n    markExitClean();\n    presetMsg(\'已应用项目「\' + name + \'」的参数\', true);\n  };\n  function renderNoteView() {\n    const item = presetList.find(function (p) { return p.name === $(\'presetSel\').value; });\n    const view = $(\'presetNoteView\');\n    if (item && item.note) {\n      view.textContent = \'备注：\' + item.note;\n      view.style.display = \'block\';\n    } else {\n      view.textContent = \'\';\n      view.style.display = \'none\';\n    }\n  }\n  $(\'presetSel\').onchange = function () {\n    const item = presetList.find(function (p) { return p.name === $(\'presetSel\').value; });\n    $(\'presetName\').value = item ? item.name : \'\';\n    renderNoteView();\n    presetMsg(\'\', null);\n  };\n  const noteModal = $(\'noteModal\');\n  function openNoteModal() { noteModal.classList.add(\'open\'); }\n  function closeNoteModal() { noteModal.classList.remove(\'open\'); }\n  $(\'btnNoteClose\').onclick = closeNoteModal;\n  $(\'btnNoteCancel\').onclick = closeNoteModal;\n  noteModal.onclick = function (e) { if (e.target === noteModal) closeNoteModal(); };\n  document.addEventListener(\'keydown\', function (e) {\n    if (e.key === \'Escape\' && noteModal.classList.contains(\'open\')) closeNoteModal();\n  });\n  $(\'presetNote\').onclick = function () {\n    const name = $(\'presetSel\').value;\n    if (!name) { presetMsg(\'请先选择项目，再添加备注\', false); return; }\n    const item = presetList.find(function (p) { return p.name === name; });\n    $(\'noteModalTitle\').textContent = \'备注 — \' + name;\n    $(\'noteText\').value = item && item.note ? item.note : \'\';\n    openNoteModal();\n    $(\'noteText\').focus();\n  };\n  $(\'btnNoteOk\').onclick = async function () {\n    const name = $(\'presetSel\').value;\n    if (!name) { closeNoteModal(); return; }\n    const item = presetList.find(function (p) { return p.name === name; });\n    if (!item) { closeNoteModal(); return; }\n    item.note = $(\'noteText\').value.trim();\n    const r = await call(\'config\', \'save\', { presets: presetList });\n    if (!r) return;\n    closeNoteModal();\n    renderPresetOptions(name);\n    renderNoteView();\n    markExitClean();\n    presetMsg(item.note ? \'已保存「\' + name + \'」的备注\' : \'已清除「\' + name + \'」的备注\', true);\n  };\n  $(\'presetRename\').onclick = async function () {\n    const oldName = $(\'presetSel\').value;\n    if (!oldName) { presetMsg(\'请先选择要重命名的项目\', false); return; }\n    const newName = $(\'presetName\').value.trim();\n    if (!newName) { presetMsg(\'请把新名字填到「项目名称」框\', false); return; }\n    if (newName === oldName) { presetMsg(\'新名字和旧名字相同\', false); return; }\n    if (presetList.some(function (p) { return p.name === newName; })) {\n      presetMsg(\'已存在同名项目「\' + newName + \'」\', false); return;\n    }\n    const item = presetList.find(function (p) { return p.name === oldName; });\n    if (!item) { presetMsg(\'未找到项目\', false); return; }\n    item.name = newName;\n    const r = await call(\'config\', \'save\', { presets: presetList });\n    if (!r) return;\n    renderPresetOptions(newName);\n    $(\'presetName\').value = newName;\n    renderNoteView();\n    markExitClean();\n    presetMsg(\'已将「\' + oldName + \'」重命名为「\' + newName + \'」\', true);\n  };\n  let deleteArmed = false;\n  let deleteTimer = null;\n  $(\'presetDelete\').onclick = async function () {\n    const name = $(\'presetSel\').value;\n    if (!name) { presetMsg(\'请先选择要删除的项目\', false); return; }\n    if (!deleteArmed) {\n      deleteArmed = true;\n      $(\'presetDelete\').textContent = \'再点一次确认\';\n      presetMsg(\'再点一次「删除」确认删除「\' + name + \'」\', false);\n      clearTimeout(deleteTimer);\n      deleteTimer = setTimeout(function () {\n        deleteArmed = false;\n        $(\'presetDelete\').textContent = \'删除\';\n      }, 4000);\n      return;\n    }\n    clearTimeout(deleteTimer);\n    deleteArmed = false;\n    $(\'presetDelete\').textContent = \'删除\';\n    presetList = presetList.filter(function (p) { return p.name !== name; });\n    const r = await call(\'config\', \'save\', { presets: presetList });\n    if (!r) return;\n    renderPresetOptions();\n    $(\'presetName\').value = \'\';\n    renderNoteView();\n    markExitClean();\n    presetMsg(\'已删除项目「\' + name + \'」\', true);\n  };\n\n  // 初始化：建立第一个标签\n  createDoc();\n\n  // Ctrl+Z 撤销 / Ctrl+Y、Ctrl+Shift+Z 重做（仅 JSON 编辑区，不影响其它输入框）\n  document.addEventListener(\'keydown\', function (e) {\n    if (!(e.ctrlKey || e.metaKey) || e.altKey) return;\n    const key = e.key.toLowerCase();\n    if (key !== \'z\' && key !== \'y\') return;\n    if (!$(\'wsJson\').classList.contains(\'active\')) return;\n    if (aboutModal.classList.contains(\'open\') || noteModal.classList.contains(\'open\')) return;\n    const d = activeDoc();\n    if (!d) return;\n    const ae = document.activeElement;\n    if (ae && ae !== d.el.input &&\n        (ae.tagName === \'INPUT\' || ae.tagName === \'TEXTAREA\' || ae.isContentEditable)) return;\n    e.preventDefault();\n    if (key === \'z\' && !e.shiftKey) undoDoc(d);\n    else redoDoc(d);\n  });\n\n  // Ctrl+T 新建标签（仅 JSON 工作区）\n  document.addEventListener(\'keydown\', function (e) {\n    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey && (e.key === \'t\' || e.key === \'T\')) {\n      if ($(\'wsJson\').classList.contains(\'active\')) {\n        e.preventDefault();\n        createDoc();\n        setStatus(\'已新建标签\');\n      }\n    }\n  });\n\n  window.addEventListener(\'pywebviewready\', function () {\n    $(\'loading\').style.display = \'none\';\n    setStatus(\'就绪\');\n    loadPresets();\n    markExitClean();\n  });\n  setTimeout(function () { $(\'loading\').style.display = \'none\'; }, 3000);\n})();\n</script>\n</body>\n</html>\n'

_MISSING = object()


def natural_key(s):
    """按 a-z 0-9 自然排序：字母在前、数字其次、符号最后；大小写不敏感。"""
    parts = re.split(r'(\d+)', str(s))
    out = []
    for p in parts:
        if not p:
            continue
        if p.isdigit():
            out.append((1, int(p), p))
        elif p[0].isalpha():
            out.append((0, p.lower(), p))
        else:
            out.append((2, p))
    return out


def sort_dict_keys(node):
    if isinstance(node, dict):
        return {k: sort_dict_keys(node[k]) for k in sorted(node.keys(), key=natural_key)}
    if isinstance(node, list):
        return [sort_dict_keys(x) for x in node]
    return node


def get_by_path(obj, path):
    cur = obj
    for part in path.split('.'):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


def value_key(v):
    if v is None:
        return (3, '')
    if isinstance(v, bool):
        return (2, int(v))
    if isinstance(v, (int, float)):
        return (0, float(v))
    if isinstance(v, str):
        return (1, natural_key(v))
    return (4, str(v))


def sort_array_items(items, key_path, reverse):
    valid, missing = [], []
    for item in items:
        v = get_by_path(item, key_path)
        if v is _MISSING:
            missing.append(item)
        else:
            valid.append((v, item))
    valid.sort(key=lambda pair: value_key(pair[0]), reverse=reverse)
    return [item for _, item in valid] + missing


def normalize_sort_path(key_path):
    """把带数组下标的完整路径收敛成元素内部的相对路径。
    data.records[0].businessType -> businessType；data.records[0].user.name -> user.name。
    不含下标时原样返回。"""
    p = (key_path or '').strip()
    if '[' in p or ']' in p:
        idx = p.rfind(']')
        if idx != -1:
            p = p[idx + 1:].lstrip('.')
        else:
            p = p.split('[', 1)[0].rstrip('.')
    return p.strip()


def sort_all_arrays(node, key_path, reverse, stats=None):
    if isinstance(node, dict):
        return {k: sort_all_arrays(v, key_path, reverse, stats) for k, v in node.items()}
    if isinstance(node, list):
        node = [sort_all_arrays(x, key_path, reverse, stats) for x in node]
        # 仅对“元素全部为对象”的数组排序，避免打乱混合类型数组
        if node and all(isinstance(x, dict) for x in node):
            hit = sum(1 for x in node if get_by_path(x, key_path) is not _MISSING)
            if hit:
                node = sort_array_items(node, key_path, reverse)
                if stats is not None:
                    stats['arrays'] += 1
                    stats['items'] += hit
        return node
    return node


# ---------------- 加解密辅助 ----------------
def _crypto_bytes(value, fmt):
    """把前端传来的字符串按 fmt 转成 bytes。fmt: text/hex/base64"""
    if value is None:
        value = ''
    if fmt == 'hex':
        return binascii.unhexlify(''.join(str(value).split()))
    if fmt == 'base64':
        return base64.b64decode(''.join(str(value).split()))
    return str(value).encode('utf-8')


def _crypto_out(data, fmt):
    """把 bytes 按 fmt 转成前端字符串。fmt: hex/base64/text"""
    if fmt == 'base64':
        return base64.b64encode(data).decode('ascii')
    if fmt == 'text':
        try:
            return data.decode('utf-8')
        except UnicodeDecodeError:
            return binascii.hexlify(data).decode('ascii')
    return binascii.hexlify(data).decode('ascii')


def _pkcs7_pad(data, block=16):
    pad = block - (len(data) % block)
    return data + bytes([pad]) * pad


def _pkcs7_unpad(data):
    if not data:
        raise ValueError('空数据无法去除填充')
    pad = data[-1]
    if pad < 1 or pad > 16 or data[-pad:] != bytes([pad]) * pad:
        raise ValueError('填充格式不正确（密钥或 IV 可能错误）')
    return data[:-pad]


def _key_bytes(value, fmt='hex', length=None):
    key = _crypto_bytes(value, fmt)
    if length is not None and len(key) != length:
        raise ValueError('密钥长度应为 %d 字节，当前 %d 字节' % (length, len(key)))
    return key


def crypto_digest(algo, text, in_fmt='text', out_fmt='hex'):
    data = _crypto_bytes(text, in_fmt)
    if algo == 'md5':
        d = MD5.new(data).digest()
    elif algo == 'sm3':
        d = binascii.unhexlify(gm_sm3.sm3_hash(gm_func.bytes_to_list(data)))
    else:
        raise ValueError('不支持的摘要算法：' + str(algo))
    return _crypto_out(d, out_fmt)


def crypto_symmetric(op, algo, text, key, iv='', mode='cbc',
                     in_fmt='text', out_fmt='hex', key_fmt='hex', iv_fmt='hex',
                     key_trim=False):
    data = _crypto_bytes(text, in_fmt)
    mode = (mode or 'cbc').lower()
    algo = algo.lower()
    if algo in ('aes', 'sm4', 'des', '3des', 'des3'):
        # DES/3DES 分组与 IV 是 8 字节，AES/SM4 是 16 字节
        block = 8 if algo in ('des', '3des', 'des3') else 16
        k = _key_bytes(key, key_fmt)
        if algo == 'aes':
            valid_len = (16, 24, 32)
        elif algo == 'sm4':
            valid_len = (16,)
        elif algo == 'des':
            valid_len = (8,)
        else:  # 3des
            valid_len = (16, 24)
        if len(k) not in valid_len:
            # Java DESedeKeySpec 等实现会取密钥前 N 字节，超长时按此兼容
            if key_trim and len(k) > max(valid_len):
                k = k[:max(valid_len)]
            else:
                extra = ''
                if len(k) > max(valid_len):
                    extra = '；超长可在密钥旁选「超长取前N位」以兼容 Java DESede'
                raise ValueError('密钥长度应为 %s 字节，当前 %d 字节%s' %
                                 ('/'.join(map(str, valid_len)), len(k), extra))
        ivb = _crypto_bytes(iv, iv_fmt) if mode == 'cbc' else b''
        if mode == 'cbc' and len(ivb) != block:
            raise ValueError('IV 长度应为 %d 字节' % block)
        if op == 'encrypt':
            padded = _pkcs7_pad(data, block)
        else:
            padded = data
        if algo == 'aes':
            aes_mode = AES.MODE_CBC if mode == 'cbc' else AES.MODE_ECB
            cipher = AES.new(k, aes_mode, ivb) if mode == 'cbc' else AES.new(k, aes_mode)
            out = cipher.encrypt(padded) if op == 'encrypt' else cipher.decrypt(padded)
        elif algo == 'sm4':
            s = gm_sm4.CryptSM4()
            s.set_key(k, gm_sm4.SM4_ENCRYPT if op == 'encrypt' else gm_sm4.SM4_DECRYPT)
            out = s.crypt_cbc(ivb, padded) if mode == 'cbc' else s.crypt_ecb(padded)
        else:  # des / 3des
            mod = DES if algo == 'des' else DES3
            cipher_mode = mod.MODE_CBC if mode == 'cbc' else mod.MODE_ECB
            cipher = mod.new(k, cipher_mode, ivb) if mode == 'cbc' else mod.new(k, cipher_mode)
            out = cipher.encrypt(padded) if op == 'encrypt' else cipher.decrypt(padded)
        if op == 'decrypt':
            out = _pkcs7_unpad(out)
        return _crypto_out(out, out_fmt)
    raise ValueError('不支持的对称算法：' + str(algo))


def crypto_rsa_keygen(bits=2048):
    bits = int(bits) if str(bits).isdigit() else 2048
    if bits < 512:
        bits = 512
    k = RSA.generate(bits)
    return {
        'private': k.export_key().decode('ascii'),
        'public': k.publickey().export_key().decode('ascii'),
    }


def crypto_rsa(op, text, key, padding='pkcs1', hash_alg='sha256',
               in_fmt='text', out_fmt='hex', sig_fmt='hex'):
    key = RSA.import_key(str(key))
    if op in ('encrypt', 'decrypt'):
        data = _crypto_bytes(text, in_fmt)
        if padding == 'oaep':
            h = {'sha1': __import__('Crypto.Hash.SHA1', fromlist=['SHA1']).SHA1,
                 'sha256': RSA_SHA256}.get(hash_alg, RSA_SHA256)
            cipher = RSA_OAEP.new(key, hashAlgo=h)
            out = cipher.encrypt(data) if op == 'encrypt' else cipher.decrypt(data)
        else:
            cipher = RSA_PKCS1_v1_5.new(key)
            if op == 'encrypt':
                out = cipher.encrypt(data)
            else:
                out = cipher.decrypt(data, None)
                if out is None:
                    raise ValueError('解密失败（密钥不匹配或数据被篡改）')
        return _crypto_out(out, out_fmt)
    if op == 'sign':
        data = _crypto_bytes(text, 'text')
        h = RSA_SHA256.new(data)
        sig = RSA_PKCS1_15.new(key).sign(h)
        return _crypto_out(sig, sig_fmt)
    raise ValueError('不支持的 RSA 操作：' + str(op))


def crypto_rsa_sign(text, priv_pem):
    key = RSA.import_key(str(priv_pem))
    h = RSA_SHA256.new(_crypto_bytes(text, 'text'))
    sig = RSA_PKCS1_15.new(key).sign(h)
    return binascii.hexlify(sig).decode('ascii')


def crypto_rsa_verify(text, signature, pub_pem, sig_fmt='hex'):
    try:
        key = RSA.import_key(str(pub_pem))
        sig = _crypto_bytes(signature, sig_fmt)
        h = RSA_SHA256.new(_crypto_bytes(text, 'text'))
        RSA_PKCS1_15.new(key).verify(h, sig)
        return True
    except Exception:
        return False


def crypto_sm2_keygen():
    priv = gm_func.random_hex(32)
    g = gm_sm2.default_ecc_table['g']
    pub = gm_sm2.CryptSM2(public_key='', private_key=priv)._kg(int(priv, 16), g)
    return {'private': priv, 'public': pub}


def crypto_sm2(op, text, key, pub='', in_fmt='text', out_fmt='hex'):
    if op in ('encrypt', 'decrypt'):
        data = _crypto_bytes(text, in_fmt)
        if op == 'encrypt':
            c = gm_sm2.CryptSM2(public_key=str(pub), private_key='')
            ct = c.encrypt(data)
            return _crypto_out(ct, out_fmt)
        else:
            c = gm_sm2.CryptSM2(public_key='', private_key=str(key))
            pt = c.decrypt(_crypto_bytes(text, in_fmt))
            return _crypto_out(pt, out_fmt)
    if op == 'sign':
        c = gm_sm2.CryptSM2(public_key=str(pub), private_key=str(key))
        sig = c.sign_with_sm3(_crypto_bytes(text, 'text'))
        return sig
    raise ValueError('不支持的 SM2 操作：' + str(op))


def crypto_sm2_verify(text, signature, pub, sig_fmt='hex'):
    try:
        c = gm_sm2.CryptSM2(public_key=str(pub), private_key='')
        sig = signature if sig_fmt == 'raw' else binascii.hexlify(
            _crypto_bytes(signature, sig_fmt)).decode('ascii')
        return bool(c.verify_with_sm3(sig, _crypto_bytes(text, 'text')))
    except Exception:
        return False


# ---- Java 配置文件常用的三种加密方式 ----
# 说明：Druid ConfigTools 与 dynamic-datasource CryptoUtils 算法相同，
# 都是「私钥加密、公钥解密」的 RSA（PKCS#1 v1.5 type 1 padding），密钥为
# Base64 编码的 DER（公钥 X.509 SubjectPublicKeyInfo，私钥 PKCS#8）。
def _java_key_bytes(value, fmt='base64'):
    """把密钥文本转成 DER 字节。fmt: base64 / hex / pem。"""
    f = (fmt or 'base64').lower()
    if f == 'pem':
        return str(value).strip()
    if f == 'hex':
        return binascii.unhexlify(re.sub(r'\s+', '', str(value)))
    # base64（默认），容忍空白与 URL-safe
    return base64.b64decode(re.sub(r'\s+', '', str(value)) + '==='[:(-len(re.sub(r'\s+', '', str(value)))) % 4])


def crypto_java_rsa(op, text, key, key_fmt='base64',
                    in_fmt='text', out_fmt='base64', unwrap_enc=False):
    """Druid ConfigTools / dynamic-datasource CryptoUtils：私钥加密、公钥解密。
    op: encrypt（用私钥）/ decrypt（用公钥）。key_fmt: base64/hex/pem。
    unwrap_enc: 输出/输入是否去掉 ENC(...) 包裹。
    """
    k = RSA.import_key(_java_key_bytes(key, key_fmt))
    size = k.size_in_bytes()
    def _strip_enc(s):
        return s[4:-1] if s.startswith('ENC(') and s.endswith(')') else s
    if op == 'encrypt':
        data = _crypto_bytes(text, in_fmt)
        if k.has_private() is False:
            raise ValueError('加密需要用私钥（Java 配置加密是私钥加密、公钥解密）')
        ps = size - 3 - len(data)
        if ps < 8:
            raise ValueError('明文过长，最多 %d 字节（%d 位 RSA）' % (size - 11, size * 8))
        em = b'\x00\x01' + b'\xff' * ps + b'\x00' + data
        out = long_to_bytes(pow(bytes_to_long(em), k.d, k.n), size)
        r = _crypto_out(out, out_fmt)
        return 'ENC(%s)' % r if unwrap_enc else r
    if op == 'decrypt':
        src = _strip_enc(str(text))
        fmt = (in_fmt or 'text').lower()
        # Java 配置密文默认是 Base64 文本；text 时按 Base64 解码，兼容 ENC(...) 内容
        data = (base64.b64decode(re.sub(r'\s+', '', src))
                if fmt == 'text' else _crypto_bytes(src, fmt))
        em = long_to_bytes(pow(bytes_to_long(data), k.e, k.n), size)
        if em[:2] != b'\x00\x01':
            raise ValueError('解密失败：密钥不匹配或密文格式错误（需公钥解密）')
        idx = em.find(b'\x00', 2)
        if idx < 0:
            raise ValueError('解密失败：填充格式错误')
        return _crypto_out(em[idx + 1:], out_fmt)
    raise ValueError('不支持的操作：%s' % op)


JASYPT_HASH = {
    'SHA1': SHA1, 'SHA224': SHA224, 'SHA256': RSA_SHA256,
    'SHA384': SHA384, 'SHA512': SHA512,
}


def _jasypt_spec(algorithm):
    """解析 PBEWITHHMAC<Hash>ANDAES_<bits> → (hash 模块, 密钥字节数)。
    兼容 PBEWith...And... 各种大小写与下划线写法。
    """
    m = re.match(r'^PBEWITHHMAC(SHA\d+)ANDAES_?(\d+)$',
                 re.sub(r'[\s_]', '', str(algorithm)).upper())
    if not m:
        raise ValueError('不支持的 Jasypt 算法：%s（支持 PBEWithMD5AndDES，以及 PBEWITHHMAC{SHA1,SHA224,SHA256,SHA384,SHA512}ANDAES_{128,192,256}）' % algorithm)
    hash_name, bits = m.group(1), int(m.group(2))
    if hash_name not in JASYPT_HASH:
        raise ValueError('不支持的摘要算法：%s' % hash_name)
    if bits not in (128, 192, 256):
        raise ValueError('不支持的 AES 密钥位数：%d' % bits)
    return JASYPT_HASH[hash_name], bits // 8


def _is_md5_des(algorithm):
    """是否为 PBEWithMD5AndDES（PBES1，与 jasypt 老算法兼容）。"""
    return re.sub(r'[\s_]', '', str(algorithm)).upper() == 'PBEWITHMD5ANDDES'


def _pbkdf1_md5(password, salt, iterations, dklen=16):
    """PKCS#5 v1.5 PBKDF1-MD5：MD5(password||salt) 迭代 iterations 次。"""
    d = MD5.new(str(password).encode('latin-1', 'replace') + salt).digest()
    for _ in range(1, int(iterations)):
        d = MD5.new(d).digest()
    return d[:dklen]


def crypto_jasypt_md5_des(op, text, password, iterations=1000,
                          in_fmt='text', out_fmt='base64', unwrap_enc=False):
    """Jasypt PBEWithMD5AndDES（PBES1）：PBKDF1-MD5 + DES-CBC。
    派生 16 字节：前 8 = DES key，后 8 = IV；随机 8 字节 salt 前置。
    密文结构 = base64(8字节salt + ciphertext)，与 jasypt 默认一致。
    """
    iters = int(iterations) if str(iterations).isdigit() else 1000
    if iters < 1:
        iters = 1000
    def _strip_enc(s):
        return s[4:-1] if isinstance(s, str) and s.startswith('ENC(') and s.endswith(')') else s
    if op == 'encrypt':
        data = _crypto_bytes(text, in_fmt)
        salt = __import__('os').urandom(8)
        dk = _pbkdf1_md5(password, salt, iters, 16)
        padded = _pkcs7_pad(data, 8)
        ct = DES.new(dk[:8], DES.MODE_CBC, dk[8:]).encrypt(padded)
        r = base64.b64encode(salt + ct).decode('ascii')
        return 'ENC(%s)' % r if unwrap_enc else r
    if op == 'decrypt':
        raw = base64.b64decode(re.sub(r'\s+', '', _strip_enc(str(text))))
        if len(raw) < 16 or (len(raw) - 8) % 8 != 0:
            raise ValueError('密文长度非法：PBEWithMD5AndDES 密文应为 base64(8字节salt + 8的倍数字节密文)')
        salt, ct = raw[:8], raw[8:]
        dk = _pbkdf1_md5(password, salt, iters, 16)
        padded = DES.new(dk[:8], DES.MODE_CBC, dk[8:]).decrypt(ct)
        return _crypto_out(_pkcs7_unpad(padded), out_fmt)
    raise ValueError('不支持的操作：%s' % op)


def crypto_jasypt(op, text, password, iterations=1000,
                  in_fmt='text', out_fmt='base64', unwrap_enc=False,
                  algorithm='PBEWITHHMACSHA512ANDAES_256'):
    """Jasypt PBE：按 algorithm 分流。
    - PBEWithMD5AndDES：PBKDF1-MD5 + DES-CBC，8字节salt 前置（PBES1 老算法）
    - PBEWITHHMAC<Hash>ANDAES_<bits>：PBKDF2-HMAC-Hash + AES-CBC，16字节salt+16字节IV
    op: encrypt / decrypt。unwrap_enc: 输入/输出是否带 ENC(...) 包裹。
    """
    if _is_md5_des(algorithm):
        return crypto_jasypt_md5_des(op, text, password, iterations,
                                     in_fmt, out_fmt, unwrap_enc)
    hash_mod, dklen = _jasypt_spec(algorithm)
    iters = int(iterations) if str(iterations).isdigit() else 1000
    if iters < 1:
        iters = 1000
    def _strip_enc(s):
        return s[4:-1] if s.startswith('ENC(') and s.endswith(')') else s
    if op == 'encrypt':
        data = _crypto_bytes(text, in_fmt)
        salt = __import__('os').urandom(16)
        iv = __import__('os').urandom(16)
        key = PBKDF2(str(password), salt, dkLen=dklen, count=iters, hmac_hash_module=hash_mod)
        padded = _pkcs7_pad(data, 16)
        ct = AES.new(key, AES.MODE_CBC, iv).encrypt(padded)
        r = base64.b64encode(salt + iv + ct).decode('ascii')
        return 'ENC(%s)' % r if unwrap_enc else r
    if op == 'decrypt':
        src = _strip_enc(str(text))
        raw = base64.b64decode(re.sub(r'\s+', '', src))
        if len(raw) < 48:
            raise ValueError('密文过短，Jasypt 密文至少 48 字节（salt+IV+一个分组）')
        salt, iv, ct = raw[:16], raw[16:32], raw[32:]
        if (len(ct) % 16) != 0:
            raise ValueError('密文长度非法（密文部分应为 16 字节的倍数）')
        key = PBKDF2(str(password), salt, dkLen=dklen, count=iters, hmac_hash_module=hash_mod)
        padded = AES.new(key, AES.MODE_CBC, iv).decrypt(ct)
        return _crypto_out(_pkcs7_unpad(padded), out_fmt)
    raise ValueError('不支持的操作：%s' % op)


class Api:
    def probe(self, tag):
        """前端页面脚本启动后回调，用于诊断白屏时 JS 是否执行。"""
        diag('JS 探针: ' + str(tag))
        return {'ok': True}

    def __init__(self):
        self._window = None
        self._exit_dirty = False
        self._exit_presets = None

    def exit_state(self, dirty=False, presets=None):
        """前端实时同步：加密参数是否有未保存修改，以及当前预设列表快照。"""
        self._exit_dirty = bool(dirty)
        if isinstance(presets, list):
            self._exit_presets = presets
        return {'ok': True}

    def _run(self, text, transform=None, indent=2):
        if not text or not text.strip():
            return {'ok': False, 'error': '请输入 JSON 内容'}
        try:
            data = json.loads(text)
        except json.JSONDecodeError as e:
            return {'ok': False, 'error': 'JSON 解析失败：第 %d 行 第 %d 列 — %s' % (e.lineno, e.colno, e.msg)}
        except Exception as e:
            return {'ok': False, 'error': '读取失败：%s' % e}
        try:
            if transform:
                data = transform(data)
            if indent is None:
                out = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
            else:
                out = json.dumps(data, ensure_ascii=False, indent=indent)
            return {'ok': True, 'result': out, 'length': len(out), 'lines': out.count('\n') + 1}
        except Exception as e:
            return {'ok': False, 'error': '输出失败：%s' % e}

    def format(self, text, do_sort=True, indent=2):
        return self._run(text, sort_dict_keys if do_sort else None, indent)

    def sort_arrays(self, text, key_path, reverse=False, do_sort=False, indent=2):
        raw_key = (key_path or '').strip()
        if not raw_key:
            return {'ok': False, 'error': '请填写数组排序字段，例如 id 或 user.name'}
        key_path = normalize_sort_path(raw_key)
        if not key_path:
            return {'ok': False, 'error': '排序字段不完整：请填数组元素内部的字段名，例如 businessType 或 user.name'}
        stats = {'arrays': 0, 'items': 0}

        def transform(data):
            data = sort_all_arrays(data, key_path, reverse, stats)
            if do_sort:
                data = sort_dict_keys(data)
            return data

        res = self._run(text, transform, indent)
        if not res.get('ok'):
            return res
        # 一个字段都没匹配上时不改动内容，直接告诉用户，避免“点了没反应”像功能没实现
        if stats['arrays'] == 0:
            return {'ok': False, 'error': '没有找到排序字段「%s」：字段要填数组元素内部的相对路径（例如数组 data.records 按 businessType 排就填 businessType，嵌套的用点分隔如 user.name），不需要带外层数组路径' % key_path}
        res['sorted_arrays'] = stats['arrays']
        res['sorted_items'] = stats['items']
        res['sort_key'] = key_path
        res['sort_key_raw'] = raw_key
        return res

    def minify(self, text, do_sort=False):
        return self._run(text, sort_dict_keys if do_sort else None, None)

    def open_file(self):
        if self._window is None:
            return {'ok': False, 'error': '窗口尚未就绪'}
        try:
            paths = self._window.create_file_dialog(
                webview.OPEN_DIALOG, allow_multiple=False,
                file_types=('JSON 文件 (*.json)', '所有文件 (*.*)'))
        except Exception as e:
            return {'ok': False, 'error': '打开文件对话框失败：%s' % e}
        if not paths:
            return {'ok': False, 'cancelled': True}
        path = paths[0] if isinstance(paths, (tuple, list)) else paths
        try:
            with open(path, 'r', encoding='utf-8-sig') as f:
                content = f.read()
            return {'ok': True, 'content': content, 'path': path}
        except Exception as e:
            return {'ok': False, 'error': '读取文件失败：%s' % e}

    def save_file(self, content):
        if self._window is None:
            return {'ok': False, 'error': '窗口尚未就绪'}
        try:
            path = self._window.create_file_dialog(
                webview.SAVE_DIALOG, save_filename='result.json',
                file_types=('JSON 文件 (*.json)', '所有文件 (*.*)'))
        except Exception as e:
            return {'ok': False, 'error': '保存对话框失败：%s' % e}
        if not path:
            return {'ok': False, 'cancelled': True}
        if isinstance(path, (tuple, list)):
            path = path[0]
        try:
            with open(path, 'w', encoding='utf-8') as f:
                f.write(content)
            return {'ok': True, 'path': path}
        except Exception as e:
            return {'ok': False, 'error': '写入文件失败：%s' % e}

    def crypto(self, action, params=None):
        """加解密统一入口。action + params(dict)，返回 {ok, result|...}"""
        p = params or {}
        try:
            if action == 'digest':
                r = crypto_digest(p.get('algo', 'md5'), p.get('text', ''),
                                  p.get('in_fmt', 'text'), p.get('out_fmt', 'hex'))
                return {'ok': True, 'result': r}
            if action == 'symmetric':
                r = crypto_symmetric(
                    p.get('op', 'encrypt'), p.get('algo', 'aes'), p.get('text', ''),
                    p.get('key', ''), p.get('iv', ''), p.get('mode', 'cbc'),
                    p.get('in_fmt', 'text'), p.get('out_fmt', 'hex'),
                    p.get('key_fmt', 'hex'), p.get('iv_fmt', 'hex'),
                    p.get('key_trim', False))
                return {'ok': True, 'result': r}
            if action == 'rsa_keygen':
                return {'ok': True, **crypto_rsa_keygen(p.get('bits', 2048))}
            if action == 'rsa_crypt':
                r = crypto_rsa(p.get('op', 'encrypt'), p.get('text', ''), p.get('key', ''),
                               p.get('padding', 'pkcs1'), p.get('hash_alg', 'sha256'),
                               p.get('in_fmt', 'text'), p.get('out_fmt', 'hex'))
                return {'ok': True, 'result': r}
            if action == 'rsa_sign':
                return {'ok': True, 'result': crypto_rsa_sign(p.get('text', ''), p.get('priv', ''))}
            if action == 'rsa_verify':
                ok = crypto_rsa_verify(p.get('text', ''), p.get('sig', ''), p.get('pub', ''),
                                       p.get('sig_fmt', 'hex'))
                return {'ok': True, 'verified': ok}
            if action == 'sm2_keygen':
                return {'ok': True, **crypto_sm2_keygen()}
            if action == 'sm2_crypt':
                r = crypto_sm2(p.get('op', 'encrypt'), p.get('text', ''), p.get('key', ''),
                               p.get('pub', ''), p.get('in_fmt', 'text'), p.get('out_fmt', 'hex'))
                return {'ok': True, 'result': r}
            if action == 'sm2_sign':
                r = crypto_sm2('sign', p.get('text', ''), p.get('priv', ''), p.get('pub', ''))
                return {'ok': True, 'result': r}
            if action == 'sm2_verify':
                ok = crypto_sm2_verify(p.get('text', ''), p.get('sig', ''), p.get('pub', ''),
                                       p.get('sig_fmt', 'hex'))
                return {'ok': True, 'verified': ok}
            if action == 'java_rsa':
                r = crypto_java_rsa(
                    p.get('op', 'decrypt'), p.get('text', ''), p.get('key', ''),
                    p.get('key_fmt', 'base64'), p.get('in_fmt', 'text'),
                    p.get('out_fmt', 'base64'), p.get('unwrap_enc', False))
                return {'ok': True, 'result': r}
            if action == 'jasypt':
                r = crypto_jasypt(
                    p.get('op', 'decrypt'), p.get('text', ''), p.get('password', ''),
                    p.get('iterations', 1000), p.get('in_fmt', 'text'),
                    p.get('out_fmt', 'base64'), p.get('unwrap_enc', False),
                    p.get('algorithm', 'PBEWITHHMACSHA512ANDAES_256'))
                return {'ok': True, 'result': r}
            return {'ok': False, 'error': '未知操作：%s' % action}
        except Exception as e:
            return {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)}

    def config(self, action, data=None):
        """加解密项目预设的读写。配置文件放在 exe 同目录，方便离线机器拷贝。"""
        path = _config_path()
        try:
            if action == 'load':
                if not os.path.exists(path):
                    return {'ok': True, 'presets': [], 'path': path}
                with open(path, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
                presets = cfg.get('presets', []) if isinstance(cfg, dict) else []
                return {'ok': True, 'presets': presets, 'path': path}
            if action == 'save':
                presets = (data or {}).get('presets', [])
                cfg = {'version': 1, 'presets': presets}
                tmp = path + '.tmp'
                with open(tmp, 'w', encoding='utf-8') as f:
                    json.dump(cfg, f, ensure_ascii=False, indent=2)
                os.replace(tmp, path)
                return {'ok': True, 'path': path}
            return {'ok': False, 'error': '未知配置操作：%s' % action}
        except Exception as e:
            return {'ok': False, 'error': '%s: %s' % (type(e).__name__, e)}


def main():
    diag('=== 启动 begin ===')
    diag('exe=%s' % sys.executable)
    diag('WebView2 注册表状态: ' + '; '.join(webview2_status()))
    diag('渲染运行时: 系统 WebView2（GPU / 系统默认渲染）')
    api = Api()
    if EMBEDDED_HTML == '__HTML_PLACEHOLDER__':
        raise RuntimeError('HTML 未内嵌，请先运行注入脚本')
    window = webview.create_window(
        'ZJsonTool v1.12',
        html=EMBEDDED_HTML,
        js_api=api,
        width=1260,
        height=820,
        min_size=(900, 600),
        text_select=True,
    )
    api._window = window

    def on_closing():
        """关闭确认：加密参数有未保存修改时询问，返回 False 可阻止关闭。"""
        if not api._exit_dirty:
            return None
        try:
            import clr
            clr.AddReference('System.Windows.Forms')
            import System.Windows.Forms as WinForms
            ans = WinForms.MessageBox.Show(
                '加密参数有尚未保存的修改。\n\n'
                '是 = 保存当前项目后退出\n'
                '否 = 不保存直接退出\n'
                '取消 = 返回继续编辑',
                'ZJsonTool - 未保存的修改',
                WinForms.MessageBoxButtons.YesNoCancel,
                WinForms.MessageBoxIcon.Warning,
            )
        except Exception:
            diag('关闭确认弹窗失败:\n' + traceback.format_exc())
            return None
        if ans == WinForms.DialogResult.Cancel:
            return False
        if ans == WinForms.DialogResult.Yes:
            try:
                if api._exit_presets is not None:
                    api.config('save', {'presets': api._exit_presets})
                    diag('退出前已保存预设')
            except Exception:
                diag('退出前保存失败:\n' + traceback.format_exc())
        return None

    window.events.closing += on_closing
    diag('窗口已创建，进入 webview.start()')
    try:
        webview.start()
    except Exception:
        diag('webview.start 异常:\n' + traceback.format_exc())
        raise
    diag('=== 正常退出 ===')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        diag('main 致命异常:\n' + traceback.format_exc())
        raise
