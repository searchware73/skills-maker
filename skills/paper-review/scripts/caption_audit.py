#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""caption_audit.py — 图/表题注三方审计（paper-review v2.2）

审计口径（交接教训：目录看着无重号，正文实际 28 图/3 表重号）：
  1. 正文题注为唯一编号源：图/表题注按 `图 N` / `表 N`（含 1.1 / 1-1）提取；
     区分 Word `SEQ` 域题注与字面题注；同类型混用告警。
  2. 图/表目录（图目录/表目录/插图目录/表格目录 节）条数与正文题注数必须一致。
  3. 交叉引用（REF 域 → 书签）目标必须可解析。
  4. 重号、编号断档（按层级前缀分组检查）。

用法：
  python caption_audit.py --docx paper.docx [--output caption_audit.md]

stdout（JSON）：
  {"success": true, "docx": "...", "body": {"figure": [...], "table": [...]},
   "toc": {"figure": [...], "table": [...]}, "refs": {"total": N, "unresolved": [...]},
   "findings": [...], "counts": {...}}

退出码：0=成功（含发现）；1=文件/解析失败；2=参数错误。
"""
import argparse
import io
import json
import os
import re
import sys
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


def q(tag):
    return "{%s}%s" % (W, tag)


CAP_RE = re.compile(r"^\s*(图|表)\s*(\d+(?:[.\-]\d+)?)")
TOC_HEADERS = {"图目录", "表目录", "插图目录", "表格目录", "图索引", "表索引"}
HEADING_TEXT_RE = re.compile(r"^(第.{1,12}章|附录|参考文献|致谢|结语|前言)")
REF_RE = re.compile(r"REF\s+([^\s\\]+)")


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def ptext(p):
    return "".join(t.text or "" for t in p.iter(q("t")))


def pstyle(p):
    v = p.find("./" + q("pPr") + "/" + q("pStyle"))
    return v.get(q("val")) if v is not None else None


def has_seq(p):
    for el in p.iter():
        if el.tag == q("fldSimple"):
            if "SEQ" in (el.get(q("instr")) or ""):
                return True
        elif el.tag == q("instrText"):
            if "SEQ" in (el.text or ""):
                return True
    return False


def refs_in(p):
    out = []
    for el in p.iter():
        if el.tag == q("fldSimple"):
            instr = el.get(q("instr")) or ""
            out += REF_RE.findall(instr)
        elif el.tag == q("instrText"):
            out += REF_RE.findall(el.text or "")
    return out


def parse_caption(text):
    m = CAP_RE.match(text)
    if not m:
        return None
    kind = "figure" if m.group(1) == "图" else "table"
    return kind, m.group(2)


def collect(root):
    paras = list(root.iter(q("p")))
    body = {"figure": [], "table": []}
    toc = {"figure": [], "table": []}
    toc_active = None
    bookmarks = set()
    for bm in root.iter(q("bookmarkStart")):
        name = bm.get(q("name"))
        if name:
            bookmarks.add(name)
    refs = []
    findings = []
    for idx, p in enumerate(paras):
        text = ptext(p).strip()
        if not text:
            continue
        # 书签/引用
        refs.extend(refs_in(p))
        # 目录节切换
        if text.replace(" ", "") in TOC_HEADERS:
            toc_active = "table" if text.replace(" ", "").startswith("表") \
                else "figure"
            continue
        if toc_active and (HEADING_TEXT_RE.match(text) or
                           (pstyle(p) or "").lower().startswith("heading")):
            toc_active = None
        cap = parse_caption(text)
        if cap and toc_active:
            toc[cap[0]].append({"number": cap[1], "text": text[:60]})
            continue
        if cap:
            body[cap[0]].append({
                "number": cap[1], "text": text[:60], "seq": has_seq(p),
                "index": idx})
    # 重号
    for kind in ("figure", "table"):
        seen = {}
        for c in body[kind]:
            seen[c["number"]] = seen.get(c["number"], 0) + 1
        for num, cnt in seen.items():
            if cnt > 1:
                findings.append({
                    "type": "duplicate", "kind": kind, "number": num,
                    "severity": "warn",
                    "detail": "正文%s题注重号 %s（%d 次）" % (
                        "图" if kind == "figure" else "表", num, cnt)})
        seqs = [c["seq"] for c in body[kind]]
        if seqs and any(seqs) and not all(seqs):
            findings.append({
                "type": "mixed_seq", "kind": kind, "severity": "warn",
                "detail": "%s题注同时存在 SEQ 域与字面编号（正文需统一）" % (
                    "图" if kind == "figure" else "表")})
        # 目录 vs 正文
        if toc[kind] and len(toc[kind]) != len(body[kind]):
            findings.append({
                "type": "toc_mismatch", "kind": kind, "severity": "warn",
                "detail": "%s：正文题注 %d 条 ≠ 目录 %d 条" % (
                    "图" if kind == "figure" else "表",
                    len(body[kind]), len(toc[kind]))})
        # 编号连续（按层级前缀分组）
        groups = {}
        for c in body[kind]:
            parts = re.split(r"[.\-]", c["number"])
            prefix = ".".join(parts[:-1])
            try:
                groups.setdefault(prefix, []).append(int(parts[-1]))
            except ValueError:
                pass
        for prefix, nums in groups.items():
            nums_sorted = sorted(set(nums))
            missing = [n for n in range(1, max(nums_sorted) + 1)
                       if n not in nums_sorted]
            if missing:
                findings.append({
                    "type": "gap", "kind": kind, "severity": "info",
                    "detail": "%s编号断档（前缀 %s）：缺 %s" % (
                        "图" if kind == "figure" else "表",
                        prefix or "全局", missing[:10])})
    unresolved = sorted({r for r in refs if r not in bookmarks})
    if unresolved:
        findings.append({
            "type": "unresolved_ref", "severity": "warn",
            "detail": "交叉引用目标不存在：%s" % ", ".join(unresolved[:10])})
    return {
        "body": body,
        "toc": toc,
        "refs": {"total": len(refs), "unresolved": unresolved},
        "findings": findings,
    }


def write_report(path, docx, data):
    f = data["findings"]
    lines = [
        "# caption_audit — 图/表题注审计", "",
        "- 文件：%s" % docx.replace("\\", "/"),
        "- 正文题注：图 %d / 表 %d；目录：图 %d / 表 %d" % (
            len(data["body"]["figure"]), len(data["body"]["table"]),
            len(data["toc"]["figure"]), len(data["toc"]["table"])),
        "- 交叉引用：%d（未解析 %d）" % (
            data["refs"]["total"], len(data["refs"]["unresolved"])),
        "- 发现：%d" % len(f), "",
        "## 发现清单", "",
        "| 类型 | 图/表 | 级别 | 说明 |", "|---|---|---|---|",
    ]
    for item in f:
        lines.append("| %s | %s | %s | %s |" % (
            item["type"], item.get("kind", "-"), item["severity"],
            item["detail"].replace("|", "\\|")))
    lines.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="图/表题注三方审计（正文 vs 目录 vs 交叉引用）")
    parser.add_argument("--docx", metavar="FILE", required=True)
    parser.add_argument("--output", metavar="FILE", default=None)
    args = parser.parse_args()

    if not os.path.isfile(args.docx):
        fail("文件不存在: %s" % args.docx, 1)
    try:
        with zipfile.ZipFile(args.docx) as zf:
            root = etree.fromstring(zf.read("word/document.xml"))
    except (OSError, zipfile.BadZipFile, KeyError) as e:
        fail("不是有效的 DOCX: %s" % e, 1)

    data = collect(root)
    report = None
    if args.output:
        try:
            write_report(args.output, args.docx, data)
            report = args.output.replace("\\", "/")
        except OSError as e:
            fail("报告写入失败: %s" % e, 1)
    result = {
        "success": True,
        "docx": args.docx.replace("\\", "/"),
        "body": data["body"],
        "toc": data["toc"],
        "refs": data["refs"],
        "findings": data["findings"],
        "counts": {
            "body_figure": len(data["body"]["figure"]),
            "body_table": len(data["body"]["table"]),
            "toc_figure": len(data["toc"]["figure"]),
            "toc_table": len(data["toc"]["table"]),
        },
        "output": report,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()