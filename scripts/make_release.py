#!/usr/bin/env python3
"""Create a deterministic, allowlisted source ZIP; never package a workspace."""
import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
TOP = ('README.md', 'LICENSE', 'NOTICE.md', 'CONTRIBUTING.md', 'SECURITY.md',
       'VERSION', '.gitignore', '.dockerignore', 'Dockerfile', 'requirements.txt',
       'requirements-dev.txt', 'requirements-build.txt', 'start.sh', 'start.bat', '启动.command',
       'docs/visual-assets.md', 'docs/desktop.md', 'docs/release-0.4.0.md', 'docs/release-0.5.0.md')
SCRIPTS = ('launch.py', 'make_release.py', 'verify_release.py', 'prepare_pdf.py',
           'sync_knowledge.py', 'validate_charts.py', 'extract_secondary_charts.py', 'import_codex_review.py', 'make_desktop.py')
PATTERNS = ('app/*.py', 'web/*.html', 'web/*.css', 'web/*.js', 'web/assets/*.svg',
            'web/assets/*.png', 'web/assets/*.webp', 'web/assets/*.jpg', 'web/assets/*.jpeg',
            'knowledge/*.json', 'knowledge/*.md', 'knowledge/knowledge.sqlite3',
            'notes/*.json', 'notes/*.md', 'source/text/*.txt', 'tests/test_*.py',
            'docs/screenshots/*.png', 'docs/screenshots/*.jpg', 'tests/fixtures/*.json')
PRIVATE_PATH = re.compile(rb'(?:/(?:Users|home)/[^/\s\x00]+/|' +
    ('/private/' + 'var/' + 'folders/').encode() + rb'|[A-Za-z]:\\Users\\[^\\\s]+\\)')
