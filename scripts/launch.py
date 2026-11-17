#!/usr/bin/env python3
"""Start or reuse this application's loopback-only web server."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser

FROZEN = getattr(sys, 'frozen', False)
ROOT = Path(sys._MEIPASS).resolve() if FROZEN else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.runtime import instance_root
APP_VERSION = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
INSTANCE_ID = hashlib.sha256(str(instance_root()).encode('utf-8')).hexdigest()[:16]


def open_browser(url):
    # macOS's normal URL opener uses the saved default browser directly, without
    # the AppleScript probes performed by Python's generic browser discovery.
    if sys.platform == 'darwin':
        try:
            result = subprocess.run(['/usr/bin/open', url], capture_output=True, timeout=10)
            opened = result.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            opened = False
    else:
        opened = webbrowser.open(url)
    if not opened:
        print('浏览器未自动打开；请在浏览器中输入上方本机地址。', flush=True)


def is_our_server(port):
    try:
        # Ignore proxy environment variables for this local probe.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(f'http://127.0.0.1:{port}/api/meta', timeout=.25) as response:
            info = json.load(response)
        return (info.get('application') == 'zsby-local'
                and info.get('reading_pages') == 205
                and info.get('instance_id') == INSTANCE_ID
                and info.get('app_version') == APP_VERSION)
    except (OSError, ValueError, urllib.error.URLError):
        return False


def browser_url(port, settings=False):
    route = 'settings' if settings else ''
    return f'http://127.0.0.1:{port}/{route}?v={APP_VERSION}'


def main():
    parser = argparse.ArgumentParser(description='观爻 · 增删卜易 本机网页启动器')
    parser.add_argument('--no-browser', action='store_true', help='启动服务但不打开浏览器')
    parser.add_argument('--settings', action='store_true', help='启动后直接打开模型API配置页面')
    parser.add_argument('--port', type=int, help='使用指定本机端口；默认从8765起找空闲端口')
    args = parser.parse_args()
    if args.port is not None and not 1024 <= args.port <= 65535:
        parser.error('端口须在1024至65535之间。')
    if not FROZEN and not sys.flags.utf8_mode:
        os.environ['PYTHONUTF8'] = '1'
        os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]])
    if FROZEN:
        # Windowed executables may have no stdout/stderr; uvicorn must not
        # assume an attached terminal, and no private log file is generated.
        if sys.stdout is None:sys.stdout = open(os.devnull, 'w')
        if sys.stderr is None:sys.stderr = open(os.devnull, 'w')
    os.chdir(ROOT)
    python = ROOT / ('.venv/Scripts/python.exe' if os.name == 'nt' else '.venv/bin/python')
    if not FROZEN and python.exists() and Path(sys.prefix).resolve() != (ROOT / '.venv').resolve():
        os.execv(str(python), [str(python), str(Path(__file__).resolve()), *sys.argv[1:]])
    missing = [module for module in ('fastapi', 'uvicorn', 'httpx', 'lunar_python')
               if importlib.util.find_spec(module) is None]
    if sys.version_info < (3, 12) or missing:
        print('需要Python 3.12或更高版本及本项目依赖。请按README.md的首次安装说明准备环境。')
        print('未找到模块：' + '、'.join(missing) if missing else '当前Python版本不符。')
        return 1
    ports = [args.port] if args.port else range(8765, 8796)
    for port in ports:
        if is_our_server(port):
            url = browser_url(port, args.settings)
            print('已复用正在运行的本机工具：' + url, flush=True)
            if not args.no_browser:
                open_browser(url)
            return 0
    bound = None
    for port in ports:
        candidate = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        candidate.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            candidate.bind(('127.0.0.1', port))
            candidate.listen(128)
            bound = candidate
            break
        except OSError:
            candidate.close()
    if bound is None:
        print('未找到空闲端口。关闭占用程序后重试，或用 --port 指定端口。')
        return 1
    url = browser_url(port, args.settings)
    print('本机工具地址：' + url, flush=True)
    print('此终端保持打开；按Control+C停止服务。', flush=True)

    def open_when_ready():
        for _ in range(200):
            if is_our_server(port):
                if not args.no_browser:
                    open_browser(url)
                return
            time.sleep(.15)

    threading.Thread(target=open_when_ready, daemon=True).start()
    import uvicorn
    from app.main import app as application
    config = uvicorn.Config(application, host='127.0.0.1', port=port,
                            access_log=False, log_level='warning')
    try:
        uvicorn.Server(config).run(sockets=[bound])
    except KeyboardInterrupt:
        print('\n本机服务已停止。')
    finally:
        bound.close()
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
