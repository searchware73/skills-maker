#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fact_ledger.py — 事实台账（paper-review v2.2，D1 事实核查基础）

目标：候选抽取后**立即建行**，逐条回填状态，禁止“空台账 + 口头声称已核”。
schema 见 references/fact-ledger-schema.md；列固定为：

  id,chapter,claim,v2_status,conclusion,source_tier,source_url,page,
  confidence,action,notes

v2_status ∈ pending（待核）/ changed（已改正文）/ commented（已加批注）/
            unverifiable（无法核实，保留原文）
source_tier ∈ A（原文）/ B（官方二手）/ C（可靠参考）/ 空
confidence ∈ 高 / 中 / 低 / 空

用法：
  python fact_ledger.py init --ledger facts.csv [--force]
  python fact_ledger.py import --ledger facts.csv --input candidates.txt [--chapter 1]
       # candidates.txt：每行一条候选；可写成 “章节<TAB>主张”
  python fact_ledger.py set --ledger facts.csv --id F-0001 --status changed \
       [--conclusion ...] [--tier A] [--url ...] [--page ...] [--confidence 高] \
       [--action ...] [--notes ...]
  python fact_ledger.py report --ledger facts.csv [--output report.md]
  python fact_ledger.py validate --ledger facts.csv [--require-complete] [--allow-empty]

