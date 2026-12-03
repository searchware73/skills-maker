#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_caption_audit.py — 图/表题注三方审计单元测试（v2.2）

覆盖：正文题注提取、目录计数比对、重号、编号断档、SEQ/字面混用、
交叉引用可解析性、markdown 报告、CLI 错误路径。
运行：python tests/test_paper_review/test_caption_audit.py
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.normpath(os.path.join(
    HERE, "..", "..", "skills", "paper-review", "scripts", "caption_audit.py"))


def run(args):
    p = subprocess.run([sys.executable, SCRIPT] + args, capture_output=True)
    out = p.stdout.decode("utf-8", errors="replace")
    err = p.stderr.decode("utf-8", errors="replace")
    try:
        return p.returncode, json.loads(out), err
    except json.JSONDecodeError:
        return p.returncode, None, out + err


def add_field(paragraph, instr, text):
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), instr)
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = text
    r.append(t)
    fld.append(r)
    paragraph._p.append(fld)


def add_bookmark(paragraph, name, bid):
    bm = OxmlElement("w:bookmarkStart")
    bm.set(qn("w:id"), str(bid))
    bm.set(qn("w:name"), name)
    paragraph._p.append(bm)


def build_main(path):
    doc = Document()
    doc.add_paragraph("图1 第一幅")
    doc.add_paragraph("图2 第二幅")
    doc.add_paragraph("图2 重复编号")
    doc.add_paragraph("表1 参数")
    doc.add_paragraph("图目录")
    doc.add_paragraph("图1 第一幅……1")
    doc.add_paragraph("图2 第二幅……2")
    doc.add_paragraph("图3 第三幅……3")
    doc.add_paragraph("图4 第四幅……4")
    doc.add_paragraph("表目录")
    doc.add_paragraph("表1 参数……5")
    doc.add_paragraph("第1章 引言")
    p = doc.add_paragraph("交叉引用：图1")
    add_field(p, r"REF _Ref1 \h", "图1")
    p2 = doc.add_paragraph("失效引用：")
    add_field(p2, r"REF _Ref999 \h", "图9")
    add_bookmark(doc.add_paragraph("书签锚点"), "_Ref1", 0)
    doc.save(path)


def build_seq_mixed(path):
    doc = Document()
    doc.add_paragraph("图1 字面编号")
    p = doc.add_paragraph()
    add_field(p, r"SEQ 图 \* ARABIC", "图2 SEQ 编号")
    doc.save(path)


def build_gap(path):
    doc = Document()
    doc.add_paragraph("图1 第一幅")
    doc.add_paragraph("图5 第五幅")
    doc.save(path)


def build_clean(path):
    doc = Document()
    doc.add_paragraph("图1 第一幅")
    doc.add_paragraph("图2 第二幅")
    doc.add_paragraph("图目录")
    doc.add_paragraph("图1 第一幅……1")
    doc.add_paragraph("图2 第二幅……2")
    doc.add_paragraph("第1章 引言")
    doc.save(path)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.docx = os.path.join(self.dir, "paper.docx")

    def tearDown(self):
        self.tmp.cleanup()

    def types(self, js):
        return {f["type"] for f in js["findings"]}


class TestAudit(Base):

    def test_main_fixture(self):
        build_main(self.docx)
        code, js, err = run(["--docx", self.docx])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["counts"]["body_figure"], 3)
        self.assertEqual(js["counts"]["body_table"], 1)
        self.assertEqual(js["counts"]["toc_figure"], 4)
        self.assertEqual(js["counts"]["toc_table"], 1)
        kinds = self.types(js)
        self.assertIn("duplicate", kinds)
        self.assertIn("toc_mismatch", kinds)
        self.assertIn("unresolved_ref", kinds)
        self.assertEqual(js["refs"]["unresolved"], ["_Ref999"])

    def test_seq_mixed(self):
        build_seq_mixed(self.docx)
        code, js, err = run(["--docx", self.docx])
        self.assertEqual(code, 0, err)
        self.assertIn("mixed_seq", self.types(js))

    def test_gap(self):
        build_gap(self.docx)
        code, js, err = run(["--docx", self.docx])
        self.assertEqual(code, 0, err)
        gaps = [f for f in js["findings"] if f["type"] == "gap"]
        self.assertTrue(gaps)
        self.assertIn("[2, 3, 4]", gaps[0]["detail"])

    def test_clean(self):
        build_clean(self.docx)
        code, js, err = run(["--docx", self.docx])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["findings"], [])

    def test_markdown_report(self):
        build_main(self.docx)
        out = os.path.join(self.dir, "caption_audit.md")
        code, js, err = run(["--docx", self.docx, "--output", out])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["output"], out.replace("\\", "/"))
        with open(out, encoding="utf-8") as f:
            md = f.read()
        self.assertIn("## 发现清单", md)
        self.assertIn("duplicate", md)

    def test_missing_file_exit1(self):
        code, _, err = run(["--docx", os.path.join(self.dir, "nope.docx")])
        self.assertEqual(code, 1)
        self.assertIn("不存在", err)

    def test_help(self):
        p = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)