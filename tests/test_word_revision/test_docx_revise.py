#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_docx_revise.py — word-revision 修订引擎单元测试（v3.0.0）

覆盖：段落清单与保护标记；run 级 splice（前后缀保留）；对象/域段落跳过（manual）；
old 不一致（ambiguous）；dry-run；对象计数门禁；作者与稳定 ID；回滚；CLI 错误路径。
运行：python tests/test_word_revision/test_docx_revise.py
"""
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from lxml import etree

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fixtures  # noqa: E402

SCRIPT = os.path.normpath(os.path.join(
    HERE, "..", "..", "skills", "word-revision", "scripts", "docx_revise.py"))
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def q(tag):
    return "{%s}%s" % (W, tag)


def run(args):
    p = subprocess.run([sys.executable, SCRIPT] + args, capture_output=True)
    out = p.stdout.decode("utf-8", errors="replace")
    err = p.stderr.decode("utf-8", errors="replace")
    try:
        return p.returncode, json.loads(out), err
    except json.JSONDecodeError:
        return p.returncode, None, out + err


def load_root(path, part="word/document.xml"):
    with zipfile.ZipFile(path) as zf:
        return etree.fromstring(zf.read(part))


def paras(root):
    return list(root.iter(q("p")))


def ptext(p):
    return "".join(t.text or "" for t in p.iter(q("t")))


def revisions(root):
    out = []
    for el in root.iter():
        if el.tag in (q("ins"), q("del")):
            out.append((el.tag.split("}")[1], el.get(q("id")),
                        el.get(q("author")),
                        "".join(t.text or ""
                                for t in el.iter(q("delText"), q("t")))))
    return out


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = self.tmp.name
        self.src = os.path.join(self.dir, "in.docx")
        self.out = os.path.join(self.dir, "out.docx")
        self.edits = os.path.join(self.dir, "edits.json")

    def tearDown(self):
        self.tmp.cleanup()

    def write_edits(self, items):
        with open(self.edits, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False)

    def list_paras(self, path=None):
        code, js, err = run(["--src", path or self.src, "--list-paragraphs"])
        self.assertEqual(code, 0, err)
        return js["paragraphs"]

    def find_id(self, items, needle):
        for it in items:
            if needle in it["text"]:
                return it["paragraph_id"]
        self.fail("未找到包含 %r 的段落" % needle)

    def apply(self, items, *extra):
        self.write_edits(items)
        return run(["--src", self.src, "--out", self.out,
                    "--edits", self.edits] + list(extra))


class TestListParagraphs(Base):

    def test_text_docx_listing(self):
        fixtures.build_text_docx(self.src)
        items = self.list_paras()
        texts = [it["text"] for it in items]
        self.assertIn("第一段：这是原文句子。", texts)
        self.assertIn("第二段：无需修改。", texts)
        for it in items:
            self.assertIn("paragraph_id", it)
            self.assertFalse(it["protected"])

    def test_object_and_table_listing(self):
        fixtures.build_object_docx(self.src)
        items = self.list_paras()
        pic = [it for it in items if "图片段落" in it["text"]][0]
        self.assertTrue(pic["protected"])
        plain = [it for it in items if "纯文本段落" in it["text"]][0]
        self.assertFalse(plain["protected"])
        cell = [it for it in items if it["text"] == "表头A"][0]
        self.assertFalse(cell["protected"])
        self.assertTrue(cell["paragraph_id"].startswith("document:"))

    def test_field_paragraph_protected(self):
        fixtures.build_field_docx(self.src)
        items = self.list_paras()
        fld = [it for it in items if "图1" in it["text"]][0]
        self.assertTrue(fld["protected"])


class TestApply(Base):

    def test_simple_replace_and_splice(self):
        fixtures.build_text_docx(self.src)
        pid = self.find_id(self.list_paras(), "第一段：这是原文句子。")
        code, js, err = self.apply([{
            "paragraph_id": pid,
            "old": "第一段：这是原文句子。",
            "new": "第一段：这是修改后的句子。"}])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["applied"]), 1)
        self.assertTrue(js["verified"])
        self.assertEqual(js["counts_before"], js["counts_after"])
        self.assertTrue(os.path.isfile(self.out))
        root = load_root(self.out)
        p = [x for x in paras(root) if "修改后" in ptext(x)][0]
        self.assertEqual(ptext(p), "第一段：这是修改后的句子。")
        revs = revisions(p)
        tags = [r[0] for r in revs]
        self.assertIn("del", tags)
        self.assertIn("ins", tags)
        dels = [r[3] for r in revs if r[0] == "del"]
        inss = [r[3] for r in revs if r[0] == "ins"]
        self.assertIn("原文", dels[0])
        self.assertIn("修改后", inss[0])
        # 公共前缀保留为普通 run（不在修订里）
        direct = "".join(t.text or "" for r in p.findall(q("r"))
                         for t in r.iter(q("t")))
        self.assertTrue(direct.startswith("第一段：这是"))

    def test_dry_run_no_write(self):
        fixtures.build_text_docx(self.src)
        pid = self.find_id(self.list_paras(), "第一段")
        code, js, err = self.apply([{
            "paragraph_id": pid, "old": "第一段：这是原文句子。",
            "new": "第一段：改。"}], "--dry-run")
        self.assertEqual(code, 0, err)
        self.assertTrue(js["dry_run"])
        self.assertFalse(os.path.exists(self.out))

    def test_ambiguous_old_mismatch(self):
        fixtures.build_text_docx(self.src)
        pid = self.find_id(self.list_paras(), "第一段")
        code, js, err = self.apply([{
            "paragraph_id": pid, "old": "不存在的原句。",
            "new": "新句。"}])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["ambiguous"]), 1)
        self.assertFalse(js["complete"])

    def test_old_equals_new_skipped(self):
        fixtures.build_text_docx(self.src)
        pid = self.find_id(self.list_paras(), "第二段")
        code, js, err = self.apply([{
            "paragraph_id": pid, "old": "第二段：无需修改。",
            "new": "第二段：无需修改。"}])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["skipped"]), 1)
        self.assertEqual(len(js["applied"]), 0)

    def test_missing_paragraph_id(self):
        fixtures.build_text_docx(self.src)
        code, js, err = self.apply([{
            "paragraph_id": "document:999", "old": "x", "new": "y"}])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["missing"]), 1)

    def test_picture_paragraph_manual(self):
        fixtures.build_object_docx(self.src)
        pid = self.find_id(self.list_paras(), "图片段落")
        code, js, err = self.apply([{
            "paragraph_id": pid, "old": "图片段落：", "new": "图片段落（改）："}])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["manual"]), 1)
        with zipfile.ZipFile(self.out) as zf:
            xml = zf.read("word/document.xml").decode("utf-8")
        self.assertIn("<w:drawing", xml)

    def test_field_paragraph_manual(self):
        fixtures.build_field_docx(self.src)
        pid = self.find_id(self.list_paras(), "图1")
        code, js, err = self.apply([{
            "paragraph_id": pid, "old": "参见：图1", "new": "参见：图2"}])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["manual"]), 1)

    def test_table_cell_paragraph_editable(self):
        fixtures.build_object_docx(self.src)
        pid = self.find_id(self.list_paras(), "表头A")
        code, js, err = self.apply([{
            "paragraph_id": pid, "old": "表头A", "new": "表头甲"}])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["applied"]), 1)
        root = load_root(self.out)
        self.assertIn("表头甲", [ptext(p) for p in paras(root)])

    def test_author_and_stable_ids(self):
        fixtures.build_text_docx(self.src)
        items = self.list_paras()
        pid1 = self.find_id(items, "第一段")
        pid2 = self.find_id(items, "第二段")
        code, js, err = self.apply([
            {"paragraph_id": pid1, "old": "第一段：这是原文句子。",
             "new": "第一段：甲。"},
            {"paragraph_id": pid2, "old": "第二段：无需修改。",
             "new": "第二段：乙。"},
        ], "--author", "整备")
        self.assertEqual(code, 0, err)
        root = load_root(self.out)
        revs = revisions(root)
        self.assertEqual(len(revs), 4)
        self.assertTrue(all(r[2] == "整备" for r in revs))
        ids = [r[1] for r in revs]
        self.assertEqual(len(ids), len(set(ids)))

    def test_simple_text_flags(self):
        fixtures.build_text_docx(self.src)
        pid = self.find_id(self.list_paras(), "第一段")
        code, js, err = run(["--src", self.src, "--out", self.out,
                             "--paragraph-id", pid,
                             "--old-text", "第一段：这是原文句子。",
                             "--new-text", "第一段：简式改。"])
        self.assertEqual(code, 0, err)
        self.assertEqual(len(js["applied"]), 1)

    def test_src_equals_out_rejected(self):
        fixtures.build_text_docx(self.src)
        self.write_edits([])
        code, _, err = run(["--src", self.src, "--out", self.src,
                            "--edits", self.edits])
        self.assertEqual(code, 1)
        self.assertIn("不能与源文件相同", err)

    def test_invalid_edits_json_exit1(self):
        fixtures.build_text_docx(self.src)
        with open(self.edits, "w", encoding="utf-8") as f:
            f.write("{bad json")
        code, _, err = run(["--src", self.src, "--out", self.out,
                            "--edits", self.edits])
        self.assertEqual(code, 1)
        self.assertIn("--edits", err)

    def test_rollback(self):
        fixtures.build_text_docx(self.src)
        shutil.copyfile(self.src, self.out)          # 应用前已存在的输出
        with open(self.out, "rb") as f:
            before = f.read()
        pid = self.find_id(self.list_paras(), "第一段")
        code, js, err = self.apply([{
            "paragraph_id": pid, "old": "第一段：这是原文句子。",
            "new": "第一段：回滚测试。"}])
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.isfile(self.out + ".bak"))
        code, js, err = run(["--out", self.out, "--rollback"])
        self.assertEqual(code, 0, err)
        with open(self.out, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_rollback_without_backup_exit1(self):
        code, _, err = run(["--out", os.path.join(self.dir, "none.docx"),
                            "--rollback"])
        self.assertEqual(code, 1)
        self.assertIn("回滚备份", err)

    def test_help(self):
        p = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)