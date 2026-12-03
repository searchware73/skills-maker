#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docx_counts.py — DOCX 对象计数（word-revision 底座）

计数项（供修订引擎前后校验，也可独立做基线盘点）：
  media        word/media/ 下文件数
  drawing      正文 <w:drawing 出现次数（图片/图形/文本框容器）
  tables       <w:tbl> 出现次数
  footnotes    word/footnotes.xml 中 w:id>0 的脚注数
  comments     word/comments.xml 中 w:comment 数
  ext_rels     word/_rels/document.xml.rels 中 TargetMode="External" 数

用法：
  python docx_counts.py <file.docx>
  python docx_counts.py <file.docx> --json      # 仅输出去重后的 JSON（同默认）
  python docx_counts.py --help

stdout（JSON）：{"success": true, "path": ..., "counts": {...}}
退出码：0=成功；1=文件不可读/不是 zip；2=参数错误。

实现走 zipfile 直读 XML，不依赖 python-docx，可处理大文档（不整份加载为对象模型）。
"""
import argparse
import io
import json
import re
import sys
import zipfile

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                      errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8",
                                      errors="replace")

COUNT_KEYS = ("media", "drawing", "tables", "footnotes", "comments", "ext_rels")

FOOTNOTE_RE = re.compile(r'<w:footnote\b[^>]*\bw:id="(-?\d+)"')
COMMENT_RE = re.compile(r"<w:comment\b[^>]*\bw:id=")


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def _read(zf, name):
    if name not in zf.namelist():
        return ""
    return zf.read(name).decode("utf-8", "ignore")


def counts_from_zip(zf):
    """zipfile.ZipFile → 计数字典。"""
    names = set(zf.namelist())
    doc = _read(zf, "word/document.xml")
    fn = _read(zf, "word/footnotes.xml")
    cm = _read(zf, "word/comments.xml")
    rels = _read(zf, "word/_rels/document.xml.rels")
    return {
        "media": len([n for n in names
                      if n.startswith("word/media/") and not n.endswith("/")]),
        "drawing": doc.count("<w:drawing"),
        "tables": doc.count("<w:tbl>") + doc.count("<w:tbl "),
        "footnotes": len([i for i in FOOTNOTE_RE.findall(fn) if int(i) > 0]),
        "comments": len(COMMENT_RE.findall(cm)),
        "ext_rels": rels.count('TargetMode="External"'),
    }


def counts_path(path):
    """路径 → 计数字典；不可读时抛 ValueError。"""
    try:
        with zipfile.ZipFile(path) as zf:
            return counts_from_zip(zf)
    except (OSError, zipfile.BadZipFile) as e:
        raise ValueError("不是有效的 DOCX（zip）文件: %s" % e)


def main():
    parser = argparse.ArgumentParser(
        description="DOCX 对象计数（media/drawing/tables/footnotes/comments/ext_rels）")
    parser.add_argument("docx", metavar="<file.docx>", help="DOCX 路径")
    parser.add_argument("--json", action="store_true",
                        help="输出 JSON（默认即 JSON，保留参数兼容）")
    args = parser.parse_args()
    try:
        counts = counts_path(args.docx)
    except ValueError as e:
        fail(str(e), 1)
    result = {"success": True, "path": args.docx.replace("\\", "/"),
              "counts": counts}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()