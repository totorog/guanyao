#!/usr/bin/env python3
"""Attach a lawfully obtained reference PDF; optional Poppler page rendering.

Never regenerates or overwrites the curated source text / knowledge base.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description='添加自行提供的同版原PDF及可选页面图像')
    parser.add_argument('pdf', type=Path)
    parser.add_argument('--render', action='store_true', help='使用已安装的pdftoppm渲染页面')
    parser.add_argument('--replace', action='store_true', help='允许替换已有不同PDF')
    args = parser.parse_args()
    original = args.pdf.expanduser().resolve()
    if not original.is_file():
        parser.error('未找到输入PDF。')
    digest = hashlib.sha256(original.read_bytes()).hexdigest()
    expected = json.loads((ROOT / 'knowledge/entries.json').read_text(encoding='utf-8'))['source_sha256']
    if digest != expected:
        parser.error('此文件与知识库基准PDF不同，无法保证页码和引文一致；本版本只接受SHA完全相同的基准文件。')
    target = ROOT / 'source/增删卜易.pdf'
    if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() != digest and not args.replace:
        parser.error('目标目录已有另一份PDF；若确需替换，请使用--replace。')
    target.parent.mkdir(exist_ok=True)
    if original != target:
        shutil.copyfile(original, target)
    (ROOT / 'source/provided_pdf.json').write_text(json.dumps(dict(sha256=digest,
        matches_knowledge_source=digest == expected, source='user_provided_pdf',
        rights='supplied_by_user_not_relicensed_by_project'), ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print('PDF已添加。原始输入文件、知识库和逐页转录均保留。')
    if args.render:
        command = shutil.which('pdftoppm')
        if not command:
            parser.error('PDF已添加，但未找到pdftoppm。请先安装Poppler后重试--render。')
        pages = ROOT / 'source/pages'
        pages.mkdir(exist_ok=True)
        subprocess.run([command, '-png', '-scale-to', '2200', str(target), str(pages / 'page')], check=True)
        print('页面已渲染到source/pages；文件不应加入默认公开包。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
