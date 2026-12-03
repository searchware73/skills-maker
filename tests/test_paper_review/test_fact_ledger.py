#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""test_fact_ledger.py — 事实台账单元测试（v2.2）

覆盖：init/import/set/report/validate；空台账禁止；全部 pending 禁止；
--require-complete；重复 id；非法表头；CLI 错误路径。
运行：python tests/test_paper_review/test_fact_ledger.py
"""
import csv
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
    HERE, "..", "..", "skills", "paper-review", "scripts", "fact_ledger.py"))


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
        self.ledger = os.path.join(self.dir, "facts.csv")
        self.cand = os.path.join(self.dir, "candidates.txt")

    def tearDown(self):
        self.tmp.cleanup()

    def write_candidates(self, lines):
        with open(self.cand, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

    def rows(self):
        with open(self.ledger, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))


class TestInit(Base):

    def test_init_creates_header(self):
        code, js, err = run(["init", "--ledger", self.ledger])
        self.assertEqual(code, 0, err)
        self.assertTrue(os.path.isfile(self.ledger))
        with open(self.ledger, encoding="utf-8-sig") as f:
            header = f.readline().strip()
        self.assertEqual(header.split(",")[0], "id")
        self.assertIn("v2_status", header)

    def test_init_existing_needs_force(self):
        run(["init", "--ledger", self.ledger])
        code, _, err = run(["init", "--ledger", self.ledger])
        self.assertEqual(code, 1)
        self.assertIn("--force", err)


class TestImport(Base):

    def setUp(self):
        super().setUp()
        run(["init", "--ledger", self.ledger])

    def test_import_assigns_ids(self):
        self.write_candidates(["第1章\t美军航母部署在加勒比海。",
                               "2026年5月福特号返回诺福克。"])
        code, js, err = run(["import", "--ledger", self.ledger,
                             "--input", self.cand])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["added"], 2)
        rows = self.rows()
        self.assertEqual([r["id"] for r in rows], ["F-0001", "F-0002"])
        self.assertEqual(rows[0]["chapter"], "第1章")
        self.assertEqual(rows[0]["v2_status"], "pending")
        self.assertTrue(rows[1]["claim"].startswith("2026年"))

    def test_import_second_batch_continues_ids(self):
        self.write_candidates(["甲。"])
        run(["import", "--ledger", self.ledger, "--input", self.cand])
        self.write_candidates(["乙。"])
        run(["import", "--ledger", self.ledger, "--input", self.cand])
        self.assertEqual([r["id"] for r in self.rows()], ["F-0001", "F-0002"])


class TestSetAndValidate(Base):

    def setUp(self):
        super().setUp()
        run(["init", "--ledger", self.ledger])
        self.write_candidates(["甲主张。", "乙主张。"])
        run(["import", "--ledger", self.ledger, "--input", self.cand])

    def test_set_updates_row(self):
        code, js, err = run(["set", "--ledger", self.ledger, "--id", "F-0001",
                             "--status", "changed", "--conclusion", "已改",
                             "--tier", "A", "--confidence", "高",
                             "--action", "changed", "--page", "p.3"])
        self.assertEqual(code, 0, err)
        row = js["row"]
        self.assertEqual(row["v2_status"], "changed")
        self.assertEqual(row["source_tier"], "A")
        self.assertEqual(row["confidence"], "高")

    def test_set_invalid_id(self):
        code, _, err = run(["set", "--ledger", self.ledger, "--id", "F-9999",
                            "--status", "changed"])
        self.assertEqual(code, 1)
        self.assertIn("无此 id", err)

    def test_set_invalid_status_exit2(self):
        code, _, _ = run(["set", "--ledger", self.ledger, "--id", "F-0001",
                          "--status", "done"])
        self.assertEqual(code, 2)

    def test_validate_rejects_all_pending(self):
        code, js, err = run(["validate", "--ledger", self.ledger])
        self.assertEqual(code, 1)
        self.assertFalse(js["success"])
        self.assertTrue(any("pending" in p for p in js["problems"]))

    def test_validate_require_complete(self):
        run(["set", "--ledger", self.ledger, "--id", "F-0001",
             "--status", "commented"])
        code, _, _ = run(["validate", "--ledger", self.ledger])
        self.assertEqual(code, 0)     # 部分回填即可通过（非全 pending）
        code, js, _ = run(["validate", "--ledger", self.ledger,
                           "--require-complete"])
        self.assertEqual(code, 1)
        self.assertTrue(any("F-0002" in p for p in js["problems"]))

    def test_validate_empty_ledger(self):
        run(["init", "--ledger", os.path.join(self.dir, "empty.csv")])
        code, js, _ = run(["validate", "--ledger",
                           os.path.join(self.dir, "empty.csv")])
        self.assertEqual(code, 1)
        self.assertTrue(any("台账为空" in p for p in js["problems"]))
        code2, _, _ = run(["validate", "--ledger",
                           os.path.join(self.dir, "empty.csv"),
                           "--allow-empty"])
        self.assertEqual(code2, 0)

    def test_validate_duplicate_id(self):
        rows = self.rows()
        rows.append(dict(rows[0]))
        with open(self.ledger, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        code, js, _ = run(["validate", "--ledger", self.ledger])
        self.assertEqual(code, 1)
        self.assertTrue(any("重复" in p for p in js["problems"]))

    def test_report_counts(self):
        run(["set", "--ledger", self.ledger, "--id", "F-0001",
             "--status", "changed", "--tier", "B"])
        out = os.path.join(self.dir, "report.md")
        code, js, err = run(["report", "--ledger", self.ledger,
                             "--output", out])
        self.assertEqual(code, 0, err)
        self.assertEqual(js["by_status"]["changed"], 1)
        self.assertEqual(js["by_status"]["pending"], 1)
        self.assertTrue(os.path.isfile(out))
        with open(out, encoding="utf-8") as f:
            self.assertIn("状态分布", f.read())

    def test_help(self):
        p = subprocess.run([sys.executable, SCRIPT, "--help"], capture_output=True)
        self.assertEqual(p.returncode, 0)
        self.assertIn(b"usage", p.stdout.lower() + p.stderr.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)