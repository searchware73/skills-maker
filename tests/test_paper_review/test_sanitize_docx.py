#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_sanitize_docx.py — DOCX 敏感信息/元数据预清理单元测试（v2.2 条目 sanitaize）

覆盖：scan/clean/verify；图片描述路径、docProps、批注作者、people.xml、
JPEG APP1/COM、PNG tEXt；像素哈希不变；Orientation≠1 跳过；--keep-image-credits、
--no-backup、--dry-run、--keywords；幂等与退出码。
运行：python tests/test_paper_review/test_sanitize_docx.py
"""
import io
import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib

from lxml import etree
from PIL import Image

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.normpath(os.path.join(
    HERE, "..", "..", "skills", "paper-review", "scripts", "sanitize_docx.py"))

from docx import Document  # noqa: E402


def run(args):
    p = subprocess.run([sys.executable, SCRIPT] + args, capture_output=True)
    out = p.stdout.decode("utf-8", errors="replace")
    err = p.stderr.decode("utf-8", errors="replace")
    try:
        return p.returncode, json.loads(out), err
    except json.JSONDecodeError:
        return p.returncode, None, out + err


# ── 图片字节构造 ──

def jpeg_bytes(orientation=1, with_com=True):
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(buf, "JPEG")
    data = buf.getvalue()
    tiff = b"II*\x00" + struct.pack("<I", 8)
    ifd = (struct.pack("<H", 1) +
           struct.pack("<HHI", 0x0112, 3, 1) +
           struct.pack("<H", orientation) + b"\x00\x00" +
           struct.pack("<I", 0))
    payload = b"Exif\x00\x00" + tiff + ifd
    app1 = b"\xFF\xE1" + struct.pack(">H", len(payload) + 2) + payload
    extra = app1
    if with_com:
        txt = b"secret tool"
        extra += b"\xFF\xFE" + struct.pack(">H", len(txt) + 2) + txt
    return data[:2] + extra + data[2:]


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (4, 4), "white").save(buf, "PNG")
    data = buf.getvalue()
    body = b"Comment\x00source=local"
    chunk = (struct.pack(">I", len(body)) + b"tEXt" + body +
             struct.pack(">I", zlib.crc32(b"tEXt" + body) & 0xFFFFFFFF))
    return data[:33] + chunk + data[33:]  # IHDR 之后插入


def build_docx(path, image_bytes=None, descr=r"F:\秘密\项目\图1.png"):
    doc = Document()
    doc.core_properties.author = "张三"
    doc.core_properties.last_modified_by = "李四"
    doc.add_paragraph("正文保留：秘密行动方案见附件。")
    if image_bytes:
        doc.add_picture(io.BytesIO(image_bytes))
    doc.save(path)
    # 注入 docPr@descr + comments.xml + people.xml
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w",
                                                       zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "word/document.xml" and descr is not None:
                root = etree.fromstring(data)
                for el in root.iter():
                    if el.tag.rsplit("}", 1)[-1] == "docPr":
                        el.set("descr", descr)
                        break
                data = etree.tostring(root, xml_declaration=True,
                                      encoding="UTF-8", standalone=True)
            zout.writestr(info, data)
        zout.writestr("word/comments.xml",
                      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                      '<w:comments xmlns:w="http://schemas.openxmlformats.org/'
                      'wordprocessingml/2006/main"><w:comment w:id="0" '
                      'w:author="王五" w:initials="WW"><w:p><w:r><w:t>批注。</w:t>'
                      '</w:r></w:p></w:comment></w:comments>')
        zout.writestr("word/people.xml",
                      '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                      '<w15:people xmlns:w15="http://schemas.microsoft.com/'
                      'office/word/2012/wordml"><w15:person w15:author="张三">'
                      '<w15:presenceInfo w15:userId="live:abc"/></w15:person>'
                      '</w15:people>')
    os.replace(tmp, path)


def inject_external_rel(path, url):
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(
            tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "word/_rels/document.xml.rels":
                xml = data.decode("utf-8").replace(
                    "</Relationships>",
                    '<Relationship Id="rIdExt1" Type="http://schemas.openxml'
                    'formats.org/officeDocument/2006/relationships/hyperlink" '
                    'Target="%s" TargetMode="External"/></Relationships>' % url)
                data = xml.encode("utf-8")
            zout.writestr(info, data)
    os.replace(tmp, path)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.docx = os.path.join(self.dir, "paper.docx")

    def tearDown(self):
        self.tmp.cleanup()


class TestScan(Base):

    def test_scan_finds_all_kinds(self):
        build_docx(self.docx, jpeg_bytes())
        code, js, err = run(["scan", self.docx])
        self.assertEqual(code, 2, err)
        kinds = {f["kind"] for f in js["findings"]}
        self.assertIn("xml-attr", kinds)
        self.assertIn("docprops", kinds)
        self.assertIn("comment", kinds)
        self.assertIn("people", kinds)
        self.assertIn("image-jpeg", kinds)

    def test_scan_clean_doc_exit0(self):
        doc = Document()
        doc.core_properties.author = ""
        doc.core_properties.last_modified_by = ""
        doc.add_paragraph("无敏感信息。")
        doc.save(self.docx)
        code, js, err = run(["scan", self.docx])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["scanned"], 0)

    def test_scan_keywords_report_only(self):
        build_docx(self.docx)
        code, js, _ = run(["scan", self.docx, "--keywords", "秘密"])
        self.assertEqual(code, 2)
        hits = [f for f in js["findings"] if f["kind"] == "visible-text"]
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0]["action"], "keep")


class TestClean(Base):

    def test_clean_removes_and_verifies(self):
        build_docx(self.docx, jpeg_bytes())
        with open(self.docx, "rb") as f:
            before = f.read()
        code, js, err = run(["clean", self.docx])
        self.assertEqual(code, 1, err)
        self.assertGreaterEqual(js["cleaned"], 5)
        self.assertTrue(os.path.isfile(self.docx + ".orig.docx"))
        # 复核：无残留
        code2, js2, _ = run(["scan", self.docx])
        self.assertEqual(code2, 0, json.dumps(js2, ensure_ascii=False))
        # 像素对照
        code3, js3, _ = run(["verify", self.docx,
                            "--against", self.docx + ".orig.docx"])
        self.assertEqual(code3, 0, json.dumps(js3, ensure_ascii=False))
        self.assertTrue(js3["pixel_verified"])
        # 可见正文未被修改
        with zipfile.ZipFile(self.docx) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        self.assertIn("秘密行动方案", xml)
        self.assertNotIn("F:\\秘密\\项目", xml)

    def test_clean_idempotent(self):
        build_docx(self.docx, jpeg_bytes())
        run(["clean", self.docx])
        code, js, err = run(["clean", self.docx])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["cleaned"], 0)

    def test_dry_run_no_write(self):
        build_docx(self.docx, jpeg_bytes())
        with open(self.docx, "rb") as f:
            before = f.read()
        code, js, err = run(["clean", self.docx, "--dry-run"])
        self.assertEqual(code, 0, err)
        self.assertTrue(js["dry_run"])
        with open(self.docx, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_no_backup(self):
        build_docx(self.docx)
        code, _js, _err = run(["clean", self.docx, "--no-backup"])
        self.assertIn(code, (1, 2))
        self.assertFalse(os.path.exists(self.docx + ".orig.docx"))

    def test_orientation_non1_skipped(self):
        build_docx(self.docx, jpeg_bytes(orientation=6))
        code, js, err = run(["clean", self.docx])
        self.assertEqual(code, 2, err)
        img = [f for f in js["findings"] if f["kind"] == "image-jpeg"]
        self.assertTrue(img)
        self.assertEqual(img[0]["action"], "keep")
        with zipfile.ZipFile(self.docx) as z:
            media = [n for n in z.namelist() if n.startswith("word/media/")][0]
            self.assertIn(b"Exif\x00\x00", z.read(media))

    def test_keep_image_credits(self):
        build_docx(self.docx, jpeg_bytes())
        run(["clean", self.docx, "--keep-image-credits"])
        with zipfile.ZipFile(self.docx) as z:
            media = [n for n in z.namelist() if n.startswith("word/media/")][0]
            data = z.read(media)
        self.assertIn(b"Exif\x00\x00", data)      # APP1 保留
        self.assertNotIn(b"secret tool", data)    # COM 仍清除

    def test_png_text_removed(self):
        build_docx(self.docx, png_bytes())
        with zipfile.ZipFile(self.docx) as z:
            media = [n for n in z.namelist() if n.startswith("word/media/")][0]
            before = z.read(media)
        self.assertIn(b"tEXt", before)
        code, js, err = run(["clean", self.docx, "--scope", "images"])
        self.assertEqual(code, 1, err)
        with zipfile.ZipFile(self.docx) as z:
            after = z.read(media)
        self.assertNotIn(b"tEXt", after)
        # 只做了 images 范围，元数据仍在 → verify 退出 1，但像素必须一致
        code3, js3, _ = run(["verify", self.docx,
                            "--against", self.docx + ".orig.docx"])
        self.assertEqual(code3, 1)
        self.assertTrue(js3["pixel_verified"])

    def test_keywords_need_review_exit2(self):
        build_docx(self.docx)
        code, js, err = run(["clean", self.docx, "--keywords", "秘密"])
        self.assertEqual(code, 2, err)
        self.assertGreaterEqual(js["needs_review"], 1)

    def test_url_descr_not_flagged(self):
        """回归：https:// 的 s:/ 不得被误判为盘符路径"""
        build_docx(self.docx, jpeg_bytes(),
                   descr="https://example.com/图1.png")
        code, js, _ = run(["scan", self.docx])
        kinds = {f["kind"] for f in js["findings"]}
        self.assertNotIn("xml-attr", kinds)

    def test_https_external_rel_not_flagged(self):
        build_docx(self.docx)
        inject_external_rel(self.docx, "https://example.com/a")
        code, js, _ = run(["scan", self.docx])
        kinds = {f["kind"] for f in js["findings"]}
        self.assertNotIn("external-local", kinds)

    def test_help(self):
        p = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)