stdout（JSON）：{"success": true, "ledger": "...", ...}
退出码：0=成功；1=校验失败/文件错误；2=参数错误。
"""
import argparse
import csv
import io
import json
import os
import re
import sys

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                      errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8",
                                      errors="replace")

FIELDS = ["id", "chapter", "claim", "v2_status", "conclusion", "source_tier",
          "source_url", "page", "confidence", "action", "notes"]
STATUSES = ("pending", "changed", "commented", "unverifiable")
TIERS = ("A", "B", "C", "")
CONFIDENCES = ("高", "中", "低", "")
ID_RE = re.compile(r"^F-\d{4}$")


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def read_rows(path):
    if not os.path.isfile(path):
        fail("台账不存在: %s" % path, 1)
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            fail("台账表头不符（应为 %s）" % ",".join(FIELDS), 1)
        return list(reader)


def write_rows(path, rows):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    os.replace(tmp, path)


def next_ids(rows):
    nums = []
    for r in rows:
        m = re.match(r"^F-(\d+)$", r.get("id", ""))
        if m:
            nums.append(int(m.group(1)))
    start = max(nums) + 1 if nums else 1
    return start


def cmd_init(args):
    if os.path.exists(args.ledger) and not args.force:
        fail("台账已存在（如需重建加 --force）: %s" % args.ledger, 1)
    write_rows(args.ledger, [])
    print(json.dumps({"success": True, "ledger": args.ledger.replace("\\", "/"),
                      "rows": 0}, ensure_ascii=False, indent=2))


def cmd_import(args):
    rows = read_rows(args.ledger)
    if not os.path.isfile(args.input):
        fail("候选文件不存在: %s" % args.input, 1)
    added = 0
    start = next_ids(rows)
    with open(args.input, encoding="utf-8-sig") as f:
        for line in f:
            text = line.strip()
            if not text:
                continue
            chapter = args.chapter or ""
            if "\t" in text:
                chapter, text = text.split("\t", 1)
                text = text.strip()
            rows.append({
                "id": "F-%04d" % (start + added), "chapter": chapter,
                "claim": text, "v2_status": "pending", "conclusion": "",
                "source_tier": "", "source_url": "", "page": "",
                "confidence": "", "action": "", "notes": "",
            })
            added += 1
    write_rows(args.ledger, rows)
    print(json.dumps({"success": True, "ledger": args.ledger.replace("\\", "/"),
                      "added": added, "total": len(rows)},
                     ensure_ascii=False, indent=2))


def cmd_set(args):
    rows = read_rows(args.ledger)
    idx = {r["id"]: r for r in rows}
    if args.id not in idx:
        fail("台账中无此 id: %s" % args.id, 1)
    row = idx[args.id]
    if args.status is not None:
        if args.status not in STATUSES:
            fail("非法状态 %s（可选 %s）" % (args.status, "/".join(STATUSES)), 1)
        row["v2_status"] = args.status
    if args.tier is not None:
        if args.tier not in TIERS:
            fail("非法来源层级 %s（A/B/C）" % args.tier, 1)
        row["source_tier"] = args.tier
    if args.confidence is not None:
        if args.confidence not in CONFIDENCES:
            fail("非法置信度 %s（高/中/低）" % args.confidence, 1)
        row["confidence"] = args.confidence
    for attr, key in (("conclusion", "conclusion"), ("url", "source_url"),
                      ("page", "page"), ("action", "action"),
                      ("notes", "notes")):
        val = getattr(args, attr)
        if val is not None:
            row[key] = val
    write_rows(args.ledger, rows)
    print(json.dumps({"success": True, "ledger": args.ledger.replace("\\", "/"),
                      "id": args.id, "row": row}, ensure_ascii=False, indent=2))


def cmd_report(args):
    rows = read_rows(args.ledger)
    by_status, by_tier, by_conf = {}, {}, {}
    for r in rows:
        by_status[r["v2_status"]] = by_status.get(r["v2_status"], 0) + 1
        by_tier[r["source_tier"] or "未填"] = \
            by_tier.get(r["source_tier"] or "未填", 0) + 1
        by_conf[r["confidence"] or "未填"] = \
            by_conf.get(r["confidence"] or "未填", 0) + 1
    result = {"success": True, "ledger": args.ledger.replace("\\", "/"),
              "total": len(rows), "by_status": by_status,
              "by_tier": by_tier, "by_confidence": by_conf,
              "output": None}
    if args.output:
        lines = [
            "# 事实台账报告", "",
            "- 台账：%s" % args.ledger.replace("\\", "/"),
            "- 总数：%d" % len(rows), "",
            "## 状态分布", "",
            "| 状态 | 条数 |", "|---|---|",
        ]
        for k in sorted(by_status):
            lines.append("| %s | %d |" % (k, by_status[k]))
        lines += ["", "## 来源层级", "", "| 层级 | 条数 |", "|---|---|"]
        for k in sorted(by_tier):
            lines.append("| %s | %d |" % (k, by_tier[k]))
        lines.append("")
        with open(args.output, "w", encoding="utf-8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
        result["output"] = args.output.replace("\\", "/")
    print(json.dumps(result, ensure_ascii=False, indent=2))


def cmd_validate(args):
    rows = read_rows(args.ledger)
    problems = []
    if not rows:
        if not args.allow_empty:
            problems.append("台账为空：候选抽取后必须立即建行（禁止空台账）")
    seen = set()
    for i, r in enumerate(rows, 2):
        rid = r.get("id", "")
        if not ID_RE.match(rid):
            problems.append("第 %d 行 id 非法: %s" % (i, rid))
        if rid in seen:
            problems.append("第 %d 行 id 重复: %s" % (i, rid))
        seen.add(rid)
        if r.get("v2_status") not in STATUSES:
            problems.append("第 %d 行状态非法: %s" % (i, r.get("v2_status")))
        if r.get("source_tier") not in TIERS:
            problems.append("第 %d 行来源层级非法: %s" % (i, r.get("source_tier")))
    pending = [r["id"] for r in rows if r.get("v2_status") == "pending"]
    if rows and len(pending) == len(rows):
        problems.append("全部 %d 条仍为 pending：台账未回填" % len(rows))
    if args.require_complete and pending:
        problems.append("仍有 %d 条 pending（--require-complete）：%s"
                        % (len(pending), ", ".join(pending[:10])))
    result = {"success": not problems, "ledger": args.ledger.replace("\\", "/"),
              "rows": len(rows), "pending": len(pending),
              "problems": problems}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if problems:
        for p in problems:
            print("问题：%s" % p, file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="事实台账（facts.csv）管理")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_init = sub.add_parser("init", help="创建空台账（固定表头）")
    p_init.add_argument("--ledger", required=True)
    p_init.add_argument("--force", action="store_true")
    p_imp = sub.add_parser("import", help="导入候选（每行一条，可 “章节<TAB>主张”）")
    p_imp.add_argument("--ledger", required=True)
    p_imp.add_argument("--input", required=True)
    p_imp.add_argument("--chapter", default=None)
    p_set = sub.add_parser("set", help="回填单条（状态/结论/来源/置信度）")
    p_set.add_argument("--ledger", required=True)
    p_set.add_argument("--id", required=True)
    p_set.add_argument("--status", choices=STATUSES)
    p_set.add_argument("--conclusion")
    p_set.add_argument("--tier", choices=TIERS)
    p_set.add_argument("--url")
    p_set.add_argument("--page")
    p_set.add_argument("--confidence", choices=CONFIDENCES)
    p_set.add_argument("--action")
    p_set.add_argument("--notes")
    p_rep = sub.add_parser("report", help="统计分布（可输出 markdown）")
    p_rep.add_argument("--ledger", required=True)
    p_rep.add_argument("--output", default=None)
    p_val = sub.add_parser("validate", help="校验 schema/状态/回填")
    p_val.add_argument("--ledger", required=True)
    p_val.add_argument("--require-complete", action="store_true")
    p_val.add_argument("--allow-empty", action="store_true")
    args = parser.parse_args()

    if args.cmd == "init":
        cmd_init(args)
    elif args.cmd == "import":
        cmd_import(args)
    elif args.cmd == "set":
        cmd_set(args)
    elif args.cmd == "report":
        cmd_report(args)
    else:
        cmd_validate(args)


if __name__ == "__main__":
    main()