SECRET = re.compile(rb'(?:sk-(?:proj-)?[A-Za-z0-9_-]{24,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|glpat-[A-Za-z0-9_-]{20,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)')
EXECUTABLES = {'start.sh', '启动.command'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def collect():
    files = {ROOT / name for name in TOP}
    files.update(ROOT / 'scripts' / name for name in SCRIPTS)
    for pattern in PATTERNS:
        files.update(ROOT.glob(pattern))
    for path in sorted(files):
        if not path.is_file():
            raise ValueError('必需白名单文件缺失：' + path.relative_to(ROOT).as_posix())
        if path.is_symlink():
            raise ValueError('分享包不接受符号链接：' + path.relative_to(ROOT).as_posix())
    return sorted(files)


def sanitize(path, raw, redactions):
    relative = path.relative_to(ROOT).as_posix()
    if path.suffix in ('.md', '.json'):
        text = raw.decode('utf-8')
        base = str(ROOT) + '/'
        if base in text:
            # Markdown links retain correct relative paths from their own folder.
            if path.suffix == '.md':
                def link(match):
                    target = ROOT / match.group(1)
                    return '](' + Path(os.path.relpath(target, path.parent)).as_posix() + ')'
                text = re.sub(r'\]\(' + re.escape(base) + r'([^\)]+)\)', link, text)
            text = text.replace(base, '')
            redactions.append(dict(file=relative, action='relativized_workspace_paths'))
        encoded = text.encode('utf-8')
        if PRIVATE_PATH.search(encoded):
            # Unknown locations require review rather than silently modifying data.
            raise ValueError('待人工清理的个人路径：' + relative)
        raw = encoded
    if PRIVATE_PATH.search(raw):
        raise ValueError('分享文件含个人绝对路径：' + relative)
    if SECRET.search(raw):
        raise ValueError('分享文件含疑似真实密钥：' + relative)
    return raw


def validate(staging):
    required = ['knowledge/entries.json', 'knowledge/search_cases.json',
                'knowledge/64卦原图对照.json', 'knowledge/knowledge.sqlite3']
    required += [f'source/text/page-{p:03d}.txt' for p in range(1, 206)]
    for name in required:
        if not (staging / name).is_file():
            raise ValueError('运行必需文件缺失：' + name)
    for path in (staging / 'web').glob('*'):
        if path.suffix not in ('.html', '.css', '.js'):
            continue
        body = path.read_text(encoding='utf-8')
        for ref in re.findall(r'/static/([^\s\"\'<>\)]+)', body):
            ref = urlsplit('/' + ref).path.lstrip('/')
            if not (staging / 'web' / ref).is_file():
                raise ValueError('页面静态资源缺失：' + ref)
        if path.suffix == '.css':
            for ref in re.findall(r'url\([\"\']?([^\)\"\']+)', body):
                if not ref.startswith(('/', 'data:', 'http:', 'https:')) and not (path.parent / urlsplit(ref).path).is_file():
                    raise ValueError('样式静态资源缺失：' + ref)
    for path in staging.rglob('*.py'):
        ast.parse(path.read_text(encoding='utf-8'), filename=path.relative_to(staging).as_posix())
    node = shutil.which('node')
    if node:
        for path in sorted((staging / 'web').glob('*.js')):
            result = subprocess.run([node, '--check', str(path)], capture_output=True, text=True)
            if result.returncode:
                raise ValueError('JavaScript语法检查失败：' + path.name + '\n' + result.stderr)
    return 'passed' if node else 'not_run_node_unavailable'


def main():
    parser = argparse.ArgumentParser(description='生成不含私人数据、PDF或扫描图的观爻源码分享包')
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    if not re.fullmatch(r'\d+\.\d+\.\d+', version):
        raise ValueError('VERSION须为三段数字版本号。')
    destination = args.output_dir.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    folder = 'guanyao-' + version
    redactions = []
    payload = {}
    for path in collect():
        relative = path.relative_to(ROOT).as_posix()
        payload[relative] = sanitize(path, path.read_bytes(), redactions)
    knowledge = json.loads(payload['knowledge/entries.json'])
    payload['source/provenance.json'] = (json.dumps(dict(title='增删卜易',
        pdf_pages=205, source_sha256=knowledge['source_sha256'],
        knowledge_version=knowledge['version'], text_included=True,
        pdf_included=False, rendered_pages_included=False,
        rights_notice='See NOTICE.md; source materials are not relicensed as project code.'),
        ensure_ascii=False, indent=2)+'\n').encode('utf-8')
    with tempfile.TemporaryDirectory(prefix='guanyao-release-') as directory:
        staging = Path(directory)
        for name, content in payload.items():
            target = staging / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        js_check = validate(staging)
    manifest = dict(project='guanyao', name='观爻 · 增删卜易', version=version,
        kb_version=json.loads(payload['knowledge/entries.json'])['version'],
        source_pdf_included=False, page_images_included=False,
        private_runtime_data_included=False, javascript_syntax_check=js_check,
        license='MIT for original project work; source materials excluded, see NOTICE.md',
        excluded=['data/', 'output/', '.venv/', 'dist/', '.git/', 'source/*.pdf',
                  'source/pages/', 'source/manifest.json', 'source/pages.jsonl',
                  ], path_normalizations=redactions,
        files=[dict(path=name, bytes=len(content), sha256=digest(content))
               for name, content in sorted(payload.items())])
    encoded = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    payload['RELEASE-MANIFEST.json'] = encoded
    payload['CHECKSUMS.sha256'] = ''.join(digest(content) + '  ' + name + '\n'
        for name, content in sorted(payload.items())).encode('utf-8')
    epoch = int(os.environ.get('SOURCE_DATE_EPOCH', '1767225600'))
    stamp = datetime.fromtimestamp(max(epoch, 315532800), timezone.utc).timetuple()[:6]
    archive = destination / (folder + '-source.zip')
    temporary = archive.with_suffix('.zip.tmp')
    with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as output:
        for name, content in sorted(payload.items()):
            item = zipfile.ZipInfo(folder + '/' + name, date_time=stamp)
            item.create_system = 3
            item.external_attr = (0o100755 if name in EXECUTABLES else 0o100644) << 16
            item.compress_type = zipfile.ZIP_DEFLATED
            output.writestr(item, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    temporary.replace(archive)
    manifest_file = destination / (folder + '-source.manifest.json')
    manifest_file.write_bytes(encoded)
    (destination / 'SHA256SUMS').write_text(digest(archive.read_bytes()) + '  ' + archive.name + '\n' +
        digest(encoded) + '  ' + manifest_file.name + '\n', encoding='utf-8')
    print(json.dumps(dict(archive=str(archive), sha256=digest(archive.read_bytes()),
        file_count=len(payload), bytes=archive.stat().st_size,
        pdf_included=False, private_data_included=False), ensure_ascii=False))


if __name__ == '__main__':
    main()
