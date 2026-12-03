#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fetch_standards.py — paper-review 规范原文还原工具（v2.2）

背景（决策 2026-12-03）：GB/T、CY/T 等标准文本受著作权保护，本仓库为公开仓库，
标准原文**不入 git**；本目录只版本化清单/哈希/规则摘要。换机或重建离线库时用本脚本
按 SHA-256 还原，避免每次手工重找来源。

子命令：
  check                       校验本地文件是否齐全且哈希一致（不写盘）
  from-dir <源目录>            从另一台机器的 standards 目录复制缺失文件并校验
  download [--only NAME]      按已知直链下载（仅 GB/T 7714—2025 有直链；其余打印手动获取指引）

用法：
  python fetch_standards.py check
  python fetch_standards.py from-dir D:/backup/standards
  python fetch_standards.py download
  python fetch_standards.py download --only GBT7714-2025.pdf
  python fetch_standards.py --root <其他 standards 目录> check

stdout（JSON）：
  {"success": true, "root": "...", "files": [{"name","present","sha256_ok","bytes"}],
   "missing": [...], "manual": [{"name","official_url"}],
   "copied": [...], "failed": [...]}

退出码：0=全部就绪；1=有缺失/哈希不符/下载失败；2=参数或输入错误。

依赖：仅标准库（urllib）。官方来源多为落地页，download 对无直链条目只给指引。
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import urllib.request

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                      errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8",
                                      errors="replace")

HERE = os.path.dirname(os.path.abspath(__file__))

# 清单：name / 标准 / 版本状态 / 官方入口 / 直链（None=手动获取）/ sha256 / 备注
MANIFEST = [
    {
        "name": "GBT15834-2011.pdf",
        "standard": "GB/T 15834—2011《标点符号用法》",
        "status": "现行",
        "official_url": ("https://openstd.samr.gov.cn/bzgk/std/newGbInfo?"
                         "hcno=22EA6D162E4110E752259661E1A0D0A8"),
        "direct_url": None,
        "sha256": "52c11ad7b4553c76e716f2e17d1aed363c6a899288e381264ac9bb404cc6389b",
        "note": "扫描版，无文本层",
    },
    {
        "name": "GBT15835-2011.html",
        "standard": "GB/T 15835—2011《出版物上数字用法》",
        "status": "现行（2025-09-05 复审继续有效）",
        "official_url": ("https://openstd.samr.gov.cn/bzgk/std/newGbInfo?"
                         "hcno=F5DAC3377DA99C8D78AE66735B6359C7"),
        "direct_url": None,
        "sha256": "5458adc19c087ee280cb8a32d646b7d1426f4e278767dfb07bac8108038e871b",
        "note": "HTML 全文，可直接检索",
    },
    {
        "name": "CYT154-2017.pdf",
        "standard": "CY/T 154—2017《中文出版物夹用英文的编辑规范》",
        "status": "现行",
        "official_url": ("https://www.nppa.gov.cn/xxgk/fdzdgknr/hybz/202210/"
                         "t20221004_445147.html"),
        "direct_url": None,
        "sha256": "216d1fe705d7837267458ae1b1d60f81b75638ec66342dc76e143df3af43eccf",
        "note": "扫描版，无文本层",
    },
    {
        "name": "GBT7714-2025.pdf",
        "standard": "GB/T 7714—2025《信息与文献 参考文献著录规则》",
        "status": "2025-12-02 发布，2026-07-01 实施，代替 2015 版",
        "official_url": ("https://yjsy.hunau.edu.cn/xwgz/xgxz_1462/202603/"
                         "P020260325593367788140.pdf"),
        "direct_url": ("https://yjsy.hunau.edu.cn/xwgz/xgxz_1462/202603/"
                       "P020260325593367788140.pdf"),
        "sha256": "c7278dea00823d4924d895da569a7a7083eab522bc72909f40c1cc6e8270a4b0",
        "note": "高校镜像扫描版；引用示例以附录 B 为准",
    },
    {
        "name": "GB3100-1993.pdf",
        "standard": "GB 3100—1993《国际单位制及其应用》",
        "status": "现行",
        "official_url": ("https://openstd.samr.gov.cn/bzgk/std/newGbInfo?"
                         "hcno=ADAA308A0BE559EC29E773B71591F463"),
        "direct_url": None,
        "sha256": "c300b855fc6da45f95359ef5d216aa13f1900c2531c6eaff0a6457bc2cae03a1",
        "note": "10 页",
    },
]

BY_NAME = {m["name"]: m for m in MANIFEST}


def fail(msg, code=2):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inspect(root):
    """返回 (files 列表, 是否全部就绪)。"""
    files = []
    all_ok = True
    for m in MANIFEST:
        path = os.path.join(root, m["name"])
        present = os.path.isfile(path)
        sha_ok = present and sha256_file(path) == m["sha256"]
        size = os.path.getsize(path) if present else 0
        files.append({"name": m["name"], "present": present,
                      "sha256_ok": sha_ok, "bytes": size})
        if not (present and sha_ok):
            all_ok = False
    return files, all_ok


