#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docx_inventory.py — 书稿基线盘点（book-manuscript-overhaul Phase 0/G0）

输出对象计数（复用 word-revision 的 docx_counts）与段落清单（容器:序号 + 可见文本），
作为整备基线、里程碑 MANIFEST 与 1:1 编辑映射的依据。

用法：
  python docx_inventory.py --docx book.docx [--output baseline.md]

stdout（JSON）：
  {"success": true, "docx": "...", "counts": {...}, "paragraphs": [...], "output": ...}

退出码：0=成功；1=文件/解析错误（含 word-revision 未安装）；2=参数错误。
"""
import argparse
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


def q(tag):
    return "{%s}%s" % (W, tag)


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def load_counts():
    scripts = skill_resolver.require_word_revision()
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    import docx_counts
    return docx_counts


def paragraphs(doc_root):
    out = []
    for i, p in enumerate(doc_root.iter(q("p"))):
        text = "".join(t.text or "" for t in p.iter(q("t")))
        if text.strip():
            out.append({"paragraph_id": "document:%d" % i, "text": text})
    return out


def main():
    parser = argparse.ArgumentParser(description="书稿基线盘点（计数 + 段落清单）")
    parser.add_argument("--docx", required=True)
    parser.add_argument("--output", default=None, help="markdown 基线报告")
    args = parser.parse_args()

    if not os.path.isfile(args.docx):
        fail("文件不存在: %s" % args.docx, 1)
    try:
        counts_mod = load_counts()
    except RuntimeError as e:
        fail(str(e), 1)
    try:
        counts = counts_mod.counts_path(args.docx)
        with zipfile.ZipFile(args.docx) as zf:
            root = etree.fromstring(zf.read("word/document.xml"))
    except (OSError, zipfile.BadZipFile, KeyError, ValueError) as e:
        fail("不是有效的 DOCX: %s" % e, 1)

    paras = paragraphs(root)
    output = None
    if args.output:
        lines = ["# 书稿基线盘点", "",
                 "- 文件：%s" % args.docx.replace("\\", "/"),
                 "", "## 对象计数", "", "| 项 | 数 |", "|---|---|"]
        for k in ("media", "drawing", "tables", "footnotes", "comments",
                  "ext_rels"):
            lines.append("| %s | %d |" % (k, counts.get(k, 0)))
        lines += ["", "## 段落数", "", "- 非空段落：%d" % len(paras), ""]
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        output = args.output.replace("\\", "/")
    result = {"success": True, "docx": args.docx.replace("\\", "/"),
              "counts": counts, "paragraphs": paras, "output": output}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()