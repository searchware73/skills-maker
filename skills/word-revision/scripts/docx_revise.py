#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docx_revise.py — word-revision 修订引擎 v3.0.0（run 级 splice，保对象）

定位：DOCX 写回能力的唯一底座。只改纯文本段落的目标 run，绝不触碰图片/脚注/
超链接/书签/域/批注锚点/既有修订；未改段落与含对象段落一律不动（后者记 manual）。

用法：
  # 1) 先看段落清单（1:1 映射，不靠 md 模糊匹配）
  python docx_revise.py --src in.docx --list-paragraphs
  # 2) 结构化编辑清单（推荐）
  python docx_revise.py --src in.docx --out out.docx --edits edits.json [--author 整备]
  # 3) 简式单段编辑
  python docx_revise.py --src in.docx --out out.docx \
      --paragraph-id document:12 --old-text "旧句。" --new-text "新句。"
  # 4) 预演 / 回滚
  python docx_revise.py --src in.docx --out out.docx --edits edits.json --dry-run
  python docx_revise.py --out out.docx --rollback

edits.json：[{"paragraph_id": "document:12", "old": "...", "new": "..."}]，
也接受 {"edits": [...]} 包装。paragraph_id 来自 --list-paragraphs：
  document:N / headerN:N / footerN:N / footnotes:N（N 为该部件内 w:p 的 0 基序号）。

安全约束（硬性）：
  - old 必须与当前段落可见文本完全一致，否则记 ambiguous，不猜不改；
  - 段落含 drawing/pict/object/footnoteReference/endnoteReference/hyperlink/
    bookmarkStart|End/fldSimple/instrText/fldChar/commentReference|RangeStart|RangeEnd/
    br/tab/sym/sdt/既有 ins|del → 记 manual（跳过，转人工/Word COM）；
  - 应用前后核对 media/drawing/tables/footnotes/comments/ext_rels，不一致不写回（exit 3）；
  - 源文件绝不修改；输出与源相同时拒绝；写入用同盘临时文件 + os.replace；
  - 若输出文件已存在，先备份为 <out>.bak（--rollback 复原）。

stdout（JSON）：
  {"success": true, "dry_run": false, "src": "...", "out": "...",
   "applied": [...], "skipped": [...], "manual": [...], "ambiguous": [...],
   "missing": [...], "complete": true, "counts_before": {...},
   "counts_after": {...}, "verified": true, "report": "..."}

