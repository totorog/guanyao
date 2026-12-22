#!/usr/bin/env python3
"""Build an executable from the audited source ZIP, never from private workspace data."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import plistlib
import stat
import ssl
import subprocess
import sys
import tempfile
import zipfile
from verify_release import unpack
from make_release import PRIVATE_PATH, SECRET

ROOT = Path(__file__).resolve().parents[1]


def version_macos_app(bundle, version):
    """Stamp the fresh local build, then renew its ad-hoc signature."""
    plist = bundle / 'Contents' / 'Info.plist'
    info = plistlib.loads(plist.read_bytes())
    info.update(CFBundleShortVersionString=version, CFBundleVersion=version)
    plist.write_bytes(plistlib.dumps(info))
    subprocess.run(['/usr/bin/codesign', '--force', '--sign', '-', '--timestamp=none',
                    str(bundle)], check=True)
    subprocess.run(['/usr/bin/codesign', '--verify', '--deep', '--strict', str(bundle)],
                   check=True)


def bundle_zip(bundle, destination):
    # Preserve the relative symlinks required by macOS app bundles, without
    # Finder metadata, extended attributes, usernames, or absolute paths.
    with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for path in sorted([bundle, *bundle.rglob('*')]):
            name = path.relative_to(bundle.parent).as_posix()
            item = zipfile.ZipInfo(name + ('/' if path.is_dir() and not path.is_symlink() else ''))
            item.create_system = 3
            if path.is_symlink():
                target = os.readlink(path)
                if Path(target).is_absolute() or not path.resolve().is_relative_to(bundle.resolve()):
                    raise ValueError('程序包存在指向包外的符号链接：' + name)
                item.external_attr = (stat.S_IFLNK | 0o777) << 16
                content = target.encode('utf-8')
            elif path.is_dir():
                item.external_attr = (stat.S_IFDIR | 0o755) << 16
                content = b''
            else:
                item.external_attr = (stat.S_IFREG | (0o755 if os.access(path, os.X_OK) else 0o644)) << 16
                content = path.read_bytes()
                paths = [m.group() for m in PRIVATE_PATH.finditer(content)]
                # Official binary wheels retain upstream CI source locations.
                # "runner" is the generic hosted CI account, not a user's
                # personal path. Never alter signed vendor binaries or allow
                # any other user path through this narrow exception.
                vendor_ci_only = path.suffix in ('.so', '.dylib') and all(
                    p in (b'/' + b'Users/' + b'runner/', b'/' + b'home/' + b'runner/') for p in paths)
                if (paths and not vendor_ci_only) or SECRET.search(content):
                    raise ValueError('构建产物含私人路径或疑似密钥：' + name)
            item.compress_type = zipfile.ZIP_DEFLATED
            out.writestr(item, content)


def main():
    parser = argparse.ArgumentParser(description='从经过隐私检查的源码包构建本机可执行程序')
    parser.add_argument('--source-zip', type=Path)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'dist')
    args = parser.parse_args()
    version = (ROOT / 'VERSION').read_text(encoding='utf-8').strip()
    source = (args.source_zip or ROOT / 'dist' / f'guanyao-{version}-source.zip').resolve()
    destination = args.output_dir.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    target = {'darwin': 'macos', 'win32': 'windows'}.get(sys.platform, 'linux')
    machine = platform.machine().lower()
    machine = {'amd64': 'x86_64', 'aarch64': 'arm64'}.get(machine, machine)
    with tempfile.TemporaryDirectory(prefix='guanyao-desktop-') as directory:
        work = Path(directory)
        root, manifest, _ = unpack(source, work / 'source')
        if manifest['version'] != version:
            raise ValueError('源码ZIP版本与VERSION不同。')
        command = [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--clean',
                   '--name', 'Guanyao', '--onedir', '--noupx',
                   '--distpath', str(work / 'dist'), '--workpath', str(work / 'build'),
                   '--specpath', str(work / 'spec'), '--paths', str(root),
                   '--collect-submodules', 'uvicorn', '--collect-data', 'tzdata',
                   '--hidden-import', 'app.main']
        if sys.platform in ('darwin', 'win32'):
            command += ['--windowed']
        if sys.platform == 'darwin':
            command += ['--osx-bundle-identifier', 'org.guanyao.local']
        for name in ('web', 'knowledge', 'source/text', 'LICENSE', 'NOTICE.md', 'VERSION'):
            relative = Path(name)
            parent = relative.as_posix() if (root / relative).is_dir() else '.'
            command += ['--add-data', str(root / relative) + os.pathsep + parent]
        # Some managed Python distributions load an extra public CA distrust
        # file from beside ssl.py. Preserve that interpreter security policy;
        # omitting it breaks SSLContext, including HTTP clients' initialization.
        ca_policy = Path(ssl.__file__).with_name('codex-rejected-cas.pem')
        if ca_policy.is_file():
            command += ['--add-data', str(ca_policy) + os.pathsep + '.']
        command += [str(root / 'scripts' / 'launch.py')]
        environment = dict(os.environ, PYINSTALLER_CONFIG_DIR=str(work / 'cache'))
        subprocess.run(command, cwd=root, env=environment, check=True)
        bundle = work / 'dist' / ('Guanyao.app' if sys.platform == 'darwin' else 'Guanyao')
        if sys.platform == 'darwin':
            version_macos_app(bundle, version)
        archive = destination / f'guanyao-{version}-{target}-{machine}.zip'
        pending = archive.with_suffix('.zip.tmp')
        bundle_zip(bundle, pending)
        pending.replace(archive)
        result = dict(version=version, platform=target, architecture=machine,
                      archive=archive.name, bytes=archive.stat().st_size,
                      sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                      source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                      private_data_included=False, python_required=False,
                      signed_by_developer=False, notarized=False)
        (destination / (archive.stem + '.manifest.json')).write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    main()
