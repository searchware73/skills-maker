#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_docx_comments.py — Word 批注注入/删除/审计/清理单元测试（v3.1）

覆盖：add（新建 comments 部件+锚点）、delete（锚点清理且不误删同 id 脚注引用）、
audit（数量/锚点一致性/内部术语）、clean（空批注与 --delete-flagged）。
运行：python tests/test_word_revision/test_docx_comments.py
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.normpath(os.path.join(
    HERE, "..", "..", "skills", "word-revision", "scripts", "docx_comments.py"))


def run(args):
    p = subprocess.run([sys.executable, SCRIPT] + args, capture_output=True)
    out = p.stdout.decode("utf-8", errors="replace")
    err = p.stderr.decode("utf-8", errors="replace")
    try:
        return p.returncode, json.loads(out), err
    except json.JSONDecodeError:
        return p.returncode, None, out + err


def build_doc(path, with_footnote_ref_id=None):
    doc = Document()
    doc.add_paragraph("第一段：待核内容。")
    doc.add_paragraph("第二段：普通内容。")
    if with_footnote_ref_id is not None:
        p = doc.add_paragraph("第三段：含脚注。")
        ref = OxmlElement("w:footnoteReference")
        ref.set(qn("w:id"), str(with_footnote_ref_id))
        p._p.append(ref)
    doc.save(path)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.src = os.path.join(self.dir, "in.docx")
        self.out = os.path.join(self.dir, "out.docx")
        self.cj = os.path.join(self.dir, "comments.json")

    def tearDown(self):
        self.tmp.cleanup()

    def write_comments(self, mapping):
        with open(self.cj, "w", encoding="utf-8") as f:
            json.dump(mapping, f, ensure_ascii=False)


class TestAddAudit(Base):

    def test_add_creates_comments_and_anchors(self):
        build_doc(self.src)
        self.write_comments({"0": "请核实：第一段的内容。",
                             "1": "请核实：第二段的内容。"})
        code, js, err = run(["add", "--src", self.src, "--out", self.out,
                             "--comments-json", self.cj,
                             "--author", "整备", "--initials", "ZB"])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["added"]), 2)
        self.assertEqual(js["comments_total"], 2)
        code2, js2, err2 = run(["audit", "--src", self.out])
        self.assertEqual(code2, 0, err2)
        self.assertEqual(js2["count"], 2)
        self.assertEqual(js2["problems"], [])
        self.assertEqual(js2["anchors"]["complete"], 2)

    def test_audit_flags_internal_terms(self):
        build_doc(self.src)
        self.write_comments({"0": "F-0005 详见 fact-ledger.csv（A/B级来源）"})
        run(["add", "--src", self.src, "--out", self.out,
             "--comments-json", self.cj])
        code, js, err = run(["audit", "--src", self.out])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["flagged"]), 1)
        markers = js["flagged"][0]["markers"]
        self.assertIn("内部台账编号", markers)
        self.assertIn("内部文件引用", markers)

    def test_add_invalid_index(self):
        build_doc(self.src)
        self.write_comments({"99": "x"})
        code, _, err = run(["add", "--src", self.src, "--out", self.out,
                            "--comments-json", self.cj])
        self.assertEqual(code, 1)
        self.assertIn("越界", err)


class TestDelete(Base):

    def test_delete_removes_anchors_but_not_footnote_ref(self):
        build_doc(self.src, with_footnote_ref_id=1)
        self.write_comments({"0": "请核实：甲。"})
        run(["add", "--src", self.src, "--out", self.out,
             "--comments-json", self.cj])
        # 新批注 id=1（文档无既有批注）
        code, js, err = run(["delete", "--src", self.out,
                             "--out", os.path.join(self.dir, "del.docx"),
                             "--ids", "1"])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["removed"], [1])
        self.assertEqual(js["comments_total"], 0)
        with zipfile.ZipFile(os.path.join(self.dir, "del.docx")) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        self.assertNotIn("commentRangeStart", xml)
        self.assertNotIn("commentReference", xml)
        self.assertIn("footnoteReference", xml)   # 同 id 脚注引用必须保留


class TestClean(Base):

    def test_clean_empty_and_flagged(self):
        build_doc(self.src)
        self.write_comments({"0": "", "1": "F-0001 详见 term-bank"})
        run(["add", "--src", self.src, "--out", self.out,
             "--comments-json", self.cj])
        code, js, err = run(["clean", "--src", self.out,
                             "--out", os.path.join(self.dir, "clean.docx"),
                             "--delete-flagged"])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["removed"]), 2)
        reasons = {r["id"]: r["reason"] for r in js["removed"]}
        self.assertTrue(any("空批注" in r for r in reasons.values()))
        self.assertTrue(any("内部术语" in r for r in reasons.values()))

    def test_clean_keeps_normal_when_not_flagged(self):
        build_doc(self.src)
        self.write_comments({"0": "", "1": "F-0001 内部"})
        run(["add", "--src", self.src, "--out", self.out,
             "--comments-json", self.cj])
        code, js, err = run(["clean", "--src", self.out,
                             "--out", os.path.join(self.dir, "clean.docx")])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["removed"]), 1)   # 仅空批注


class TestAuditProblems(Base):

    def test_orphan_anchor_exit3(self):
        build_doc(self.src)
        self.write_comments({"0": "请核实：甲。"})
        run(["add", "--src", self.src, "--out", self.out,
             "--comments-json", self.cj])
        # 手工注入孤立锚点（无对应批注）
        tmp = self.out + ".tmp"
        with zipfile.ZipFile(self.out) as zin, zipfile.ZipFile(
                tmp, "w", zipfile.ZIP_DEFLATED) as zout:
            for info in zin.infolist():
                data = zin.read(info.filename)
                if info.filename == "word/document.xml":
                    xml = data.decode("utf-8")
                    xml = xml.replace("</w:body>",
                                      '<w:p><w:commentRangeStart w:id="99"/>'
                                      "孤立锚点</w:p></w:body>")
                    data = xml.encode("utf-8")
                zout.writestr(info, data)
        os.replace(tmp, self.out)
        code, js, err = run(["audit", "--src", self.out])
        self.assertEqual(code, 3)
        self.assertTrue(any("锚点无对应批注" in p for p in js["problems"]))

    def test_help(self):
        p = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)