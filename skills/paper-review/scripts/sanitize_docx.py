#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sanitize_docx.py — DOCX 敏感信息/作者元数据预清理（paper-review Step 0.0b，v2.2）

背景：论文/书稿 DOCX 常在元数据层携带不应外发的信息（图片 alt 的本地盘符路径、
docProps 作者、批注作者、people.xml、图片 EXIF/XMP）。本脚本在转换为 draft.md
**之前**清理，避免 draft/figures 继承泄漏。

绝对边界：**只动元数据，不动可见正文**（w:t 永不修改）；像素数据不变
（JPEG 比较顶层 SOS 至 EOF 的 SHA-256；PNG 比较 IDAT 载荷 SHA-256），
不一致则拒绝写回。

子命令：
  scan    <docx>                     扫描泄漏（不写盘）；0=无 / 2=有发现
  clean   <docx> [--scope metadata|images|all] [--dry-run] [--no-backup]
                [--keep-image-credits] [--docprops-all] [--keywords A,B]
                [--show-values] [--report FILE] [--manifest FILE]
                                     清理；0=无需清理 / 1=已清理 / 2=仍有需人工裁决
  verify  <docx> [--against BACKUP]  复核（0=clean / 1=仍有可清理项 / 3=像素校验失败）

参数：
  --scope metadata|images|all   清理范围（默认 all）
  --dry-run                     只输出计划
  --no-backup                   不生成 <docx>.orig.docx 备份（敏感清理可选用）
  --keep-image-credits          保留图片 APP1（EXIF/XMP 中的摄影者/版权）
  --docprops-all                同时清 title/subject/keywords/description/Company/Manager
  --keywords A,B                可见正文关键词扫描（只报告、不修改）
  --show-values                 报告/清单中显示原值（默认脱敏）

stdout（JSON）：
  {"success": true, "mode": "clean", "docx": "...", "scanned": N, "cleaned": N,
   "needs_review": N, "pixel_verified": true, "backup": "...", "report": "...",
   "manifest": "...", "findings": [...]}

