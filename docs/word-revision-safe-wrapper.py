#!/usr/bin/env python3
"""
word-revision 安全包装参考实现（interim, not a replacement skill）

用途：在 word_revision_tool.py 修复前，安全地把纯文本段落的修订应用到 DOCX。
核心经验：
  1. 未改段落必须直接跳过，绝不能调用会清空段落的 apply_revision_to_paragraph。
  2. 含图片/脚注/超链接/书签/域/批注引用的段落默认跳过（manual）。
  3. 1:1 段落映射：从 DOCX 的 doc.paragraphs 生成段落清单，不靠 md 模糊匹配。
  4. 应用前后核对 media/drawing/footnotes/comments/ext_rels；不一致即失败。
  5. 只对纯文本段落生效；被改段落仍可能丢失 run 级格式。

用法：
  python word-revision-safe-wrapper.py <原docx> <优化md> <输出docx> [--author 整备]
"""

import argparse
import importlib.util
import os
import re
import sys
import zipfile

from docx.oxml.ns import qn

BAD_TAGS = [
    qn("w:drawing"), qn("w:pict"), qn("w:object"),
    qn("w:footnoteReference"), qn("w:endnoteReference"),
    qn("w:hyperlink"), qn("w:bookmarkStart"), qn("w:fldSimple"),
    qn("w:instrText"), qn("w:commentReference"),
]


def load_tool(path):
    spec = importlib.util.spec_from_file_location("wrtool", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def has_objects(para):
    return any(para._element.findall(".//" + tag) for tag in BAD_TAGS)


def metrics(path):
    z = zipfile.ZipFile(path)
    doc = z.read("word/document.xml").decode("utf-8", "ignore")
    media = [n for n in z.namelist() if n.startswith("word/media/")]
    fn = z.read("word/footnotes.xml").decode("utf-8", "ignore") if "word/footnotes.xml" in z.namelist() else ""
    fn_ids = [i for i in re.findall(r'<w:footnote [^>]*w:id="(-?\d+)"', fn) if int(i) > 0]
    cm = z.read("word/comments.xml").decode("utf-8", "ignore") if "word/comments.xml" in z.namelist() else ""
    rels = z.read("word/_rels/document.xml.rels").decode("utf-8", "ignore")
    return {
        "media": len(media),
        "drawing": doc.count("<w:drawing>"),
        "footnotes": len(fn_ids),
        "comments": len(re.findall(r"<w:comment ", cm)),
        "ext_rels": len(re.findall(r'TargetMode="External"', rels)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("docx")
    ap.add_argument("md")
    ap.add_argument("out")
    ap.add_argument("--author", default="整备")
    ap.add_argument("--tool", default=os.path.expanduser("~/.claude/skills/word-revision/word_revision_tool.py"))
    args = ap.parse_args()

    tool = load_tool(args.tool)
    before = metrics(args.docx)

    doc = tool.Document(args.docx)
    tool.enable_track_revisions(doc)
    revised = tool.extract_paragraphs_from_md(tool.read_md_content(args.md))
    original = [p for p in doc.paragraphs if p.text.strip()]

    if len(original) != len(revised):
        print(f"ERROR: paragraph count mismatch: {len(original)} vs {len(revised)}")
        sys.exit(2)

    applied = skipped_equal = skipped_objects = 0
    for para, new in zip(original, revised):
        old = para.text.strip().replace("\n", " ").replace("\r", " ")
        if old == new:
            skipped_equal += 1
            continue
        if has_objects(para):
            skipped_objects += 1
            print("SKIP object paragraph:", old[:40])
            continue
        tool.apply_revision_to_paragraph(para, old, new, args.author)
        applied += 1

    doc.save(args.out)
    after = metrics(args.out)

    print(f"applied={applied} skipped_equal={skipped_equal} skipped_objects={skipped_objects}")
    print("before", before)
    print("after ", after)
    if before != after:
        print("ERROR: object counts changed; do not use output")
        sys.exit(3)
    print("OK:", args.out)


if __name__ == "__main__":
    main()