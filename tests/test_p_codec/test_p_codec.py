#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_p_codec.py — p_codec 核心、快捷模式、批量与换密码测试。

运行：python tests/test_p_codec/test_p_codec.py
"""
import io
import os
import subprocess
import sys
import tempfile
import unittest

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.normpath(os.path.join(HERE, "..", "..", "skills", "p-codec"))
SCRIPT = os.path.join(SKILL_DIR, "scripts", "p_codec.py")
sys.path.insert(0, os.path.join(SKILL_DIR, "scripts"))

import p_codec  # noqa: E402

MASTER = "TEST_ONLY_DO_NOT_USE"
ID = "07010148"
VECTORS = {
    0: "07010148LXA",
    1: "07010148SOP",
    2: "07010148YCS",
    10: "07010148KRB",
    50: "07010148NIV",
    177: "07010148YTO",
    800: "07010148KKH",
    1400: "07010148BTN",
    17575: "07010148LNZ",
}


class TestCore(unittest.TestCase):
    def test_encode_vectors(self):
        for p, code in VECTORS.items():
            self.assertEqual(p_codec.encode_code(ID, p, MASTER), code)

    def test_decode_is_inverse(self):
        for p, code in VECTORS.items():
            self.assertEqual(p_codec.decode_code(code, MASTER), p)

    def test_empty_master(self):
        code = p_codec.encode_code(ID, 177, "")
        self.assertEqual(code, "07010148KYE")
        self.assertEqual(p_codec.decode_code(code, ""), 177)

    def test_rekey_cell(self):
        old = p_codec.encode_code(ID, 177, "OLD_TEST")
        new_raw, p = p_codec._rekey_cell(old, "OLD_TEST", "NEW_TEST")
        self.assertEqual(p, 177)
        self.assertEqual(p_codec.decode_code(new_raw, "NEW_TEST"), 177)

    def test_masked_loop_count(self):
        chars = list("abc") + ["\x08", "d", "\r"]
        writes = []
        result = p_codec._masked_loop("主密码：", lambda: chars.pop(0), writes.append)
        self.assertEqual(result, "abd")
        self.assertTrue(any("1 个字符" in w for w in writes))
        self.assertTrue(any("0 个字符" in w for w in writes))


class TestCli(unittest.TestCase):
    def _run(self, args, timeout=30):
        env = os.environ.copy()
        env["P_CODEC_MASTER"] = MASTER
        return subprocess.run(
            [sys.executable, SCRIPT] + args + ["--master-env"],
            capture_output=True, text=True, encoding="utf-8",
            env=env, timeout=timeout,
        )

    def test_shortcut_encode(self):
        r = self._run([ID, "177"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "07010148YTO")

    def test_shortcut_decode(self):
        r = self._run(["07010148YTO"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.strip(), "177")

    def test_batch_encode_decode(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl 未安装")
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.xlsx")
            out = os.path.join(td, "out.xlsx")
            back = os.path.join(td, "back.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(["编号", "p"])
            ws.append([ID, 177])
            ws.append(["07010149", 42])
            wb.save(src)
            r = self._run(["--mode", "encode", "--input", src, "--output", out])
            self.assertEqual(r.returncode, 0, r.stderr)
            wb = openpyxl.load_workbook(out)
            ws = wb.active
            self.assertEqual(ws.cell(row=2, column=3).value, "07010148YTO")
            r = self._run(["--mode", "decode", "--input", out, "--output", back])
            self.assertEqual(r.returncode, 0, r.stderr)
            wb = openpyxl.load_workbook(back)
            ws = wb.active
            self.assertEqual(ws.cell(row=2, column=4).value, 177)

    def test_p_column_only_p_or_P(self):
        try:
            import openpyxl
        except ImportError:
            self.skipTest("openpyxl 未安装")
        with tempfile.TemporaryDirectory() as td:
            src = os.path.join(td, "in.xlsx")
            out = os.path.join(td, "out.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(["编号", "数值"])
            ws.append([ID, 177])
            wb.save(src)
            r = self._run(["--mode", "encode", "--input", src, "--output", out])
            self.assertEqual(r.returncode, 3)
            self.assertFalse(os.path.exists(out))


if __name__ == "__main__":
    unittest.main(verbosity=2)