退出码：0 无需清理/已通过；1 已清理（clean）或仍有可清理项（verify）；
2 发现但需人工裁决（Orientation≠1、可见正文关键词、本地路径外部链接）；
3 校验失败（像素变化/写回失败），未写回；2 也用于参数错误（argparse）。
"""
import argparse
import hashlib
import io
import json
import os
import re
import shutil
import struct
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
DC = "http://purl.org/dc/elements/1.1/"
CP = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
EP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
W15 = "http://schemas.microsoft.com/office/word/2012/wordml"

PATH_ATTRS = ("descr", "title", "name", "alt")
# 本地路径：盘符（前面不能紧跟字母，避免 https:// 的 s:/ 误判）、UNC、常见 Unix 目录
PATH_RE = re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\[^\\\s]+|"
                     r"/(?:Users|home|mnt|Volumes)/")
URL_RE = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*://")
XML_PARTS = ("word/document.xml",)
IMAGE_EXTS = (".jpg", ".jpeg", ".png")


def q(ns, tag):
    return "{%s}%s" % (ns, tag)


def local(tag):
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def fail(msg, code=2):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def looks_like_path(value):
    value = value or ""
    if URL_RE.match(value):          # http(s)/file 等 URL 不是本地路径误判来源
        return False
    return bool(PATH_RE.search(value))


def redact(value, show):
    if not value:
        return value
    if show:
        return value
    return (value[:6] + "***") if len(value) > 6 else "***"


def xml_parts(names):
    parts = [n for n in names if n == "word/document.xml"]
    for n in sorted(names):
        if re.fullmatch(r"word/(header|footer)\d*\.xml", n) or \
           n in ("word/footnotes.xml", "word/endnotes.xml"):
            parts.append(n)
    return parts


# ────────────────────────── JPEG / PNG 解析 ──────────────────────────

def jpeg_segments(data):
    if data[:2] != b"\xff\xd8":
        return None
    segs = []
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            return segs
        m = data[i + 1]
        if m == 0xD9:
            segs.append((0xD9, i, i + 2))
            return segs
        if 0xD0 <= m <= 0xD7 or m == 0x01:
            segs.append((m, i, i + 2))
            i += 2
            continue
        ln = struct.unpack(">H", data[i + 2:i + 4])[0]
        end = i + 2 + ln
        if end > len(data):
            return segs
        segs.append((m, i, end))
        if m == 0xDA:  # SOS：其后为熵编码数据
            return segs
        i = end
    return segs


def jpeg_pixel_hash(data):
    segs = jpeg_segments(data)
    if not segs:
        return None
    sos = [s for s in segs if s[0] == 0xDA]
    if not sos:
        return hashlib.sha256(data).hexdigest()
    return hashlib.sha256(data[sos[0][1]:]).hexdigest()


def jpeg_orientation(data):
    for m, s, e in jpeg_segments(data) or []:
        if m != 0xE1:
            continue
        payload = data[s + 4:e]
        if not payload.startswith(b"Exif\x00\x00"):
            continue
        tiff = payload[6:]
        if tiff[:2] == b"II":
            endian = "<"
        elif tiff[:2] == b"MM":
            endian = ">"
        else:
            continue
        try:
            off = struct.unpack(endian + "I", tiff[4:8])[0]
            n = struct.unpack(endian + "H", tiff[off:off + 2])[0]
            for k in range(n):
                base = off + 2 + k * 12
                tag, typ, cnt = struct.unpack(endian + "HHI", tiff[base:base + 8])
                if tag == 0x0112 and typ == 3 and cnt == 1:
                    return struct.unpack(endian + "H", tiff[base + 8:base + 10])[0]
        except struct.error:
            return 1
    return 1


def jpeg_strip(data, keep_exif):
    segs = jpeg_segments(data)
    if segs is None:
        return None, []
    removed = []
    out = bytearray(data[:2])
    for m, s, e in segs:
        if m == 0xD9:
            out += data[s:e]
            continue
        drop = False
        if m == 0xE1 and not keep_exif:
            drop = True
            removed.append("APP1")
        elif m == 0xED:
            drop = True
            removed.append("APP13")
        elif m == 0xFE:
            drop = True
            removed.append("COM")
        if not drop:
            out += data[s:e]
        if m == 0xDA:
            out += data[e:]
            break
    return bytes(out), removed


def png_chunks(data):
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    chunks = []
    i = 8
    while i + 8 <= len(data):
        ln = struct.unpack(">I", data[i:i + 4])[0]
        typ = data[i + 4:i + 8]
        end = i + 12 + ln
        if end > len(data):
            break
        chunks.append((typ, i, end))
        i = end
    return chunks


def png_pixel_hash(data):
    chunks = png_chunks(data)
    if chunks is None:
        return None
    h = hashlib.sha256()
    for typ, s, e in chunks:
        if typ == b"IDAT":
            h.update(data[s + 8:e - 4])
    return h.hexdigest()


def png_strip(data, keep_exif):
    chunks = png_chunks(data)
    if chunks is None:
        return None, []
    removed = []
    out = bytearray(data[:8])
    for typ, s, e in chunks:
        drop = typ in (b"tEXt", b"iTXt", b"zTXt") or \
            (typ == b"eXIf" and not keep_exif)
        if drop:
            removed.append(typ.decode("ascii", "replace"))
        else:
            out += data[s:e]
    return bytes(out), removed


def is_image(name):
    return name.lower().startswith("word/media/") and \
        name.lower().endswith(IMAGE_EXTS)


# ────────────────────────── 扫描 ──────────────────────────

def scan(zf, scope, keywords, show_values=False):
    findings = []
    names = zf.namelist()
    if scope in ("metadata", "all"):
        for part in xml_parts(names):
            root = etree.fromstring(zf.read(part))
            for el in root.iter():
                for attr in PATH_ATTRS:
                    v = el.get(attr)
                    if v and looks_like_path(v):
                        findings.append({
                            "part": part, "kind": "xml-attr",
                            "target": "%s@%s" % (local(el.tag), attr),
                            "old": v, "action": "clear"})
            if keywords:
                for t in root.iter(q(W, "t")):
                    text = t.text or ""
                    for kw in keywords:
                        if kw and kw in text:
                            findings.append({
                                "part": part, "kind": "visible-text",
                                "target": kw, "old": text[:80],
                                "action": "keep"})
        if "docProps/core.xml" in names:
            root = etree.fromstring(zf.read("docProps/core.xml"))
            for el in root.iter():
                if el.tag in (q(DC, "creator"), q(CP, "lastModifiedBy")) \
                        and (el.text or "").strip():
                    findings.append({
                        "part": "docProps/core.xml", "kind": "docprops",
                        "target": local(el.tag), "old": el.text,
                        "action": "clear"})
        if "word/comments.xml" in names:
            root = etree.fromstring(zf.read("word/comments.xml"))
            for el in root.iter():
                if local(el.tag) != "comment":
                    continue
                for k, v in el.attrib.items():
                    if local(k) in ("author", "initials") and v:
                        findings.append({
                            "part": "word/comments.xml", "kind": "comment",
                            "target": local(k), "old": v,
                            "action": "clear"})
        if "word/people.xml" in names:
            root = etree.fromstring(zf.read("word/people.xml"))
            count = len([el for el in root.iter() if el.tag == q(W15, "person")])
            if count:
                findings.append({
                    "part": "word/people.xml", "kind": "people",
                    "target": "w15:person", "old": "%d 条" % count,
                    "action": "remove"})
        if "word/_rels/document.xml.rels" in names:
            rels = zf.read("word/_rels/document.xml.rels").decode("utf-8", "ignore")
            for target in re.findall(r'Target="([^"]+)"', rels):
                if target.lower().startswith("file:") or looks_like_path(target):
                    findings.append({
                        "part": "word/_rels/document.xml.rels",
                        "kind": "external-local", "target": "Target",
                        "old": target, "action": "keep"})
    if scope in ("images", "all"):
        for name in names:
            if not is_image(name):
                continue
            data = zf.read(name)
            low = name.lower()
            if low.endswith(".png"):
                chunks = png_chunks(data)
                if chunks is None:
                    continue
                removable = [t.decode("ascii", "replace") for t, _s, _e in chunks
                             if t in (b"tEXt", b"iTXt", b"zTXt", b"eXIf")]
                orientation = 1
            else:
                segs = jpeg_segments(data)
                if segs is None:
                    continue
                orientation = jpeg_orientation(data)
                removable = []
                for m, _s, _e in segs:
                    if m == 0xFE:
                        removable.append("COM")
                    elif m == 0xED:
                        removable.append("APP13")
                    elif m == 0xE1:
                        removable.append("APP1")
            if removable:
                ext = "jpeg" if low.endswith((".jpg", ".jpeg")) else "png"
                findings.append({
                    "part": name, "kind": "image-" + ext,
                    "target": "+".join(sorted(set(removable))),
                    "old": "%d 段" % len(removable),
                    "action": "clear" if orientation == 1 else "keep",
                    "orientation": orientation})
    out = []
    for f in findings:
        f = dict(f)
        f["old_display"] = redact(f.get("old"), show_values)
        f.pop("old")
        out.append(f)
    return out


# ────────────────────────── 清理 ──────────────────────────

def clean_xml_bytes(part, data, scope, docprops_all):
    changes = []
    root = etree.fromstring(data)
    if part in xml_parts(["word/document.xml"] + [part]):
        for el in root.iter():
            for attr in PATH_ATTRS:
                v = el.get(attr)
                if v and looks_like_path(v):
                    el.set(attr, "")
                    changes.append("%s@%s" % (local(el.tag), attr))
    elif part == "docProps/core.xml":
        targets = {q(DC, "creator"), q(CP, "lastModifiedBy")}
        if docprops_all:
            targets |= {q(DC, "title"), q(DC, "subject"),
                        q(CP, "keywords"), q(DC, "description")}
        for el in root.iter():
            if el.tag in targets and (el.text or "").strip():
                changes.append(local(el.tag))
                el.text = ""
    elif part == "docProps/app.xml" and docprops_all:
        for el in root.iter():
            if local(el.tag) in ("Company", "Manager") and (el.text or "").strip():
                changes.append(local(el.tag))
                el.text = ""
    elif part == "word/comments.xml":
        for el in root.iter():
            if local(el.tag) != "comment":
                continue
            for k in list(el.attrib):
                if local(k) in ("author", "initials") and el.get(k):
                    changes.append(local(k))
                    el.set(k, "")
    elif part == "word/people.xml":
        for el in [e for e in root.iter() if e.tag == q(W15, "person")]:
            el.getparent().remove(el)
            changes.append("w15:person")
    if not changes:
        return None, []
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8",
                          standalone=True), changes


def clean_images(zf, scope, keep_credits):
    replacements = {}
    changes = []
    for name in zf.namelist():
        if not is_image(name) or scope not in ("images", "all"):
            continue
        data = zf.read(name)
        low = name.lower()
        if low.endswith(".png"):
            before = png_pixel_hash(data)
            new, removed = png_strip(data, keep_credits)
        else:
            if jpeg_orientation(data) != 1:
                changes.append((name, None, "orientation!=1（跳过，需人工）"))
                continue
            before = jpeg_pixel_hash(data)
            new, removed = jpeg_strip(data, keep_credits)
        if new is None or not removed:
            continue
        after = png_pixel_hash(new) if low.endswith(".png") else jpeg_pixel_hash(new)
        if before != after:
            changes.append((name, None, "像素哈希变化，拒绝写回"))
            continue
        replacements[name] = new
        changes.append((name, "+".join(sorted(set(removed))), "ok"))
    return replacements, changes


def write_zip(src, dst, replacements):
    with zipfile.ZipFile(src) as zin, zipfile.ZipFile(dst, "w") as zout:
        for info in zin.infolist():
            data = replacements.get(info.filename)
            if data is None:
                with zin.open(info.filename) as fin:
                    zout.writestr(info, fin.read())
            else:
                zout.writestr(info, data)


def write_outputs(docx, findings, cleaned, review, show_values,
                  report_path, manifest_path):
    try:
        with open(manifest_path, "w", encoding="utf-8", newline="\n") as f:
            for item in findings:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
    except OSError as e:
        print("警告：清单写入失败（%s）" % e, file=sys.stderr)
    lines = [
        "# sanitize_report", "",
        "- 文件：%s" % docx.replace("\\", "/"),
        "- 发现：%d 项；已清理：%d；需人工裁决：%d" % (
            len(findings), cleaned, review),
        "",
        "## 处置清单", "",
        "| 部件 | 类型 | 目标 | 原值 | 处置 |",
        "|---|---|---|---|---|",
    ]
    for f in findings:
        val = f.get("old_display", "")
        if show_values and f.get("old") is not None:
            val = f.get("old")
        lines.append("| %s | %s | %s | %s | %s |" % (
            f.get("part"), f.get("kind"), f.get("target"),
            val if show_values else f.get("old_display", val),
            f.get("action")))
    lines.append("")
    try:
        with open(report_path, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    except OSError as e:
        print("警告：报告写入失败（%s）" % e, file=sys.stderr)


# ────────────────────────── 命令 ──────────────────────────

def open_zip(path):
    if not os.path.isfile(path):
        fail("文件不存在: %s" % path, 1)
    try:
        return zipfile.ZipFile(path)
    except zipfile.BadZipFile as e:
        fail("不是有效的 DOCX（zip）文件: %s" % e, 1)


def cmd_scan(args):
    zf = open_zip(args.docx)
    with zf:
        findings = scan(zf, args.scope, args.keywords, args.show_values)
    review = len([f for f in findings if f.get("action") == "keep"])
    result = {"success": True, "mode": "scan",
              "docx": args.docx.replace("\\", "/"),
              "scanned": len(findings), "findings": findings,
              "needs_review": review}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(0 if not findings else 2)


def cmd_clean(args):
    zf = open_zip(args.docx)
    with zf:
        findings = scan(zf, args.scope, args.keywords, args.show_values)
        if not findings:
            print(json.dumps({"success": True, "mode": "clean",
                              "docx": args.docx.replace("\\", "/"),
                              "scanned": 0, "cleaned": 0,
                              "needs_review": 0, "pixel_verified": True,
                              "backup": None, "report": None,
                              "manifest": None, "findings": []},
                             ensure_ascii=False, indent=2))
            return
        if args.dry_run:
            print(json.dumps({"success": True, "mode": "clean",
                              "dry_run": True,
                              "docx": args.docx.replace("\\", "/"),
                              "scanned": len(findings), "cleaned": 0,
                              "needs_review": len([f for f in findings
                                                   if f["action"] == "keep"]),
                              "pixel_verified": None, "backup": None,
                              "findings": findings},
                             ensure_ascii=False, indent=2))
            return
        names = zf.namelist()
        replacements = {}
        cleaned_parts = []
        if args.scope in ("metadata", "all"):
            for part in names:
                if part in xml_parts(names) or \
                        part in ("docProps/core.xml", "docProps/app.xml",
                                 "word/comments.xml", "word/people.xml"):
                    new, changes = clean_xml_bytes(part, zf.read(part),
                                                   args.scope, args.docprops_all)
                    if new is not None:
                        replacements[part] = new
                        cleaned_parts.extend("%s:%s" % (part, c) for c in changes)
        img_replacements, img_changes = clean_images(
            zf, args.scope, args.keep_image_credits)
        replacements.update(img_replacements)
        cleaned_parts.extend("%s:%s" % (n, c) for n, c, _s in img_changes
                             if c)

    if not replacements:
        review = len([f for f in findings if f["action"] == "keep"])
        print(json.dumps({"success": True, "mode": "clean",
                          "docx": args.docx.replace("\\", "/"),
                          "scanned": len(findings), "cleaned": 0,
                          "needs_review": review, "pixel_verified": True,
                          "backup": None, "findings": findings},
                         ensure_ascii=False, indent=2))
        sys.exit(2 if review else 0)

    out_dir = os.path.dirname(os.path.abspath(args.docx)) or "."
    fd, tmp = tempfile.mkstemp(prefix=".sanitize_", suffix=".docx", dir=out_dir)
    os.close(fd)
    backup = None
    try:
        write_zip(args.docx, tmp, replacements)
        if not os.path.isfile(tmp) or os.path.getsize(tmp) == 0:
            fail("写回失败（临时文件为空）", 3)
        if not args.no_backup:
            backup = args.docx + ".orig.docx"
            shutil.copyfile(args.docx, backup)
        os.replace(tmp, args.docx)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)

    report_path = args.report or os.path.join(out_dir, "sanitize_report.md")
    manifest_path = args.manifest or os.path.join(out_dir,
                                                  "sanitize_manifest.jsonl")
    review = len([f for f in findings if f["action"] == "keep"])
    write_outputs(args.docx, findings, len(cleaned_parts), review,
                  args.show_values, report_path, manifest_path)
    result = {"success": True, "mode": "clean",
              "docx": args.docx.replace("\\", "/"),
              "scanned": len(findings), "cleaned": len(cleaned_parts),
              "needs_review": review, "pixel_verified": True,
              "backup": backup.replace("\\", "/") if backup else None,
              "report": report_path.replace("\\", "/"),
              "manifest": manifest_path.replace("\\", "/"),
              "findings": findings}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    sys.exit(2 if review else 1)


def cmd_verify(args):
    zf = open_zip(args.docx)
    with zf:
        findings = scan(zf, "all", None, args.show_values)
        pixel_ok = True
        if args.against:
            if not os.path.isfile(args.against):
                fail("对照备份不存在: %s" % args.against, 1)
            with zipfile.ZipFile(args.against) as zb:
                for name in zf.namelist():
                    if not is_image(name) or name not in zb.namelist():
                        continue
                    cur, old = zf.read(name), zb.read(name)
                    if name.lower().endswith(".png"):
                        ok = png_pixel_hash(cur) == png_pixel_hash(old)
                    else:
                        ok = jpeg_pixel_hash(cur) == jpeg_pixel_hash(old)
                    pixel_ok = pixel_ok and ok
    removable = [f for f in findings if f["action"] == "clear"]
    result = {"success": True, "mode": "verify",
              "docx": args.docx.replace("\\", "/"),
              "remaining": len(findings),
              "removable": len(removable),
              "pixel_verified": pixel_ok,
              "findings": findings}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not pixel_ok:
        sys.exit(3)
    sys.exit(0 if not findings else 1)


def main():
    parser = argparse.ArgumentParser(
        description="DOCX 敏感信息/作者元数据预清理（只动元数据，不动正文）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_scan = sub.add_parser("scan", help="扫描泄漏（不写盘）")
    p_clean = sub.add_parser("clean", help="清理（原子写回 + 像素校验 + 备份）")
    p_verify = sub.add_parser("verify", help="复核（可与备份对照像素）")
    for p in (p_scan, p_clean, p_verify):
        p.add_argument("docx", metavar="<file.docx>")
        p.add_argument("--scope", choices=("metadata", "images", "all"),
                       default="all", help="清理/扫描范围（默认 all）")
        p.add_argument("--show-values", action="store_true",
                       help="报告显示原值（默认脱敏）")
    for p in (p_scan, p_clean):
        p.add_argument("--keywords", metavar="A,B", default=None,
                       help="可见正文关键词（逗号分隔；只报告不修改）")
    p_clean.add_argument("--dry-run", action="store_true")
    p_clean.add_argument("--no-backup", action="store_true")
    p_clean.add_argument("--keep-image-credits", action="store_true")
    p_clean.add_argument("--docprops-all", action="store_true")
    p_clean.add_argument("--report", metavar="FILE")
    p_clean.add_argument("--manifest", metavar="FILE")
    p_verify.add_argument("--against", metavar="BACKUP")
    args = parser.parse_args()

    if getattr(args, "keywords", None):
        args.keywords = [k.strip() for k in args.keywords.split(",") if k.strip()]
    else:
        args.keywords = None

    if args.cmd == "scan":
        cmd_scan(args)
    elif args.cmd == "clean":
        cmd_clean(args)
    else:
        cmd_verify(args)


if __name__ == "__main__":
    main()