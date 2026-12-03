#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_style_lint.py — 中文规范确定性检查单元测试（v2.2）

覆盖：S1-1…S1-5、S2-1、S2-2、S3-1、S5-1 各规则；代码/URL 屏蔽；干净文本；
markdown 报告；CLI 错误路径。
运行：python tests/test_paper_review/test_style_lint.py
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
SCRIPT = os.path.normpath(os.path.join(
    HERE, "..", "..", "skills", "paper-review", "scripts", "style_lint.py"))

BAD = """# 测试

本文研究word文档,并给出结论.
他说"这是直引号"。
数值...范围20-30%。
年份90年与2020年并存。
破折号—使用不当。
《书名《内嵌》》。
单位10km取值。
"""

CLEAN = """# 干净文本

本文研究数字孪生技术，结论如下：方法有效，数据完整。
参考文献见附录。
"""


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

    def write(self, text, name="draft.md"):
        path = os.path.join(self.dir, name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return path


class TestRules(Base):

    def test_all_rules_fire(self):
        path = self.write(BAD)
        code, js, err = run(["--input", path])
        self.assertEqual(code, 0, err)
        counts = js["by_rule"]
        for rule in ("S1-1", "S1-2", "S1-3", "S1-4", "S1-5",
                     "S2-1", "S2-2", "S3-1", "S5-1"):
            self.assertGreaterEqual(counts.get(rule, 0), 1,
                                    "规则 %s 未命中: %s" % (rule, counts))
        self.assertGreaterEqual(js["warnings"], 7)
        self.assertGreaterEqual(js["infos"], 2)

    def test_clean_text(self):
        path = self.write(CLEAN)
        code, js, err = run(["--input", path])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["findings"], [])
        self.assertEqual(js["by_rule"], {})

    def test_url_and_code_masked(self):
        text = "见 https://example.com/a,b 与 `code,`，正文。\n"
        path = self.write(text)
        code, js, err = run(["--input", path])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["by_rule"], {})

    def test_finding_fields(self):
        path = self.write("年份90年。\n")
        code, js, err = run(["--input", path])
        self.assertEqual(code, 0, err)
        f = js["findings"][0]
        self.assertEqual(f["rule"], "S2-1")
        self.assertEqual(f["severity"], "warn")
        self.assertEqual(f["line"], 1)
        self.assertIn("GB/T 15835", f["basis"])
        self.assertIn("90年", f["excerpt"])

    def test_markdown_report(self):
        path = self.write(BAD)
        out = os.path.join(self.dir, "style_lint.md")
        code, js, err = run(["--input", path, "--output", out])
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.isfile(out))
        self.assertEqual(js["output"], out.replace("\\", "/"))
        with open(out, encoding="utf-8") as f:
            md = f.read()
        self.assertIn("## 命中清单", md)
        self.assertIn("S2-1", md)

    def test_missing_input_exit1(self):
        code, _, err = run(["--input", os.path.join(self.dir, "nope.md")])
        self.assertEqual(code, 1)
        self.assertIn("读取失败", err)

    def test_help(self):
        p = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)