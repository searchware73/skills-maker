#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docx_comments.py — Word 批注注入/删除/审计/清理（word-revision v3.1.0）

用途：事实核查后「无法确认」的条目保留原文、加批注「请核实：…」；
批注是给作者的待办，不是审阅结论。

OOXML 要点（交接 8.3 全部踩坑已固化）：
  - 删除批注：删 w:comment + commentRangeStart/End/Reference 锚点；
    锚点可能在 w:hyperlink 内，必须 p.iter()；只匹配 comment* 标签
    （w:footnoteReference 等可能共享数字 id，误删会损坏文档）。
  - 删除批注时**保留** commentsIds/commentsExtended/commentsExtensible 条目
    （Word 自己删除时也保留；手工删这些元数据可能损坏）。
  - 新增批注**不写** commentsIds/Extended/Extensible；Word 对新增批注不写这些条目。
  - 批注段落需 pStyle "af5" + w:annotationRef run，否则 Word 可能报损坏。
  - 整段锚定 + 批注文字引用原句，比精确切分 run 更稳。
  - 必须用 Word 打开验证 Comments.Count（zip/XML 通过 ≠ Word 通过）。

子命令：
  add    --src in.docx --out out.docx --comments-json FILE [--author 整备] [--initials ZB]
         comments.json：{"0基段落索引": "批注文字", ...}（word/document.xml 的 w:p 顺序）
  delete --src in.docx --out out.docx --ids 39,40
  audit  --src in.docx [--output report.md]
  clean  --src in.docx --out out.docx [--delete-flagged] [--report FILE]
         clean 删除空批注；--delete-flagged 同时删除命中内部术语的批注（F-编号/
         fact-ledger/A-B 分级/本地路径/章节汇总），报告列出删除原因。

