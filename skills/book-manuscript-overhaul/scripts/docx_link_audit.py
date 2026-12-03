#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""docx_link_audit.py — 链接清单与可达性/内容两层审计（book-manuscript-overhaul）

交接教训（§5.9）：可达 ≠ 内容正确。分两层：
  1. 可达性：2xx=ok；403/超时/连接失败=unverified（**不能判死**）；4xx(非403)=dead。
  2. 内容（--check-content）：抓取前 64 KiB 提取 <title>，列出通用标题/JS 页供人工核。

默认离线：只抽取并清单化 URL（rels 外部关系 + 正文文本），不联网。
用法：
  python docx_link_audit.py --docx book.docx [--online] [--check-content] [--output links.md]

stdout（JSON）：
  {"success": true, "docx": "...", "total": N, "unique": N, "urls": [...],
   "results": [...] | null, "output": ...}
退出码：0=成功；1=文件错误；2=参数错误。
"""
import argparse
import io
import json
import os
import re
import sys
import zipfile
from html import unescape

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                      errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8",
                                      errors="replace")

URL_RE = re.compile(r"https?://[^\s<>\"'\\]+")
TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
GENERIC_TITLES = ("访问出错", "页面不存在", "404", "403", "javascript",
                  "just a moment", "attention required")
# OOXML 命名空间/关系类型 URI 不是内容链接
SCHEMA_HOSTS = ("schemas.openxmlformats.org", "schemas.microsoft.com",
                "purl.org", "www.w3.org", "w3.org")


def is_content_url(url):
    return not any(host in url for host in SCHEMA_HOSTS)


def fail(msg, code=1):
    print("错误：%s" % msg, file=sys.stderr)
    sys.exit(code)


def extract_urls(path):
    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        urls = []
        for name in names:
            if name.endswith(".rels"):
                rels = zf.read(name).decode("utf-8", "ignore")
                for m in re.finditer(r'Target="([^"]+)"', rels):
                    target = unescape(m.group(1))
                    if target.lower().startswith(("http://", "https://")) \
                            and is_content_url(target):
                        urls.append(target)
        for name in names:
            if name.startswith("word/") and name.endswith(".xml"):
                data = zf.read(name).decode("utf-8", "ignore")
                urls += [unescape(u) for u in URL_RE.findall(data)
                         if is_content_url(u)]
    return urls


def check_online(url, check_content=False, timeout=8):
    try:
        import requests
    except ImportError:
        return {"url": url, "status": "unverified",
                "reason": "requests 未安装（pip install requests）"}
    try:
        resp = requests.get(url, timeout=timeout, stream=True,
                            headers={"User-Agent": "Mozilla/5.0 (link-audit)"},
                            allow_redirects=True)
        code = resp.status_code
        if 200 <= code < 300:
            status = "ok"
        elif code in (401, 403, 429):
            status = "unverified"
        elif 400 <= code < 500:
            status = "dead"
        else:
            status = "unverified"
        result = {"url": url, "http": code, "status": status,
                  "final_url": resp.url}
        if check_content and status == "ok":
            chunk = resp.raw.read(65536, decode_content=True)
            html = chunk.decode("utf-8", "ignore") if chunk else ""
            tm = TITLE_RE.search(html)
            title = re.sub(r"\s+", " ", tm.group(1)).strip() if tm else ""
            result["title"] = title[:120]
            if not title or any(g in title.lower() for g in GENERIC_TITLES):
                result["content_flag"] = "generic-title"
        resp.close()
        return result
    except Exception as e:  # 网络异常一律 unverified，不判死
        return {"url": url, "status": "unverified", "reason": str(e)[:120]}


def write_report(path, docx, urls, results):
    lines = ["# 链接审计", "",
             "- 文件：%s" % docx.replace("\\", "/"),
             "- 唯一 URL：%d" % len(urls), ""]
    if results is None:
        lines += ["- 模式：离线清单（未联网）", "", "## URL 清单", ""]
        lines += ["- %s" % u for u in urls]
    else:
        counts = {}
        for r in results:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        lines += ["- 结果：%s" % "、".join("%s×%d" % (k, v)
                                          for k, v in sorted(counts.items())),
                  "", "## 结果清单", "",
                  "| URL | HTTP | 状态 | 标题/原因 |", "|---|---|---|---|"]
        for r in results:
            extra = r.get("title") or r.get("reason") or ""
            lines.append("| %s | %s | %s | %s |" % (
                r["url"], r.get("http", "-"), r["status"],
                extra.replace("|", "\\|")[:80]))
    lines.append("")
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")


def main():
    parser = argparse.ArgumentParser(description="DOCX 链接清单与可达性/内容审计")
    parser.add_argument("--docx", required=True)
    parser.add_argument("--online", action="store_true",
                        help="联网检查可达性（默认离线清单）")
    parser.add_argument("--check-content", action="store_true",
                        help="2xx 链接抓取 <title> 做内容提示（需 --online）")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()

    if not os.path.isfile(args.docx):
        fail("文件不存在: %s" % args.docx, 1)
    try:
        raw = extract_urls(args.docx)
    except (OSError, zipfile.BadZipFile) as e:
        fail("不是有效的 DOCX: %s" % e, 1)
    seen, urls = set(), []
    for u in raw:
        key = u.rstrip("/")
        if key not in seen:
            seen.add(key)
            urls.append(u)
    results = None
    if args.online:
        results = [check_online(u, args.check_content) for u in urls]
    output = None
    if args.output:
        try:
            write_report(args.output, args.docx, urls, results)
            output = args.output.replace("\\", "/")
        except OSError as e:
            fail("报告写入失败: %s" % e, 1)
    print(json.dumps({"success": True,
                      "docx": args.docx.replace("\\", "/"),
                      "total": len(raw), "unique": len(urls),
                      "urls": urls, "results": results,
                      "output": output}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()