def atomic_copy(src, dst_dir, name):
    """同盘原子落盘：临时文件写在目标目录，再 os.replace（Windows 跨盘会失败）。"""
    fd, tmp = tempfile.mkstemp(prefix=".fetch_", dir=dst_dir)
    os.close(fd)
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, os.path.join(dst_dir, name))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def atomic_download(url, dst_dir, name, timeout=90):
    fd, tmp = tempfile.mkstemp(prefix=".fetch_", dir=dst_dir)
    os.close(fd)
    try:
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (fetch_standards.py)"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            with open(tmp, "wb") as f:
                shutil.copyfileobj(resp, f)
        os.replace(tmp, os.path.join(dst_dir, name))
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def cmd_check(root):
    files, ok = inspect(root)
    result = {
        "success": ok,
        "root": os.path.abspath(root).replace("\\", "/"),
        "files": files,
        "missing": [f["name"] for f in files if not f["present"]],
        "mismatch": [f["name"] for f in files
                     if f["present"] and not f["sha256_ok"]],
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not ok:
        print("提示：缺失或哈希不符可用 `from-dir <源目录>` 或 `download` 还原",
              file=sys.stderr)
        sys.exit(1)


def cmd_from_dir(root, src_dir):
    if not os.path.isdir(src_dir):
        fail("源目录不存在: %s" % src_dir)
    copied, failed = [], []
    for m in MANIFEST:
        dst = os.path.join(root, m["name"])
        if os.path.isfile(dst) and sha256_file(dst) == m["sha256"]:
            continue
        src = os.path.join(src_dir, m["name"])
        if not os.path.isfile(src):
            failed.append({"name": m["name"], "reason": "源目录缺文件"})
            continue
        src_sha = sha256_file(src)
        if src_sha != m["sha256"]:
            failed.append({"name": m["name"],
                           "reason": "源文件哈希不符（%s）" % src_sha[:12]})
            continue
        atomic_copy(src, root, m["name"])
        copied.append(m["name"])
    files, ok = inspect(root)
    result = {
        "success": ok,
        "root": os.path.abspath(root).replace("\\", "/"),
        "copied": copied,
        "failed": failed,
        "files": files,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if not ok:
        sys.exit(1)


def cmd_download(root, only=None):
    if only and only not in BY_NAME:
        fail("未知文件：%s（可选：%s）" % (only, ", ".join(BY_NAME)))
    targets = [BY_NAME[only]] if only else MANIFEST
    downloaded, failed, manual = [], [], []
    for m in targets:
        dst = os.path.join(root, m["name"])
        if os.path.isfile(dst) and sha256_file(dst) == m["sha256"]:
            continue
        if not m["direct_url"]:
            manual.append({"name": m["name"],
                           "official_url": m["official_url"],
                           "note": m["note"]})
            continue
        try:
            atomic_download(m["direct_url"], root, m["name"])
        except Exception as e:  # 网络/HTTP/超时：报告失败，不中断其余条目
            failed.append({"name": m["name"], "reason": str(e)})
            continue
        if sha256_file(dst) != m["sha256"]:
            failed.append({"name": m["name"],
                           "reason": "下载文件哈希不符（来源可能换版）"})
            os.remove(dst)
        else:
            downloaded.append(m["name"])
    files, ok = inspect(root)
    result = {
        "success": ok,
        "root": os.path.abspath(root).replace("\\", "/"),
        "downloaded": downloaded,
        "failed": failed,
        "manual": manual,
        "files": files,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if manual:
        print("以下文件无直链，请按官方入口手动获取后放入本目录：", file=sys.stderr)
        for m in manual:
            print("  - %s  ← %s" % (m["name"], m["official_url"]), file=sys.stderr)
    if not ok:
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(
        description="paper-review 规范原文还原（哈希校验；原文不入 git）")
    parser.add_argument("--root", metavar="DIR", default=HERE,
                        help="standards 目录（默认脚本所在目录）")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="校验本地文件齐全且哈希一致")
    p_dir = sub.add_parser("from-dir", help="从其他目录复制缺失文件并校验")
    p_dir.add_argument("src_dir", metavar="源目录")
    p_dl = sub.add_parser("download", help="按已知直链下载；无直链条目给手动指引")
    p_dl.add_argument("--only", metavar="NAME", default=None,
                      help="只处理指定文件（如 GBT7714-2025.pdf）")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        fail("standards 目录不存在: %s" % root)

    if args.cmd == "check":
        cmd_check(root)
    elif args.cmd == "from-dir":
        cmd_from_dir(root, args.src_dir)
    elif args.cmd == "download":
        cmd_download(root, args.only)


if __name__ == "__main__":
    main()