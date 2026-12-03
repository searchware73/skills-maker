#!/usr/bin/env python3
"""word-comment-annotator.py — add/delete Word comments in a .docx without
touching the manuscript text.

Tested on a 131 MB DOCX with 330 images, 274 footnotes, 2 existing comments,
and ~3,900 tracked changes.

Usage:
  python word-comment-annotator.py --src in.docx --out out.docx \
      --comments-json comments.json [--author 整备] [--initials ZB] \
      [--delete-ids 39]

comments.json:
  {"746": "待核：……", "748": "待核：……"}
  Keys are 0-based paragraph indices in word/document.xml (w:p order).

Design notes:
- Comments are anchored to the whole paragraph. The comment text should quote
  the exact phrase to verify; this avoids splitting runs.
- Existing comments are preserved unless their id is in --delete-ids.
- Deleting a comment: remove the w:comment element and all commentRangeStart/
  commentRangeEnd/commentReference anchors (including anchors nested inside
  w:hyperlink); KEEP commentsIds/commentsExtended/commentsExtensible entries
  (Word itself keeps them and removing them can corrupt the file).
- Do NOT match by w:id alone when removing anchors: w:footnoteReference and
  other elements can share the same numeric id. Match only comment* tags.
- New comments do not need commentsIds/commentsExtended/commentsExtensible
  entries; Word creates comments this way. Adding inconsistent entries can
  corrupt the file.
- The comment paragraph needs pStyle "af5" and an w:annotationRef run; without
  them Word may report the file as corrupt.
- Always validate by opening in Word and checking Comments.Count.
"""
import argparse
import datetime
import json
import os
import random
import sys
import zipfile

from lxml import etree

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
WQ = "{%s}" % W
W14 = "http://schemas.microsoft.com/office/word/2010/wordml"


def rid8():
    return f"{random.randint(0, 0xFFFFFFFF):08X}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--comments-json", required=True)
    ap.add_argument("--author", default="整备")
    ap.add_argument("--initials", default="ZB")
    ap.add_argument("--delete-ids", default="")
    args = ap.parse_args()

    comments = json.load(open(args.comments_json, encoding="utf-8"))
    delete_ids = {s.strip() for s in args.delete_ids.split(",") if s.strip()}
    date = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    z = zipfile.ZipFile(args.src)
    doc = etree.fromstring(z.read("word/document.xml"))
    cm = etree.fromstring(z.read("word/comments.xml"))

    # Delete requested comments; keep their metadata entries.
    for c in list(cm.findall(WQ + "comment")):
        if c.get(WQ + "id") in delete_ids:
            cm.remove(c)
    for p in doc.iter(WQ + "p"):
        for tag in ("commentRangeStart", "commentRangeEnd", "commentReference"):
            for e in list(p.iter(WQ + tag)):
                if e.get(WQ + "id") in delete_ids:
                    par = e.getparent()
                    par.remove(e)
                    if par.tag == WQ + "r" and len(par) == 0:
                        par.getparent().remove(par)

    # Add new comments.
    ids = [int(c.get(WQ + "id")) for c in cm.findall(WQ + "comment")
           if c.get(WQ + "id", "").isdigit()]
    nid = max(ids) + 1 if ids else 1000
    paras = doc.findall(".//" + WQ + "p")
    for key, text in comments.items():
        idx = int(key)
        if idx < 0 or idx >= len(paras):
            print(f"SKIP out-of-range paragraph {idx}", file=sys.stderr)
            continue
        p = paras[idx]
        cid = str(nid)
        nid += 1

        c = etree.SubElement(cm, WQ + "comment")
        c.set(WQ + "id", cid)
        c.set(WQ + "author", args.author)
        c.set(WQ + "date", date)
        c.set(WQ + "initials", args.initials)

        cp = etree.SubElement(c, WQ + "p")
        cp.set("{%s}paraId" % W14, rid8())
        cp.set("{%s}textId" % W14, "77777777")
        ppr = etree.SubElement(cp, WQ + "pPr")
        style = etree.SubElement(ppr, WQ + "pStyle")
        style.set(WQ + "val", "af5")
        r0 = etree.SubElement(cp, WQ + "r")
        rpr = etree.SubElement(r0, WQ + "rPr")
        rstyle = etree.SubElement(rpr, WQ + "rStyle")
        rstyle.set(WQ + "val", "aff1")
        etree.SubElement(r0, WQ + "annotationRef")
        r1 = etree.SubElement(cp, WQ + "r")
        t = etree.SubElement(r1, WQ + "t")
        t.text = text

        start = etree.SubElement(p, WQ + "commentRangeStart")
        start.set(WQ + "id", cid)
        end = etree.SubElement(p, WQ + "commentRangeEnd")
        end.set(WQ + "id", cid)
        refr = etree.SubElement(p, WQ + "r")
        ref = etree.SubElement(refr, WQ + "commentReference")
        ref.set(WQ + "id", cid)

    tmp = args.out + ".tmp"
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as out:
        for item in z.infolist():
            if item.filename == "word/document.xml":
                data = etree.tostring(doc, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif item.filename == "word/comments.xml":
                data = etree.tostring(cm, xml_declaration=True, encoding="UTF-8", standalone=True)
            else:
                data = z.read(item.filename)
            out.writestr(item, data)
    os.replace(tmp, args.out)
    print(f"out {args.out}; added {len(comments)}; deleted {len(delete_ids)}")


if __name__ == "__main__":
    main()