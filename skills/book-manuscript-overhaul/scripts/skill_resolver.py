#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""skill_resolver.py — 跨技能脚本定位（book-manuscript-overhaul）

写回能力只在 word-revision 实现一份；本技能通过已安装路径调用，不复制代码。
解析顺序：环境变量 > 安装目录 > None。

  WORD_REVISION_DIR  → ~/.claude/skills/word-revision/scripts
  PAPER_REVIEW_DIR   → ~/.claude/skills/paper-review/scripts
"""
import os
import sys


def _scripts_dir(skill, env_var):
    val = os.environ.get(env_var)
    if val and os.path.isdir(val):
        return val
    cand = os.path.join(os.path.expanduser("~"), ".claude", "skills", skill,
                        "scripts")
    return cand if os.path.isdir(cand) else None


def word_revision_scripts():
    return _scripts_dir("word-revision", "WORD_REVISION_DIR")


def paper_review_scripts():
    return _scripts_dir("paper-review", "PAPER_REVIEW_DIR")


def require_word_revision():
    path = word_revision_scripts()
    if not path:
        raise RuntimeError(
            "未找到 word-revision 脚本目录：请先 `python install.py install "
            "word-revision`，或设置环境变量 WORD_REVISION_DIR")
    return path


def require_paper_review():
    path = paper_review_scripts()
    if not path:
        raise RuntimeError(
            "未找到 paper-review 脚本目录：请先 `python install.py install "
            "paper-review`，或设置环境变量 PAPER_REVIEW_DIR")
    return path


def main():
    import argparse
    import json
    parser = argparse.ArgumentParser(
        description="解析 word-revision / paper-review 已安装脚本目录（环境变量优先）")
    parser.add_argument("--json", action="store_true",
                        help="输出 JSON（默认即 JSON，保留兼容）")
    parser.parse_args()
    print(json.dumps({
        "success": True,
        "word_revision": word_revision_scripts(),
        "paper_review": paper_review_scripts(),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()