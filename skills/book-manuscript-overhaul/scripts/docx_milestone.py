#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docx_milestone.py — 里程碑复制 + MANIFEST（book-manuscript-overhaul）

交接教训（§5.10）：临时文件会爆炸（案例一度 39 GB）。做法：每阶段只留一个里程碑
DOCX；中间稿统一 preview/ 阶段末删除；里程碑目录 `milestone/<name>/` + MANIFEST。

用法：
  python docx_milestone.py --src book.docx --root milestone --name p4-0-20261203 [--force]

产物：<root>/<name>/<原文件名> + <root>/<name>/MANIFEST.json
（name、源路径、SHA-256、字节数、对象计数、创建时间）
stdout（JSON）：{"success": true, "dest": ..., "manifest": ..., "sha256": ...}
退出码：0=成功；1=输入/写入错误；2=参数错误。
"""
import argparse
import datetime
import hashlib
import io
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import skill_resolver  # noqa: E402

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                      errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8",
                                      errors="replace")


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def counts_of(path):
    try:
        scripts = skill_resolver.require_word_revision()
        if scripts not in sys.path:
            sys.path.insert(0, scripts)
        import docx_counts
        return docx_counts.counts_path(path)
    except (RuntimeError, ValueError, ImportError) as e:
        print("警告：对象计数不可用（%s），MANIFEST 中 counts 置 null" % e,
              file=sys.stderr)
        return None


def main():
    parser = argparse.ArgumentParser(description="里程碑复制 + MANIFEST")
    parser.add_argument("--src", required=True)
    parser.add_argument("--root", required=True, help="里程碑根目录（如 milestone/）")
    parser.add_argument("--name", required=True,
                        help="里程碑名（日期+版本+阶段，如 p4-0-20261203）")
    parser.add_argument("--force", action="store_true",
                        help="同名目录已存在时覆盖")
    args = parser.parse_args()

    if not os.path.isfile(args.src):
        fail("文件不存在: %s" % args.src, 1)
    dest_dir = os.path.join(args.root, args.name)
    if os.path.exists(dest_dir) and not args.force:
        fail("里程碑已存在（如需覆盖加 --force）: %s" % dest_dir, 1)
    os.makedirs(dest_dir, exist_ok=True)
    dest_file = os.path.join(dest_dir, os.path.basename(args.src))
    try:
        shutil.copyfile(args.src, dest_file)
    except OSError as e:
        fail("复制失败: %s" % e, 1)
    digest = sha256_file(dest_file)
    manifest = {
        "name": args.name,
        "source": args.src.replace("\\", "/"),
        "file": os.path.basename(args.src),
        "dest": dest_file.replace("\\", "/"),
        "sha256": digest,
        "bytes": os.path.getsize(dest_file),
        "counts": counts_of(dest_file),
        "created": datetime.datetime.now(datetime.timezone.utc).strftime(
            "%Y-%m-%dT%H:%M:%SZ"),
    }
    manifest_path = os.path.join(dest_dir, "MANIFEST.json")
    with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(json.dumps({"success": True,
                      "dest": dest_file.replace("\\", "/"),
                      "manifest": manifest_path.replace("\\", "/"),
                      "sha256": digest,
                      "counts": manifest["counts"]},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()