stdout（JSON）：{"success": true, "mode": ..., "comments": N, "anchors": {...}, ...}
退出码：0=成功；1=输入/解析错误；2=参数错误；3=锚点不一致（audit 严格模式）。
"""
import argparse
import datetime
import io
import json
import os
import re
import sys
import tempfile
import zipfile

from lxml import etree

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
REL_COMMENTS = ("http://schemas.openxmlformats.org/officeDocument/2006/"
                "relationships/comments")
CT_COMMENTS = ("application/vnd.openxmlformats-officedocument."
               "wordprocessingml.comments+xml")
COMMENT_PART = "word/comments.xml"
MARKERS = [
    (re.compile(r"F-\d+"), "内部台账编号"),
    (re.compile(r"fact-ledger|term-bank|\.csv", re.IGNORECASE), "内部文件引用"),
    (re.compile(r"A/B\s*级?|A级来源|B级来源"), "来源分级术语"),
    (re.compile(r"[A-Za-z]:[\\/]|/Users/|/home/"), "本地路径"),
    (re.compile(r"本章仍有|待核事实共|详见"), "章节汇总/内部指代"),
]
ANCHOR_TAGS = {"commentRangeStart", "commentRangeEnd", "commentReference"}


def q(tag):
    return "{%s}%s" % (W, tag)


def local(tag):
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def ptext(p):
    return "".join(t.text or "" for t in p.iter(q("t")))


def para_list(root):
    return list(root.iter(q("p")))


def comment_text(el):
    return "".join(t.text or "" for t in el.iter(q("t")))


def comment_ids(root):
    return [int(c.get(q("id"))) for c in root.iter(q("comment"))
            if c.get(q("id")) is not None]


def anchors_by_id(doc_root):
    out = {}
    for el in doc_root.iter():
        if local(el.tag) in ANCHOR_TAGS:
            try:
                cid = int(el.get(q("id")))
            except (TypeError, ValueError):
                continue
            out.setdefault(cid, {"start": 0, "end": 0, "ref": 0})
            key = {"commentRangeStart": "start", "commentRangeEnd": "end",
                   "commentReference": "ref"}[local(el.tag)]
            out[cid][key] += 1
    return out


def read_zip(path):
    if not os.path.isfile(path):
        fail("文件不存在: %s" % path, 1)
    try:
        zf = zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        fail("不是有效的 DOCX（zip）: %s" % e, 1)
    return zf


def write_zip(src, dst, replacements):
    written = set()
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            written.add(info.filename)
            data = replacements.get(info.filename)
            if data is None:
                with zin.open(info.filename) as fin:
                    zout.writestr(info, fin.read())
            else:
                zout.writestr(info, data)
        # 源中不存在的新部件（如首次创建 comments.xml）
        for name, data in replacements.items():
            if name not in written:
                zout.writestr(name, data)


def save(src, out, replacements):
    out_dir = os.path.dirname(os.path.abspath(out)) or "."
    os.makedirs(out_dir, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".comments_", suffix=".docx", dir=out_dir)
    os.close(fd)
    try:
        write_zip(src, tmp, replacements)
        if os.path.exists(out):
            import shutil as _sh
            _sh.copyfile(out, out + ".bak")
        os.replace(tmp, out)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def to_bytes(root):
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                          standalone=True)


def ensure_comment_part(names, replacements, src):
    """无 comments.xml 时补部件 + content type + rels。返回 comments root。"""
    with zipfile.ZipFile(src) as zf:
        if COMMENT_PART in zf.namelist():
            root = etree.fromstring(zf.read(COMMENT_PART))
            return root
    root = etree.Element(q("comments"), nsmap={"w": W})
    if "[Content_Types].xml" in names:
        with zipfile.ZipFile(src) as zf:
            ct = etree.fromstring(zf.read("[Content_Types].xml"))
        ns = ct.nsmap.get(None) or "http://schemas.openxmlformats.org/package/2006/content-types"
        override = etree.SubElement(ct, "{%s}Override" % ns)
        override.set("PartName", "/" + COMMENT_PART)
        override.set("ContentType", CT_COMMENTS)
        replacements["[Content_Types].xml"] = to_bytes(ct)
    rels_name = "word/_rels/document.xml.rels"
    with zipfile.ZipFile(src) as zf:
        rels = etree.fromstring(zf.read(rels_name))
    ns = rels.nsmap.get(None) or ("http://schemas.openxmlformats.org/package/"
                                  "2006/relationships")
    used = {r.get("Id") for r in rels}
    n = 1
    while "rId%d" % n in used:
        n += 1
    rel = etree.SubElement(rels, "{%s}Relationship" % ns)
    rel.set("Id", "rId%d" % n)
    rel.set("Type", REL_COMMENTS)
    rel.set("Target", "comments.xml")
    replacements[rels_name] = to_bytes(rels)
    return root


def make_comment(cid, text, author, initials, date):
    c = etree.Element(q("comment"))
    c.set(q("id"), str(cid))
    c.set(q("author"), author)
    c.set(q("date"), date)
    if initials:
        c.set(q("initials"), initials)
    p = etree.SubElement(c, q("p"))
    ppr = etree.SubElement(p, q("pPr"))
    style = etree.SubElement(ppr, q("pStyle"))
    style.set(q("val"), "af5")
    r1 = etree.SubElement(p, q("r"))
    rpr1 = etree.SubElement(r1, q("rPr"))
    rstyle = etree.SubElement(rpr1, q("rStyle"))
    rstyle.set(q("val"), "annotationreference")
    etree.SubElement(r1, q("annotationRef"))
    r2 = etree.SubElement(p, q("r"))
    t = etree.SubElement(r2, q("t"))
    t.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    t.text = text
    return c


def anchor_paragraph(p, cid):
    """整段锚定：commentRangeStart 在 pPr 后，End+Reference 在段尾。"""
    start = etree.Element(q("commentRangeStart"))
    start.set(q("id"), str(cid))
    ppr = p.find(q("pPr"))
    if ppr is not None:
        ppr.addnext(start)
    else:
        p.insert(0, start)
    end = etree.SubElement(p, q("commentRangeEnd"))
    end.set(q("id"), str(cid))
    r = etree.SubElement(p, q("r"))
    rpr = etree.SubElement(r, q("rPr"))
    rstyle = etree.SubElement(rpr, q("rStyle"))
    rstyle.set(q("val"), "annotationreference")
    ref = etree.SubElement(r, q("commentReference"))
    ref.set(q("id"), str(cid))


def load_doc_parts(src):
    with zipfile.ZipFile(src) as zf:
        names = zf.namelist()
        doc = etree.fromstring(zf.read("word/document.xml"))
    return names, doc


def cmd_add(args):
    names, doc = load_doc_parts(args.src)
    paras = para_list(doc)
    try:
        with open(args.comments_json, encoding="utf-8-sig") as f:
            mapping = json.load(f)
    except (OSError, ValueError) as e:
        fail("读取 --comments-json 失败: %s" % e, 1)
    if not isinstance(mapping, dict) or not mapping:
        fail("comments.json 须为 {段落索引: 批注文字} 非空对象", 1)
    replacements = {}
    croot = ensure_comment_part(names, replacements, args.src)
    existing = comment_ids(croot)
    nxt = max(existing + [0]) + 1
    date = datetime.datetime.now(datetime.timezone.utc).strftime(
        "%Y-%m-%dT%H:%M:%SZ")
    added = []
    for key, text in sorted(mapping.items(), key=lambda kv: int(kv[0])):
        try:
            idx = int(key)
        except ValueError:
            fail("段落索引须为整数: %r" % key, 1)
        if idx < 0 or idx >= len(paras):
            fail("段落索引越界: %d（共 %d 段）" % (idx, len(paras)), 1)
        croot.append(make_comment(nxt, str(text), args.author, args.initials, date))
        anchor_paragraph(paras[idx], nxt)
        added.append({"paragraph": idx, "id": nxt})
        nxt += 1
    replacements["word/document.xml"] = to_bytes(doc)
    replacements[COMMENT_PART] = to_bytes(croot)
    save(args.src, args.out, replacements)
    print(json.dumps({"success": True, "mode": "add",
                      "src": args.src.replace("\\", "/"),
                      "out": args.out.replace("\\", "/"),
                      "added": added,
                      "comments_total": len(comment_ids(croot))},
                     ensure_ascii=False, indent=2))


def remove_comments(doc, croot, ids):
    ids = set(ids)
    for el in [e for e in doc.iter()
               if local(e.tag) in ANCHOR_TAGS and
               e.get(q("id")) is not None and
               int(e.get(q("id"))) in ids]:
        el.getparent().remove(el)
    removed = []
    for c in [e for e in croot.iter(q("comment"))
              if e.get(q("id")) is not None and int(e.get(q("id"))) in ids]:
        removed.append(int(c.get(q("id"))))
        c.getparent().remove(c)
    return removed


def cmd_delete(args):
    try:
        ids = [int(x) for x in args.ids.split(",") if x.strip()]
    except ValueError:
        fail("--ids 须为逗号分隔整数", 2)
    names, doc = load_doc_parts(args.src)
    try:
        with zipfile.ZipFile(args.src) as zf:
            croot = etree.fromstring(zf.read(COMMENT_PART))
    except KeyError:
        fail("文档没有 comments.xml: %s" % args.src, 1)
    removed = remove_comments(doc, croot, ids)
    replacements = {"word/document.xml": to_bytes(doc),
                    COMMENT_PART: to_bytes(croot)}
    save(args.src, args.out, replacements)
    print(json.dumps({"success": True, "mode": "delete",
                      "removed": removed,
                      "comments_total": len(comment_ids(croot))},
                     ensure_ascii=False, indent=2))


def audit_data(src):
    with zipfile.ZipFile(src) as zf:
        names = zf.namelist()
        doc = etree.fromstring(zf.read("word/document.xml"))
        if COMMENT_PART in names:
            croot = etree.fromstring(zf.read(COMMENT_PART))
        else:
            croot = None
    comments = []
    if croot is not None:
        for c in croot.iter(q("comment")):
            cid = int(c.get(q("id")))
            text = comment_text(c)
            marker_hits = [reason for pat, reason in MARKERS if pat.search(text)]
            comments.append({"id": cid, "text": text[:80],
                             "markers": marker_hits})
    ids = {c["id"] for c in comments}
    anchors = anchors_by_id(doc)
    problems = []
    for cid, a in anchors.items():
        if cid not in ids:
            problems.append("锚点无对应批注: id=%d" % cid)
        elif a["start"] != 1 or a["end"] != 1 or a["ref"] != 1:
            problems.append("批注锚点不完整: id=%d %s" % (cid, a))
    for cid in ids - set(anchors):
        problems.append("批注无锚点: id=%d" % cid)
    return {
        "comments": comments,
        "count": len(comments),
        "anchors": {"total_ids": len(anchors),
                    "complete": sum(1 for a in anchors.values()
                                    if a["start"] == 1 and a["end"] == 1
                                    and a["ref"] == 1)},
        "problems": problems,
        "flagged": [c for c in comments if c["markers"]],
    }


def cmd_audit(args):
    data = audit_data(args.src)
    output = None
    if args.output:
        lines = ["# 批注审计", "",
                 "- 文件：%s" % args.src.replace("\\", "/"),
                 "- 批注数：%d；锚点完整：%d/%d；问题：%d" % (
                     data["count"], data["anchors"]["complete"],
                     data["anchors"]["total_ids"], len(data["problems"])),
                 "", "## 内部术语批注（交付前须清理）", "",
                 "| id | 命中 | 内容摘录 |", "|---|---|---|"]
        for c in data["flagged"]:
            lines.append("| %d | %s | %s |" % (
                c["id"], "、".join(c["markers"]), c["text"].replace("|", "\\|")))
        lines.append("")
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        output = args.output.replace("\\", "/")
    result = {"success": True, "mode": "audit",
              "src": args.src.replace("\\", "/"),
              "comments": data["comments"], "count": data["count"],
              "anchors": data["anchors"], "problems": data["problems"],
              "flagged": data["flagged"], "output": output}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if data["problems"]:
        sys.exit(3)


def cmd_clean(args):
    names, doc = load_doc_parts(args.src)
    try:
        with zipfile.ZipFile(args.src) as zf:
            croot = etree.fromstring(zf.read(COMMENT_PART))
    except KeyError:
        fail("文档没有 comments.xml: %s" % args.src, 1)
    to_remove = []
    reasons = {}
    for c in croot.iter(q("comment")):
        cid = int(c.get(q("id")))
        text = comment_text(c).strip()
        if not text:
            to_remove.append(cid)
            reasons[cid] = "空批注"
            continue
        if args.delete_flagged:
            hits = [reason for pat, reason in MARKERS if pat.search(text)]
            if hits:
                to_remove.append(cid)
                reasons[cid] = "内部术语：" + "、".join(hits)
    removed = remove_comments(doc, croot, to_remove)
    replacements = {"word/document.xml": to_bytes(doc),
                    COMMENT_PART: to_bytes(croot)}
    save(args.src, args.out, replacements)
    report = [{"id": i, "reason": reasons.get(i, "")} for i in removed]
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"removed": report}, ensure_ascii=False, indent=2))
    print(json.dumps({"success": True, "mode": "clean",
                      "removed": report,
                      "comments_total": len(comment_ids(croot))},
                     ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(
        description="Word 批注注入/删除/审计/清理（整段锚定；不改正文）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_add = sub.add_parser("add", help="按段落索引加批注")
    p_add.add_argument("--src", required=True)
    p_add.add_argument("--out", required=True)
    p_add.add_argument("--comments-json", required=True)
    p_add.add_argument("--author", default="Claude")
    p_add.add_argument("--initials", default=None)
    p_del = sub.add_parser("delete", help="删除指定批注及其锚点（保留元数据条目）")
    p_del.add_argument("--src", required=True)
    p_del.add_argument("--out", required=True)
    p_del.add_argument("--ids", required=True)
    p_aud = sub.add_parser("audit", help="批注数量/锚点/内部术语审计")
    p_aud.add_argument("--src", required=True)
    p_aud.add_argument("--output", default=None)
    p_cl = sub.add_parser("clean", help="删除空批注（可选删除内部术语批注）")
    p_cl.add_argument("--src", required=True)
    p_cl.add_argument("--out", required=True)
    p_cl.add_argument("--delete-flagged", action="store_true")
    p_cl.add_argument("--report", default=None)
    args = parser.parse_args()

    if args.cmd == "add":
        cmd_add(args)
    elif args.cmd == "delete":
        cmd_delete(args)
    elif args.cmd == "audit":
        cmd_audit(args)
    else:
        cmd_clean(args)


if __name__ == "__main__":
    main()