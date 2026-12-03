#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docx_version_compare.py — 书稿版本对比（V1/V2/V3，文本 + 对象计数）

用途：整备前后/作者回稿后的差异概览；对象计数变化为硬信号（丢图/丢脚注即报）。

用法：
  python docx_version_compare.py --old v1.docx --new v2.docx [--output diff.md]

stdout（JSON）：
  {"success": true, "old": ..., "new": ..., "counts": {"old": {...}, "new": {...},
   "changed": {...}}, "paragraphs": {"old": N, "new": N, "equal": N,
   "replaced": N, "inserted": N, "deleted": N}, "examples": [...]}
退出码：0=成功；1=文件错误；2=参数错误。
"""
import argparse
import difflib
import importlib.util
import io
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import skill_resolver  # noqa: E402

from lxml import etree  # noqa: E402

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                      errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8",
                                      errors="replace")

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def load_counts():
    scripts = skill_resolver.require_word_revision()
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import docx_counts
    return docx_counts


def texts(path):
    with zipfile.ZipFile(path) as zf:
        root = etree.fromstring(zf.read("word/document.xml"))
    return ["".join(t.text or "" for t in p.iter("{%s}t" % W)).strip()
            for p in root.iter("{%s}p" % W)]


def main():
    parser = argparse.ArgumentParser(description="DOCX 版本对比（文本 + 对象计数）")
    parser.add_argument("--old", required=True)
    parser.add_argument("--new", required=True)
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    for p in (args.old, args.new):
        if not os.path.isfile(p):
            fail("文件不存在: %s" % p, 1)
    try:
        counts_mod = load_counts()
        c_old = counts_mod.counts_path(args.old)
        c_new = counts_mod.counts_path(args.new)
    except RuntimeError as e:
        fail(str(e), 1)
    except ValueError as e:
        fail("不是有效的 DOCX: %s" % e, 1)
    try:
        t_old, t_new = texts(args.old), texts(args.new)
    except (OSError, zipfile.BadZipFile, KeyError) as e:
        fail("不是有效的 DOCX: %s" % e, 1)

    matcher = difflib.SequenceMatcher(None, t_old, t_new)
    stats = {"old": len(t_old), "new": len(t_new), "equal": 0,
             "replaced": 0, "inserted": 0, "deleted": 0}
    examples = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            stats["equal"] += i2 - i1
        elif tag == "replace":
            stats["replaced"] += max(i2 - i1, j2 - j1)
            if len(examples) < 10:
                examples.append({"type": "replace",
                                 "old": t_old[i1][:100], "new": t_new[j1][:100]})
        elif tag == "insert":
            stats["inserted"] += j2 - j1
        elif tag == "delete":
            stats["deleted"] += i2 - i1
    changed = {k: c_new.get(k, 0) - c_old.get(k, 0) for k in c_old}
    output = None
    if args.output:
        lines = ["# 版本对比", "",
                 "- 旧：%s" % args.old.replace("\\", "/"),
                 "- 新：%s" % args.new.replace("\\", "/"), "",
                 "## 对象计数", "", "| 项 | 旧 | 新 | 变化 |", "|---|---|---|---|"]
        for k in c_old:
            lines.append("| %s | %d | %d | %+d |" % (
                k, c_old[k], c_new.get(k, 0), changed.get(k, 0)))
        lines += ["", "## 段落", "",
                  "- 旧 %d / 新 %d；相同 %d；替换 %d；新增 %d；删除 %d" % (
                      stats["old"], stats["new"], stats["equal"],
                      stats["replaced"], stats["inserted"], stats["deleted"]),
                  "", "## 替换示例", ""]
        for ex in examples:
            lines.append("- 旧：%s → 新：%s" % (ex["old"], ex["new"]))
        lines.append("")
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        output = args.output.replace("\\", "/")
    print(json.dumps({"success": True,
                      "old": args.old.replace("\\", "/"),
                      "new": args.new.replace("\\", "/"),
                      "counts": {"old": c_old, "new": c_new,
                                 "changed": changed},
                      "paragraphs": stats, "examples": examples,
                      "output": output}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()