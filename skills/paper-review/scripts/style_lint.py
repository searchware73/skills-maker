#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""style_lint.py — 中文规范确定性检查（paper-review v2.2）

依据（规则 ID 前缀 → 标准）：
  S1  GB/T 15834—2011《标点符号用法》
  S2  GB/T 15835—2011《出版物上数字用法》
  S3  CY/T 154—2017《中文出版物夹用英文的编辑规范》
  S5  GB 3100—1993《国际单位制及其应用》
完整规则与条款号见 references/standards-checklist.md（依据 docs/paper-review-v2.2-standards.md）。

机器可判子集（语义项如术语/译名由 S3/S4 席按清单人工核）：
  S1-1  中文语境使用半角 , ; : ! ?
  S1-2  直引号 " 或双引号嵌套
  S1-3  中文语境使用 ASCII 省略号 ...
  S1-4  单个一字线 —（应为 ——）或中文语境 --
  S1-5  书名号嵌套《…《…
  S2-1  两位数字年份（如 90 年；应为 1990 年）
  S2-2  数值范围使用连接号 -（应为 ~；百分数/计量单位场景）
  S3-1  中英文相邻未加空格（建议项）
  S5-1  数值与单位符号之间缺空格（%、° 等除外，建议项）

用法：
  python style_lint.py --input draft.md [--output style_lint.md]

stdout（JSON）：
  {"success": true, "input": "...", "findings": [...], "by_rule": {...},
   "errors": N, "warnings": N, "infos": N, "output": "..."}

退出码：0=成功（含发现）；1=文件读取失败；2=参数错误。
规则为建议/告警级，不阻断流水线；S1/S2 级别为 warn，S3/S5 为 info。
"""
import argparse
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

BASIS = {
    "S1": "GB/T 15834—2011",
    "S2": "GB/T 15835—2011",
    "S3": "CY/T 154—2017",
    "S5": "GB 3100—1993",
}

# (rule, severity, pattern, message)
RULES = [
    ("S1-1", "warn",
     re.compile(r"[㐀-鿿][,;:!?]|[,;:!?][㐀-鿿]"),
     "中文语境使用半角标点（应为全角 ，；：！？）"),
    ("S1-2", "warn",
     re.compile(r"[㐀-鿿]\"|\"[㐀-鿿]|“[^”]*“[^”]*”"),
     "直引号或双引号嵌套（应使用 “”（外双内单）”"),
    ("S1-3", "warn",
     re.compile(r"[㐀-鿿]\.\.\.|\.\.\.[㐀-鿿]"),
     "中文语境使用 ASCII 省略号（应为 ……）"),
    ("S1-4", "warn",
     re.compile(r"(?<!—)—(?!—)|[㐀-鿿]--|--[㐀-鿿]"),
     "单个一字线或 --（破折号应为 ——）"),
    ("S1-5", "warn",
     re.compile(r"《[^》]*《"),
     "书名号嵌套（内层应为 〈〉）"),
    ("S2-1", "warn",
     re.compile(r"(?<!\d)\d{2}年"),
     "年份简写为两位数字（应写完整年份）"),
    ("S2-2", "warn",
     re.compile(r"\d+\s*-\s*\d+(?=\s*(?:%|％|千米|公里|米|公斤|千克|吨|小时|分钟|秒|"
                r"个|种|项|篇|页))"),
     "数值范围使用连接号 -（应为 ~）"),
    ("S3-1", "info",
     re.compile(r"[㐀-鿿][A-Za-z]|[A-Za-z][㐀-鿿]"),
     "中英文相邻建议加空格（CY/T 154）"),
    ("S5-1", "info",
     re.compile(r"\d(?:km|kg|MHz|GHz|kHz|Hz|kW|kV|mA|MB|GB|TB|min|h|s|m|g)"
                r"(?![A-Za-z])"),
     "数值与单位符号之间建议留空格（%、° 等除外）"),
]

MASK_PATTERNS = [
    re.compile(r"`[^`]*`"),
    re.compile(r"https?://\S+"),
    re.compile(r"<[^>]+>"),
]


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def mask(line):
    """去掉代码片段/URL/HTML 标签（等长空格，保持列位置）。"""
    out = line
    for pat in MASK_PATTERNS:
        out = pat.sub(lambda m: " " * len(m.group(0)), out)
    return out


def lint(text):
    findings = []
    for lineno, line in enumerate(text.splitlines(), 1):
        masked = mask(line)
        for rule, severity, pat, message in RULES:
            for m in pat.finditer(masked):
                findings.append({
                    "rule": rule,
                    "severity": severity,
                    "line": lineno,
                    "column": m.start() + 1,
                    "excerpt": line.strip()[:100],
                    "message": message,
                    "basis": BASIS[rule[:2]],
                })
    return findings


def write_report(path, src, findings):
    counts = {}
    for f in findings:
        counts[f["rule"]] = counts.get(f["rule"], 0) + 1
    lines = [
        "# style_lint — 中文规范检查", "",
        "- 文件：%s" % src.replace("\\", "/"),
        "- 命中：%d（error %d / warn %d / info %d）" % (
            len(findings),
            sum(1 for f in findings if f["severity"] == "error"),
            sum(1 for f in findings if f["severity"] == "warn"),
            sum(1 for f in findings if f["severity"] == "info")),
        "- 规则分布：%s" % ("、".join("%s×%d" % (k, v)
                                      for k, v in sorted(counts.items())) or "无"),
        "", "## 命中清单", "",
        "| 行 | 规则 | 级别 | 摘录 | 依据 |", "|---|---|---|---|---|",
    ]
    for f in findings:
        lines.append("| %d | %s | %s | %s | %s |" % (
            f["line"], f["rule"], f["severity"],
            f["excerpt"].replace("|", "\\|"), f["basis"]))
    lines.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(
        description="中文规范确定性检查（S1/S2/S3/S5，规则见 standards-checklist.md）")
    parser.add_argument("--input", metavar="FILE", required=True,
                        help="待检查的 Markdown/文本")
    parser.add_argument("--output", metavar="FILE", default=None,
                        help="markdown 报告路径（可选）")
    args = parser.parse_args()

    try:
        with open(args.input, encoding="utf-8-sig") as f:
            text = f.read()
    except OSError as e:
        fail("读取失败: %s" % e, 1)

    findings = lint(text)
    report = None
    if args.output:
        try:
            write_report(args.output, args.input, findings)
            report = args.output.replace("\\", "/")
        except OSError as e:
            fail("报告写入失败: %s" % e, 1)

    by_rule = {}
    for f in findings:
        by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
    result = {
        "success": True,
        "input": args.input.replace("\\", "/"),
        "findings": findings,
        "by_rule": by_rule,
        "errors": sum(1 for f in findings if f["severity"] == "error"),
        "warnings": sum(1 for f in findings if f["severity"] == "warn"),
        "infos": sum(1 for f in findings if f["severity"] == "info"),
        "output": report,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()