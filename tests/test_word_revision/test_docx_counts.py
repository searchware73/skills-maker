#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_docx_counts.py — word-revision 对象计数单元测试

覆盖：纯文本/含对象/注入脚注与批注的计数；CLI JSON；缺失与非法文件退出码。
运行：python tests/test_word_revision/test_docx_counts.py
"""
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixtures  # noqa: E402

SCRIPT = os.path.normpath(os.path.join(
    HERE, "..", "..", "skills", "word-revision", "scripts", "docx_counts.py"))


def run(args):
    p = subprocess.run([sys.executable, SCRIPT] + args, capture_output=True)
    out = p.stdout.decode("utf-8", errors="replace")
    err = p.stderr.decode("utf-8", errors="replace")
    try:
        return p.returncode, json.loads(out), err
    except json.JSONDecodeError:
        return p.returncode, None, out + err


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def docx(self, name="t.docx"):
        return os.path.join(self.dir, name)


class TestCounts(Base):

    def test_text_docx_zero_objects(self):
        path = self.docx()
        fixtures.build_text_docx(path)
        code, js, err = run([path])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["counts"], {
            "media": 0, "drawing": 0, "tables": 0,
            "footnotes": 0, "comments": 0, "ext_rels": 0})

    def test_object_docx(self):
        path = self.docx()
        fixtures.build_object_docx(path)
        code, js, err = run([path])
        self.assertEqual(code, 0, err)
        c = js["counts"]
        self.assertEqual(c["media"], 1)
        self.assertEqual(c["drawing"], 1)
        self.assertEqual(c["tables"], 1)

    def test_injected_footnotes_and_comments(self):
        path = self.docx()
        fixtures.build_text_docx(path)
        fixtures.inject_parts(path, {
            "word/footnotes.xml": fixtures.FOOTNOTES_XML,
            "word/comments.xml": fixtures.COMMENTS_XML,
        })
        code, js, err = run([path])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["counts"]["footnotes"], 1)
        self.assertEqual(js["counts"]["comments"], 1)

    def test_missing_file_exit1(self):
        code, js, err = run([os.path.join(self.dir, "nope.docx")])
        self.assertEqual(code, 1)
        self.assertIn("不是有效的 DOCX", err)

    def test_not_zip_exit1(self):
        path = self.docx()
        with open(path, "wb") as f:
            f.write(b"not a docx")
        code, _, err = run([path])
        self.assertEqual(code, 1)
        self.assertIn("不是有效的 DOCX", err)

    def test_help(self):
        p = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)