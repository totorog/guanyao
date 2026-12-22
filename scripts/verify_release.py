#!/usr/bin/env python3
"""Check an allowlisted ZIP, optionally install and smoke-test an extracted copy.

No model credentials or production history are read. All runtime data is temporary.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import signal
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
import venv
import zipfile
from make_release import PRIVATE_PATH, SECRET


def sha(content):
    return hashlib.sha256(content).hexdigest()


def unpack(archive, directory):
    with zipfile.ZipFile(archive) as source:
        infos = source.infolist()
        if len(infos) > 5000 or sum(x.file_size for x in infos) > 128 * 1024 * 1024:
            raise ValueError('包体超过检查范围。')
        folders = set()
        contents = {}
        for item in infos:
            parts = PurePosixPath(item.filename).parts
            if len(parts) < 2 or '..' in parts or PurePosixPath(item.filename).is_absolute() or ':' in parts[0]:
                raise ValueError('不安全的ZIP路径。')
            if ((item.external_attr >> 16) & 0o170000) == 0o120000:
                raise ValueError('不接受符号链接。')
            folders.add(parts[0])
            name = '/'.join(parts[1:])
            if parts[1] in ('data', 'output', '.venv', '.git', 'dist') or name.startswith('source/pages/') or name.lower().endswith('.pdf'):
                raise ValueError('发现禁止分享的文件：' + name)
            content = source.read(item)
            if PRIVATE_PATH.search(content) or SECRET.search(content):
                raise ValueError('发现私人路径或疑似密钥：' + name)
            if name in contents:
                raise ValueError('ZIP存在重复条目。')
            contents[name] = content
        if len(folders) != 1:
            raise ValueError('ZIP顶层目录不唯一。')
        manifest = json.loads(contents['RELEASE-MANIFEST.json'])
        expected = {x['path'] for x in manifest['files']} | {'RELEASE-MANIFEST.json', 'CHECKSUMS.sha256'}
        if set(contents) != expected:
            raise ValueError('ZIP文件集与清单不一致。')
        for item in manifest['files']:
            if sha(contents[item['path']]) != item['sha256'] or len(contents[item['path']]) != item['bytes']:
                raise ValueError('内容校验失败：' + item['path'])
        for line in contents['CHECKSUMS.sha256'].decode('utf-8').splitlines():
            expected_hash, name = line.split('  ', 1)
            if sha(contents[name]) != expected_hash:
                raise ValueError('内置SHA清单不一致。')
        source.extractall(directory)
        root = directory / next(iter(folders))
        for item in infos:
            os.chmod(directory / item.filename, (item.external_attr >> 16) & 0o777)
    return root, manifest, len(contents)


def install(root, tests, wheelhouse=None):
    environment = root / '.venv'
    venv.EnvBuilder(with_pip=True).create(environment)
    python = environment / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    requirement = 'requirements-dev.txt' if tests else 'requirements.txt'
    source = (['--no-index', '--find-links', str(wheelhouse.resolve())] if wheelhouse
              else ['--index-url', 'https://pypi.org/simple'])
    result = subprocess.run([str(python), '-m', 'pip', '--isolated', '--disable-pip-version-check',
        'install', *source, '--no-input', '-r', requirement],
        cwd=root, capture_output=True, text=True)
    if result.returncode:
        raise ValueError('干净环境依赖安装失败：' + result.stderr[-1800:])
    return python


def request(opener, base, path, data=None):
    req = urllib.request.Request(base + path,
        data=json.dumps(data, ensure_ascii=False).encode('utf-8') if data is not None else None,
        headers={'Content-Type': 'application/json', 'X-Local-Client': 'zsby'})
    with opener.open(req, timeout=15) as response:
        body = response.read()
        return response.status, body


def smoke(root, python):
    if (root / 'data').exists():
        raise ValueError('冷启动前不应存在data目录。')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 0))
        port = probe.getsockname()[1]
    base = f'http://127.0.0.1:{port}'
    environment = dict(os.environ)
    for key in ('PYTHONPATH', 'PYTHONHOME', 'GUANYAO_DATA_DIR'):
        environment.pop(key, None)
    process = subprocess.Popen([str(python), 'scripts/launch.py', '--no-browser', '--port', str(port)],
        cwd=root, env=environment, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        meta = None
        for _ in range(150):
            if process.poll() is not None:
                raise ValueError('冷启动服务提前退出：' + process.communicate()[0][-1200:])
            try:
                meta = json.loads(request(opener, base, '/api/meta')[1])
                break
            except (OSError, urllib.error.URLError):
                time.sleep(.1)
        if meta is None:
            raise ValueError('冷启动服务超时。')
        expected_instance = sha(str(root.resolve()).encode('utf-8'))[:16]
        assert meta['application'] == 'zsby-local' and meta['reading_pages'] == 205
        assert meta['app_version'] == (root / 'VERSION').read_text(encoding='utf-8').strip(), '服务版本与发布包不一致'
        assert meta['instance_id'] == expected_instance, '误复用另一目录的服务'
        settings = json.loads(request(opener, base, '/api/settings')[1])
        assert not settings['has_key'] and not settings['configured'], '新副本含模型配置'
        assert request(opener, base, '/')[0] == 200
        assert request(opener, base, '/api/docs')[0] == 200
        static_files = set()
        for path in (root / 'web').glob('*'):
            if path.suffix not in ('.html', '.css', '.js'):
                continue
            text = path.read_text(encoding='utf-8')
            for ref in re.findall(r'/static/([^\s\"\'<>\)]+)', text):
                static_files.add(urlsplit('/' + ref).path.lstrip('/'))
            if path.suffix == '.css':
                for ref in re.findall(r'url\([\"\']?([^\)\"\']+)', text):
                    if not ref.startswith(('/', 'data:', 'http:', 'https:')):
                        static_files.add(urlsplit(ref).path)
        for relative in sorted(static_files):
            asset = root / 'web' / relative
            assert asset.is_file(), '发布资源缺失：' + relative
            status, content = request(opener, base, '/static/' + relative)
            assert status == 200 and content == asset.read_bytes(), '静态资源未完整提供：' + relative
        knowledge = json.loads(request(opener, base, '/api/knowledge?q=%E6%9C%88%E7%A0%B4')[1])
        assert knowledge['entries'], '中文检索为空'
        case = json.loads(request(opener, base, '/api/knowledge/P0001')[1])
        assert case['sources'] and case['kind'] == 'case'
        page = json.loads(request(opener, base, '/api/page/19')[1])
        assert page['text'] and not page['image_available'] and not page['pdf_available'], '缺媒体时须保留纯文本并显式标记媒体不可用'
        for media in (page['image'], page['pdf'].split('#', 1)[0]):
            try:
                request(opener, base, media)
            except urllib.error.HTTPError as error:
                assert error.code == 404
            else:
                raise AssertionError('未提供的媒体应返回404')
        cast = dict(lines=[7,7,7,7,7,9], question='发布冷启动合成验收：本次求财',
            category='money', relationship='自己', month_branch='寅', day_ganzhi='甲子')
        chart = json.loads(request(opener, base, '/api/chart', cast)[1])
        assert chart['base']['name'] == '乾为天' and chart['changed']['name'] == '泽天夬'
        original = json.loads(request(opener, base, '/api/chart/sources', cast)[1])
        assert original['tables'] and original['tables'][0]['raw_text']
        record = json.loads(request(opener, base, '/api/interpret', cast)[1])
        assert record['status'] == 'model_not_configured' and record['ai'] is None
        assert record['chart'] == chart
        rows = json.loads(request(opener, base, '/api/history')[1])
        assert len(rows) == 1 and rows[0]['id'] == record['id']
        exported = json.loads(request(opener, base, '/api/history/' + record['id'] + '/export/json')[1])
        assert exported['chart'] == chart and exported['input'] == record['input']
        markdown = request(opener, base, '/api/history/' + record['id'] + '/export/md')[1].decode('utf-8')
        assert '乾为天' in markdown and '泽天夬' in markdown
        return dict(status='passed',kb_version=meta['kb_version'],
            installation_instance_matched=True,initial_config_empty=True,source_text_without_pdf=True,
            chinese_search=True,chart=True,history_export=True,cloud_request_made=False,
            software_version=meta['app_version'],static_assets_served=sorted(static_files))
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGINT if os.name != 'nt' else signal.SIGTERM)
        try:
            process.communicate(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.communicate()


def main():
    os.environ['PYTHONUTF8'] = '1'
    os.environ.pop('GUANYAO_DATA_DIR', None)
    parser = argparse.ArgumentParser(description='校验源码分享包并在临时目录干净启动')
    parser.add_argument('archive', type=Path)
    parser.add_argument('--install', action='store_true', help='创建新虚拟环境并安装依赖')
    parser.add_argument('--wheelhouse', type=Path, help='仅从指定的本地依赖目录安装，默认使用 PyPI')
    parser.add_argument('--smoke', action='store_true', help='实际启动独立空端口并检查接口')
    parser.add_argument('--tests', action='store_true', help='安装测试依赖并运行包内测试')
    parser.add_argument('--report', type=Path)
    args = parser.parse_args()
    if (args.smoke or args.tests) and not args.install:
        parser.error('--smoke/--tests须同时使用--install。')
    archive = args.archive.resolve()
    with tempfile.TemporaryDirectory(prefix='guanyao-clean-') as folder:
        root, manifest, count = unpack(archive, Path(folder))
        result = dict(checked_at=datetime.now(timezone.utc).isoformat(),archive=archive.name,
            sha256=sha(archive.read_bytes()),file_count=count,manifest='passed',
            private_data_scan='passed',pdf_included=False,page_images_included=False,
            software_version=manifest['version'])
        if args.install:
            python = install(root, args.tests, args.wheelhouse)
            result['fresh_install'] = 'passed'
            distributions = ['fastapi', 'uvicorn', 'httpx', 'lunar-python', 'tzdata']
            versions = subprocess.run([str(python), '-c',
                'import importlib.metadata as m,json; print(json.dumps({n:m.version(n) for n in '+repr(distributions)+'}))'],
                cwd=root, capture_output=True, text=True, check=True)
            result['installed_versions'] = json.loads(versions.stdout)
            if args.tests:
                completed = subprocess.run([str(python), '-m', 'pytest', '-q'], cwd=root,
                    capture_output=True, text=True)
                if completed.returncode:
                    raise ValueError('分享包测试失败：' + completed.stdout[-3000:] + completed.stderr[-1000:])
                summary = next((line.strip() for line in reversed(completed.stdout.splitlines())
                    if re.search(r'\d+ passed', line)), 'passed')
                result['tests'] = dict(status='passed',summary=summary)
                checks = {}
                for script in ('sync_knowledge.py', 'extract_secondary_charts.py', 'validate_charts.py'):
                    checked = subprocess.run([str(python), 'scripts/' + script], cwd=root,
                        capture_output=True, text=True)
                    if checked.returncode:
                        raise ValueError('公开维护脚本运行失败：' + script + '\n' + checked.stderr[-1200:])
                    checks[script] = 'passed'
                result['public_maintenance_scripts'] = checks
            if args.smoke:
                result['smoke'] = smoke(root, python)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