退出码：0=成功（含部分 manual/ambiguous，见 complete）；1=输入错误（文件/JSON/回滚备份缺失）；
3=对象计数校验失败，未写回；2=参数错误。
"""
import argparse
import datetime
import io
import json
import os
import re
import shutil
import sys
import tempfile
import zipfile
from copy import deepcopy

from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import docx_counts  # noqa: E402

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
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def q(tag):
    return "{%s}%s" % (W, tag)


# 命中即不自动改写（转 manual）：对象、域、锚点、非文本内容、既有修订
BAD_TAGS = {
    q("drawing"), q("pict"), q("object"),
    q("footnoteReference"), q("endnoteReference"),
    q("hyperlink"), q("bookmarkStart"), q("bookmarkEnd"),
    q("fldSimple"), q("instrText"), q("fldChar"),
    q("commentReference"), q("commentRangeStart"), q("commentRangeEnd"),
    q("br"), q("tab"), q("sym"), q("sdt"),
    q("ins"), q("del"),
}


def fail(msg, code=2):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


# ────────────────────────── 部件与段落 ──────────────────────────

def part_names(names):
    """返回需要处理的部件名列表（document + header/footer + footnotes）。"""
    parts = ["word/document.xml"]
    for n in sorted(names):
        if re.fullmatch(r"word/header\d*\.xml", n) or \
           re.fullmatch(r"word/footer\d*\.xml", n) or n == "word/footnotes.xml":
            parts.append(n)
    return parts


def part_key(name):
    return os.path.basename(name)[:-4]  # document / header1 / footer2 / footnotes


def footnote_id(el):
    p = el.getparent()
    while p is not None:
        if p.tag == q("footnote"):
            try:
                return int(p.get(q("id")))
            except (TypeError, ValueError):
                return None
        p = p.getparent()
    return None


def list_paragraphs(root, key):
    """按文档序取 w:p；footnotes 部件跳过分隔脚注（id<1）。"""
    out = []
    for p in root.iter(q("p")):
        if key == "footnotes":
            fid = footnote_id(p)
            if fid is None or fid < 1:
                continue
        out.append(p)
    return out


def visible_text(p):
    """可见文本 = 全部 w:t 拼接（w:del 内是 delText，不含 w:t）。"""
    return "".join(t.text or "" for t in p.iter(q("t")))


def is_protected(p):
    """含对象/域/锚点/非文本/既有修订，或位于内容控件内 → 不自动改写。"""
    anc = p.getparent()
    while anc is not None:
        if anc.tag == q("sdt"):
            return True
        anc = anc.getparent()
    for el in p.iter():
        if el is p:
            continue
        if el.tag in BAD_TAGS:
            return True
    return False


def collect_runs(p):
    """[(run元素, 文本, rPr元素或None)]，按文档序。"""
    runs = []
    for r in p.iter(q("r")):
        text = "".join(t.text or "" for t in r.iter(q("t")))
        if text:
            runs.append((r, text, r.find(q("rPr"))))
    return runs


def slice_parts(runs, start, end):
    """可见文本区间 [start,end) → [(rPr, text)]，保留原 run 的格式。"""
    out = []
    pos = 0
    for _r, text, rpr in runs:
        rs, re_ = pos, pos + len(text)
        s, e = max(rs, start), min(re_, end)
        if s < e:
            out.append((rpr, text[s - rs:e - rs]))
        pos = re_
        if pos >= end:
            break
    return out


def make_run(text, rpr):
    r = etree.Element(q("r"))
    if rpr is not None:
        r.append(deepcopy(rpr))
    t = etree.SubElement(r, q("t"))
    t.set(XML_SPACE, "preserve")
    t.text = text
    return r


def make_revision(kind, text, rpr, author, date, rid):
    """kind ∈ {"ins","del"}；del 内用 w:delText。"""
    rev = etree.Element(q(kind))
    rev.set(q("id"), str(rid))
    rev.set(q("author"), author)
    rev.set(q("date"), date)
    r = etree.Element(q("r"))
    if rpr is not None:
        r.append(deepcopy(rpr))
    t = etree.SubElement(r, q("delText" if kind == "del" else "t"))
    t.set(XML_SPACE, "preserve")
    t.text = text
    rev.append(r)
    return rev


def splice(p, old, new, author, date, id_alloc):
    """公共前缀/后缀保留为普通 run，中间变更段包一对 w:del/w:ins。"""
    runs = collect_runs(p)
    pref = 0
    while pref < len(old) and pref < len(new) and old[pref] == new[pref]:
        pref += 1
    suff = 0
    while suff < len(old) - pref and suff < len(new) - pref \
            and old[-1 - suff] == new[-1 - suff]:
        suff += 1
    old_mid = old[pref:len(old) - suff]
    new_mid = new[pref:len(new) - suff]
    if not old_mid and not new_mid:
        return False
    prefix = slice_parts(runs, 0, pref)
    suffix = slice_parts(runs, len(old) - suff, len(old))
    mid_rpr = runs[0][2] if runs else None
    pos = 0
    for _r, text, rpr in runs:
        if pos <= pref < pos + len(text):
            mid_rpr = rpr
            break
        pos += len(text)
    for child in list(p):
        if child.tag != q("pPr"):
            p.remove(child)
    for rpr, text in prefix:
        p.append(make_run(text, rpr))
    if old_mid:
        p.append(make_revision("del", old_mid, mid_rpr, author, date, id_alloc()))
    if new_mid:
        p.append(make_revision("ins", new_mid, mid_rpr, author, date, id_alloc()))
    for rpr, text in suffix:
        p.append(make_run(text, rpr))
    return True


def next_id_factory(roots):
    max_id = 0
    for root in roots.values():
        for el in root.iter():
            if el.tag in (q("ins"), q("del")):
                try:
                    max_id = max(max_id, int(el.get(q("id")) or 0))
                except (TypeError, ValueError):
                    pass
    counter = [max_id]

    def alloc():
        counter[0] += 1
        return counter[0]

    return alloc


def ensure_track_revisions(settings_bytes):
    if not settings_bytes:
        return settings_bytes
    root = etree.fromstring(settings_bytes)
    if root.find(q("trackRevisions")) is None:
        etree.SubElement(root, q("trackRevisions"))
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                          standalone=True)


# ────────────────────────── 读写 ──────────────────────────

def load_roots(zf, parts):
    return {p: etree.fromstring(zf.read(p)) for p in parts}


def write_zip(src, dst_tmp, replacements):
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst_tmp, "w") as zout:
        for info in zin.infolist():
            data = replacements.get(info.filename)
            if data is None:
                with zin.open(info.filename) as fin:
                    zout.writestr(info, fin.read())
            else:
                zout.writestr(info, data)


def load_edits(args):
    if args.old_text is not None or args.new_text is not None:
        if args.old_text is None or args.new_text is None:
            fail("--old-text 与 --new-text 须同时提供", 2)
        if not args.paragraph_id:
            fail("简式编辑须提供 --paragraph-id（见 --list-paragraphs）", 2)
        return [{"paragraph_id": args.paragraph_id,
                 "old": args.old_text, "new": args.new_text}]
    if not args.edits:
        fail("须提供 --edits FILE 或 --old-text/--new-text", 2)
    try:
        with open(args.edits, encoding="utf-8-sig") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        fail("读取 --edits 失败: %s" % e, 1)
    if isinstance(data, dict):
        data = data.get("edits", [])
    if not isinstance(data, list) or not data:
        fail("--edits 须为非空数组（或 {\"edits\": [...]}）", 1)
    out = []
    for i, e in enumerate(data):
        if not isinstance(e, dict) or \
                not all(isinstance(e.get(k), str) for k in ("paragraph_id", "old", "new")):
            fail("--edits 第 %d 条缺少 paragraph_id/old/new 字符串字段" % (i + 1), 1)
        out.append({"paragraph_id": e["paragraph_id"], "old": e["old"],
                    "new": e["new"]})
    return out


# ────────────────────────── 命令 ──────────────────────────

def cmd_list(src):
    if not os.path.isfile(src):
        fail("源文件不存在: %s" % src, 1)
    try:
        with zipfile.ZipFile(src) as zf:
            parts = part_names(zf.namelist())
            roots = load_roots(zf, parts)
    except (OSError, zipfile.BadZipFile) as e:
        fail("不是有效的 DOCX（zip）文件: %s" % e, 1)
    items = []
    for path in parts:
        key = part_key(path)
        for i, p in enumerate(list_paragraphs(roots[path], key)):
            items.append({
                "paragraph_id": "%s:%d" % (key, i),
                "para_id": p.get("{%s}paraId" % W14),
                "text": visible_text(p),
                "protected": is_protected(p),
            })
    print(json.dumps({"success": True, "src": src.replace("\\", "/"),
                      "paragraphs": items}, ensure_ascii=False, indent=2))


def cmd_rollback(out):
    if not out:
        fail("--rollback 须提供 --out（应用时使用的输出路径）", 2)
    bak = out + ".bak"
    if not os.path.isfile(bak):
        fail("未找到回滚备份: %s" % bak, 1)
    os.replace(bak, out)
    print(json.dumps({"success": True, "restored": out.replace("\\", "/")},
                     ensure_ascii=False, indent=2))


def cmd_apply(args):
    src, out = args.src, args.out
    if not src or not out:
        fail("--apply 须提供 --src 与 --out", 2)
    if not os.path.isfile(src):
        fail("源文件不存在: %s" % src, 1)
    if os.path.abspath(src) == os.path.abspath(out):
        fail("输出路径不能与源文件相同（源文件只读）", 1)
    edits = load_edits(args)
    try:
        with zipfile.ZipFile(src) as zf:
            parts = part_names(zf.namelist())
            roots = load_roots(zf, parts)
            counts_before = docx_counts.counts_from_zip(zf)
    except (OSError, zipfile.BadZipFile) as e:
        fail("不是有效的 DOCX（zip）文件: %s" % e, 1)

    id_map = {}
    for path in parts:
        key = part_key(path)
        for i, p in enumerate(list_paragraphs(roots[path], key)):
            id_map["%s:%d" % (key, i)] = p

    alloc = next_id_factory(roots)
    date = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    applied, skipped, manual, ambiguous, missing = [], [], [], [], []
    for e in edits:
        pid = e["paragraph_id"]
        p = id_map.get(pid)
        if p is None:
            missing.append({"paragraph_id": pid, "reason": "段落 ID 不存在"})
            continue
        cur = visible_text(p)
        if cur != e["old"]:
            ambiguous.append({"paragraph_id": pid,
                              "reason": "old 与当前可见文本不一致，未改",
                              "expected": e["old"][:80],
                              "current": cur[:80]})
            continue
        if is_protected(p):
            manual.append({"paragraph_id": pid,
                           "reason": "含对象/域/锚点/非文本/既有修订，需人工或 Word COM"})
            continue
        if e["old"] == e["new"]:
            skipped.append({"paragraph_id": pid, "reason": "old == new"})
            continue
        if splice(p, e["old"], e["new"], args.author, date, alloc):
            applied.append({"paragraph_id": pid})
        else:
            skipped.append({"paragraph_id": pid, "reason": "无可见差异"})

    result = {
        "success": True,
        "dry_run": bool(args.dry_run),
        "src": src.replace("\\", "/"),
        "out": out.replace("\\", "/"),
        "author": args.author,
        "applied": applied,
        "skipped": skipped,
        "manual": manual,
        "ambiguous": ambiguous,
        "missing": missing,
        "complete": not (manual or ambiguous or missing),
        "counts_before": counts_before,
        "counts_after": None,
        "verified": False,
        "report": None,
    }

    if args.dry_run:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    replacements = {
        path: etree.tostring(roots[path], xml_declaration=True,
                             encoding="UTF-8", standalone=True)
        for path in parts
    }
    with zipfile.ZipFile(src) as zf:
        if "word/settings.xml" in zf.namelist():
            settings = ensure_track_revisions(zf.read("word/settings.xml"))
            if settings:
                replacements["word/settings.xml"] = settings

    out_dir = os.path.dirname(os.path.abspath(out)) or "."
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".revise_", suffix=".docx", dir=out_dir)
    os.close(fd)
    try:
        write_zip(src, tmp, replacements)
        counts_after = docx_counts.counts_path(tmp)
        result["counts_after"] = counts_after
        if counts_after != counts_before:
            print("错误：对象计数变化，拒绝写回。before=%s after=%s"
                  % (json.dumps(counts_before, ensure_ascii=False),
                     json.dumps(counts_after, ensure_ascii=False)),
                  file=sys.stderr)
            sys.exit(3)
        if os.path.exists(out):
            shutil.copyfile(out, out + ".bak")
        os.replace(tmp, out)
        result["verified"] = True
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

    report_path = args.report or (out + ".revreport.json")
    with open(report_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    result["report"] = report_path.replace("\\", "/")
    print(json.dumps(result, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="word-revision 修订引擎 v3.0.0（run 级 splice，保对象）")
    parser.add_argument("--src", metavar="FILE", help="源 DOCX（只读）")
    parser.add_argument("--out", metavar="FILE", help="输出 DOCX")
    parser.add_argument("--edits", metavar="FILE",
                        help="结构化编辑清单 JSON（[{paragraph_id,old,new}]）")
    parser.add_argument("--paragraph-id", metavar="ID",
                        help="简式编辑的段落 ID（如 document:12）")
    parser.add_argument("--old-text", metavar="TEXT", help="简式编辑：原文")
    parser.add_argument("--new-text", metavar="TEXT", help="简式编辑：新文")
    parser.add_argument("--author", metavar="NAME", default="Claude",
                        help="修订作者（默认 Claude）")
    parser.add_argument("--dry-run", action="store_true", help="只输出计划，不写盘")
    parser.add_argument("--report", metavar="FILE", help="报告路径（默认 <out>.revreport.json）")
    parser.add_argument("--rollback", action="store_true",
                        help="用 <out>.bak 复原已应用输出")
    parser.add_argument("--list-paragraphs", action="store_true",
                        help="列出段落 ID/可见文本/保护标记（1:1 映射用）")
    args = parser.parse_args()

    if args.list_paragraphs:
        if not args.src:
            fail("--list-paragraphs 须提供 --src", 2)
        cmd_list(args.src)
    elif args.rollback:
        cmd_rollback(args.out)
    else:
        cmd_apply(args)


if __name__ == "__main__":
    main()