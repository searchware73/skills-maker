#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_book_scripts.py — book-manuscript-overhaul 脚本单元测试（v0.1.0）

覆盖：resolver（环境变量解析）；docx_inventory（计数+段落）；
docx_link_audit（离线清单）；docx_version_compare（段落 diff + 计数）；
docx_milestone（复制+MANIFEST SHA-256）。
运行：python tests/test_book_manuscript/test_book_scripts.py
"""
import base64
import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

from docx import Document

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.normpath(os.path.join(HERE, "..", ".."))
SCRIPTS = os.path.join(REPO, "skills", "book-manuscript-overhaul", "scripts")
WR_SCRIPTS = os.path.join(REPO, "skills", "word-revision", "scripts")

PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQ"
    "DwAEhQGAhKmMIQAAAABJRU5ErkJggg==")


def env():
    e = dict(os.environ)
    e["WORD_REVISION_DIR"] = WR_SCRIPTS
    return e


def run(script, args):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script)] + args,
                       capture_output=True, env=env())
    out = p.stdout.decode("utf-8", errors="replace")
    err = p.stderr.decode("utf-8", errors="replace")
    try:
        return p.returncode, json.loads(out), err
    except json.JSONDecodeError:
        return p.returncode, None, out + err


def build_doc(path, extra_paragraph=None):
    doc = Document()
    doc.add_paragraph("第一章 总论")
    doc.add_paragraph("正文第一段。")
    doc.add_picture(io.BytesIO(PNG_1PX))
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "表头A"
    table.cell(0, 1).text = "表头B"
    if extra_paragraph:
        doc.add_paragraph(extra_paragraph)
    doc.save(path)


def inject_external_rel(path, url):
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w",
                                                       zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            data = zin.read(info.filename)
            if info.filename == "word/_rels/document.xml.rels":
                xml = data.decode("utf-8")
                xml = xml.replace(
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
        self.docx = os.path.join(self.dir, "book.docx")

    def tearDown(self):
        self.tmp.cleanup()


class TestResolver(Base):

    def test_inventory_uses_env_resolver(self):
        build_doc(self.docx)
        code, js, err = run("docx_inventory.py", ["--docx", self.docx])
        self.assertEqual(code, 0, err)
        self.assertTrue(js["success"])


class TestInventory(Base):

    def test_counts_and_paragraphs(self):
        build_doc(self.docx)
        code, js, err = run("docx_inventory.py", ["--docx", self.docx])
        self.assertEqual(code, 0, err)
        c = js["counts"]
        self.assertEqual(c["media"], 1)
        self.assertEqual(c["drawing"], 1)
        self.assertEqual(c["tables"], 1)
        texts = [p["text"] for p in js["paragraphs"]]
        self.assertIn("第一章 总论", texts)
        self.assertIn("表头A", texts)
        self.assertTrue(js["paragraphs"][0]["paragraph_id"].startswith("document:"))

    def test_markdown_output(self):
        build_doc(self.docx)
        out = os.path.join(self.dir, "baseline.md")
        code, js, err = run("docx_inventory.py",
                            ["--docx", self.docx, "--output", out])
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.isfile(out))
        with open(out, encoding="utf-8") as f:
            self.assertIn("对象计数", f.read())


class TestLinkAudit(Base):

    def test_offline_unique_urls(self):
        build_doc(self.docx, extra_paragraph="来源：https://example.com/a")
        inject_external_rel(self.docx, "https://example.org/b")
        out = os.path.join(self.dir, "links.md")
        code, js, err = run("docx_link_audit.py",
                            ["--docx", self.docx, "--output", out])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["unique"], 2)
        self.assertIsNone(js["results"])
        self.assertTrue(os.path.isfile(out))
        with open(out, encoding="utf-8") as f:
            md = f.read()
        self.assertIn("https://example.com/a", md)
        self.assertIn("https://example.org/b", md)


class TestVersionCompare(Base):

    def test_diff_and_counts(self):
        old = os.path.join(self.dir, "v1.docx")
        new = os.path.join(self.dir, "v2.docx")
        build_doc(old)
        build_doc(new, extra_paragraph="新增一段。")
        code, js, err = run("docx_version_compare.py",
                            ["--old", old, "--new", new])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["counts"]["changed"]["media"], 0)
        self.assertGreaterEqual(js["paragraphs"]["inserted"]
                                + js["paragraphs"]["replaced"], 1)


class TestMilestone(Base):

    def test_copy_and_manifest(self):
        build_doc(self.docx)
        root = os.path.join(self.dir, "milestone")
        code, js, err = run("docx_milestone.py",
                            ["--src", self.docx, "--root", root,
                             "--name", "p0-20261203"])
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.isfile(js["dest"]))
        with open(js["manifest"], encoding="utf-8") as f:
            manifest = json.load(f)
        with open(self.docx, "rb") as f:
            expect = hashlib.sha256(f.read()).hexdigest()
        self.assertEqual(manifest["sha256"], expect)
        self.assertEqual(manifest["counts"]["media"], 1)

    def test_existing_needs_force(self):
        build_doc(self.docx)
        root = os.path.join(self.dir, "milestone")
        run("docx_milestone.py", ["--src", self.docx, "--root", root,
                                  "--name", "p0"])
        code, _, err = run("docx_milestone.py",
                           ["--src", self.docx, "--root", root,
                            "--name", "p0"])
        self.assertEqual(code, 1)
        self.assertIn("--force", err)


class TestHelp(unittest.TestCase):

    def test_all_scripts_help(self):
        for script in ("docx_inventory.py", "docx_link_audit.py",
                       "docx_version_compare.py", "docx_milestone.py",
                       "skill_resolver.py"):
            p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script),
                                "--help"], capture_output=True, env=env())
            self.assertEqual(p.returncode, 0, script)
            self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower(), script)


if __name__ == "__main__":
    unittest.main(verbosity=2)