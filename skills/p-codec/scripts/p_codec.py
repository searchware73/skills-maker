#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
p_codec — 8 位编号 + 3 位字母的 p 编码工具。

p = 0..17575（整数）。编码 = 8 位编号 + 3 位大写字母，共 11 位。
算法：16 位 Feistel（10 轮，HMAC-SHA256）+ cycle-walking，
      在 0..17575 上构造带密钥的双射，再转成 3 位 26 进制字母。

五种模式：
  encode  单条正向
  decode  单条反向
  encode --input ...  批量正向
  decode --input ...  批量反向
  rekey   换密码

所有模式都执行强制自校验；失败不生成最终文件。
临时文件在成功/失败后都会删除。
"""

import argparse
import csv
import getpass
import hashlib
import hmac
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

VERSION = "1.1"
N = 26 ** 3          # 17576
ROUNDS = 10
ALPHABET = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
ID_RE = re.compile(r"^\d{8}$")
CODE_RE = re.compile(r"^\d{8}[A-Z]{3}$")
LETTERS_RE = re.compile(r"^[A-Z]{3}$")
ENV_MASTER = "P_CODEC_MASTER"


# --------------------------------------------------------------------------- #
# 核心算法
# --------------------------------------------------------------------------- #

def key_bytes(master: str, ident: str) -> bytes:
    """主密码为空时退化为只用编号。"""
    s = (master + "\x1f" + ident) if master else ident
    return s.encode("utf-8")


def _f(key: bytes, rnd: int, half: int) -> int:
    return hmac.new(key, bytes([rnd]) + bytes([half]), hashlib.sha256).digest()[0]


def _enc_block(x: int, key: bytes) -> int:
    left, right = x >> 8, x & 0xFF
    for i in range(ROUNDS):
        left, right = right, left ^ _f(key, i, right)
    return (left << 8) | right


def _dec_block(x: int, key: bytes) -> int:
    left, right = x >> 8, x & 0xFF
    for i in reversed(range(ROUNDS)):
        left, right = right ^ _f(key, i, left), left
    return (left << 8) | right


def _enc_int(p: int, key: bytes) -> int:
    x = p
    while True:
        x = _enc_block(x, key)
        if x < N:
            return x


def _dec_int(c: int, key: bytes) -> int:
    x = c
    while True:
        x = _dec_block(x, key)
        if x < N:
            return x


def to_letters(v: int) -> str:
    if not 0 <= v < N:
        raise ValueError("内部值越界")
    return chr(65 + v // 676) + chr(65 + (v // 26) % 26) + chr(65 + v % 26)


def from_letters(s: str) -> int:
    if not LETTERS_RE.fullmatch(s or ""):
        raise ValueError("后缀必须是 3 位大写字母 A-Z")
    return (ord(s[0]) - 65) * 676 + (ord(s[1]) - 65) * 26 + (ord(s[2]) - 65)


def validate_ident(ident: str) -> None:
    if not ID_RE.fullmatch(ident or ""):
        raise ValueError("编号必须是 8 位数字")


def validate_p(p) -> None:
    if isinstance(p, bool) or not isinstance(p, int):
        raise ValueError("p 必须是整数")
    if not 0 <= p < N:
        raise ValueError("p 必须在 0..%d 之间" % (N - 1))


def encode_suffix(p: int, ident: str, master: str = "") -> str:
    validate_ident(ident)
    validate_p(p)
    return to_letters(_enc_int(p, key_bytes(master, ident)))


def decode_suffix(suffix: str, ident: str, master: str = "") -> int:
    validate_ident(ident)
    return _dec_int(from_letters(suffix), key_bytes(master, ident))


def encode_code(ident: str, p: int, master: str = "") -> str:
    return ident + encode_suffix(p, ident, master)


def decode_code(code: str, master: str = "") -> int:
    code = (code or "").strip().upper()
    if not CODE_RE.fullmatch(code):
        raise ValueError("编码必须是 8 位数字 + 3 位大写字母")
    return decode_suffix(code[8:], code[:8], master)


# --------------------------------------------------------------------------- #
# 密码输入
# --------------------------------------------------------------------------- #

def _gui_prompt(prompt: str, confirm: bool = False, show: bool = False):
    try:
        import tkinter as tk
        from tkinter import messagebox
    except Exception as exc:
        raise SystemExit("无法加载密码对话框：%s" % exc)
    root = tk.Tk()
    root.withdraw()
    if confirm:
        val = messagebox.askyesno("p_codec", prompt, parent=root)
        root.destroy()
        return val

    top = tk.Toplevel(root)
    top.title("p_codec")
    top.resizable(False, False)
    tk.Label(top, text=prompt, anchor="w").pack(fill="x", padx=12, pady=(12, 4))

    var = tk.StringVar()
    entry = tk.Entry(top, textvariable=var, show="" if show else "*", width=36)
    entry.pack(fill="x", padx=12)

    count = tk.StringVar(value="已输入 0 个字符")
    tk.Label(top, textvariable=count, anchor="w").pack(fill="x", padx=12, pady=(4, 0))

    def upd(*_):
        count.set("已输入 %d 个字符" % len(var.get()))
    var.trace_add("write", upd)

    vis = tk.BooleanVar(value=show)

    def toggle():
        entry.config(show="" if vis.get() else "*")
    tk.Checkbutton(top, text="显示密码", variable=vis, command=toggle).pack(anchor="w", padx=12, pady=4)

    result = {"v": None}

    def ok():
        result["v"] = var.get()
        top.destroy()

    def cancel():
        result["v"] = None
        top.destroy()

    btns = tk.Frame(top)
    btns.pack(fill="x", padx=12, pady=(4, 12))
    tk.Button(btns, text="确定", width=10, command=ok).pack(side="right")
    tk.Button(btns, text="取消", width=10, command=cancel).pack(side="right", padx=(0, 8))

    entry.bind("<Return>", lambda _e: ok())
    top.bind("<Escape>", lambda _e: cancel())
    top.protocol("WM_DELETE_WINDOW", cancel)
    entry.focus_set()
    top.grab_set()
    root.wait_window(top)
    root.destroy()
    if result["v"] is None:
        raise SystemExit("已取消密码输入。")
    return result["v"]


def _masked_loop(label: str, getch, write) -> str:
    """逐字符读取，只显示已输入字符数。"""
    buf = []
    base = label.rstrip("：: ")

    def render():
        line = base + "，已输入 %d 个字符：" % len(buf)
        write("\r" + line + "    ")

    render()
    while True:
        ch = getch()
        if ch in ("\r", "\n"):
            write("\n")
            return "".join(buf)
        if ch in ("\x08", "\x7f"):
            if buf:
                buf.pop()
                render()
            continue
        if ch == "\x03":
            write("\n")
            raise KeyboardInterrupt
        if ch in ("\x00", "\xe0"):
            getch()
            continue
        if ch == "\x1b":
            continue
        buf.append(ch)
        render()


def _terminal_prompt(label: str, show: bool = False) -> str:
    if show:
        return input(label)
    if not sys.stdin.isatty():
        return getpass.getpass(label)
    if os.name == "nt":
        import msvcrt
        return _masked_loop(label, msvcrt.getwch, sys.stdout.write)
    import termios
    import tty
    fd = sys.stdin.fileno()
    old = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd)
        return _masked_loop(label, lambda: sys.stdin.read(1), sys.stdout.write)
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old)


def prompt_master(label: str, gui: bool, show: bool = False) -> str:
    if gui:
        return _gui_prompt(label, show=show)
    return _terminal_prompt(label, show=show)


def confirm_yes(prompt: str, gui: bool) -> bool:
    if gui:
        return bool(_gui_prompt(prompt, confirm=True))
    ans = input(prompt + " [y/N] ").strip().lower()
    return ans in ("y", "yes", "是")


def get_master(args) -> str:
    if args.master_env:
        val = os.environ.get(ENV_MASTER)
        if val is None:
            raise SystemExit("环境变量 %s 未设置" % ENV_MASTER)
        return val
    return prompt_master("主密码（可留空）：", args.master_gui, args.show_master)


def get_masters_rekey(args):
    old = prompt_master("旧主密码（可留空）：", args.master_gui, args.show_master)
    new = prompt_master("新主密码（可留空）：", args.master_gui, args.show_master)
    new2 = prompt_master("再次输入新主密码：", args.master_gui, args.show_master)
    if new != new2:
        raise SystemExit("两次输入的新主密码不一致，已中止。")
    if new == "":
        if not confirm_yes("新主密码为空，将退化为只用 8 位编号，是否继续？", args.master_gui):
            raise SystemExit("已中止。")
    return old, new


# --------------------------------------------------------------------------- #
# 表格工具
# --------------------------------------------------------------------------- #

def _is_csv(path: str) -> bool:
    return Path(path).suffix.lower() == ".csv"


def _col_to_index(spec: str) -> int:
    spec = str(spec).strip().upper()
    if not re.fullmatch(r"[A-Z]{1,3}", spec):
        raise ValueError("列号必须是字母，例如 A、B、AA")
    n = 0
    for ch in spec:
        n = n * 26 + (ord(ch) - 64)
    return n


def _resolve_col(header, spec, default_names, fallback_index):
    if spec:
        s = str(spec).strip()
        if re.fullmatch(r"[A-Za-z]{1,3}", s) and s.upper() == s:
            return _col_to_index(s)
        for i, h in enumerate(header, 1):
            if str(h).strip() == s:
                return i
        raise ValueError("找不到列：%s" % spec)
    for name in default_names:
        for i, h in enumerate(header, 1):
            if str(h).strip() == name:
                return i
    if fallback_index is None:
        raise ValueError("找不到列：%s" % " / ".join(default_names))
    return fallback_index


def _last_used_col(ws) -> int:
    last = 1
    for c in range(1, ws.max_column + 1):
        if ws.cell(row=1, column=c).value not in (None, ""):
            last = c
    return last


def _copy_style(src, dst):
    from copy import copy
    dst._style = copy(src._style)


def _tmp_path(output: str) -> str:
    p = Path(output)
    return str(p.with_name(".%s.tmp-%d%s" % (p.stem, os.getpid(), p.suffix)))


def _replace(tmp: str, output: str) -> None:
    os.replace(tmp, output)


def _cleanup(tmp: str) -> None:
    try:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)
    except OSError:
        pass


def _default_output(inp: str, suffix: str) -> str:
    p = Path(inp)
    return str(p.with_name(p.stem + suffix + p.suffix))


def _sanitize_error(exc: Exception) -> str:
    msg = str(exc)
    # 不输出编码、p 或密码；只保留可控的短原因
    if "编号" in msg or "p " in msg or "编码" in msg or "后缀" in msg or "列" in msg:
        return msg
    return "数据或密码不匹配，或输入格式不正确"


# --------------------------------------------------------------------------- #
# 批量正向
# --------------------------------------------------------------------------- #

def batch_encode(args, master: str) -> int:
    inp = args.input
    outp = args.output or _default_output(inp, "_编码")
    if os.path.abspath(inp) == os.path.abspath(outp):
        raise SystemExit("输出文件不能与输入文件相同。")
    errors = []
    expected = []
    tmp = _tmp_path(outp)
    try:
        if _is_csv(inp):
            with open(inp, "r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            if not rows:
                raise SystemExit("输入 CSV 为空。")
            header = rows[0]
            id_col = _resolve_col(header, args.id_col, ["编号"], 1)
            p_col = _resolve_col(header, args.p_col, ["p", "P"], None)
            out_rows = [header + ["编码"]]
            for i, row in enumerate(rows[1:], 2):
                ident = row[id_col - 1].strip() if id_col - 1 < len(row) else ""
                ptext = row[p_col - 1].strip() if p_col - 1 < len(row) else ""
                if not ident and not ptext:
                    out_rows.append(row + [""])
                    continue
                try:
                    validate_ident(ident)
                    p = int(ptext)
                    code = encode_code(ident, p, master)
                    if decode_code(code, master) != p:
                        raise ValueError("自校验失败")
                    out_rows.append(row + [code])
                    expected.append((i, ident, p, code))
                except Exception as exc:
                    errors.append((None, i, _sanitize_error(exc)))
                    out_rows.append(row + [""])
            with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerows(out_rows)
            verify_encode_csv(tmp, expected, master)
        else:
            import openpyxl
            shutil.copyfile(inp, tmp)
            wb = openpyxl.load_workbook(tmp)
            ws = wb[args.sheet] if args.sheet else wb.worksheets[0]
            header = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
            id_col = _resolve_col(header, args.id_col, ["编号"], 1)
            p_col = _resolve_col(header, args.p_col, ["p", "P"], None)
            out_col = _last_used_col(ws) + 1
            hcell = ws.cell(row=1, column=out_col, value="编码")
            if out_col > 1:
                _copy_style(ws.cell(row=1, column=out_col - 1), hcell)
            for r in range(2, ws.max_row + 1):
                ident = ws.cell(row=r, column=id_col).value
                pval = ws.cell(row=r, column=p_col).value
                ident = "" if ident is None else str(ident).strip()
                if not ident and (pval is None or str(pval).strip() == ""):
                    continue
                cell = ws.cell(row=r, column=out_col)
                _copy_style(ws.cell(row=r, column=p_col), cell)
                cell.number_format = "@"
                try:
                    validate_ident(ident)
                    if isinstance(pval, bool) or pval is None:
                        raise ValueError("p 为空")
                    p = int(pval)
                    code = encode_code(ident, p, master)
                    if decode_code(code, master) != p:
                        raise ValueError("自校验失败")
                    cell.value = code
                    expected.append((ws.title, r, ident, p, code))
                except Exception as exc:
                    errors.append((ws.title, r, _sanitize_error(exc)))
            ws.column_dimensions[openpyxl.utils.get_column_letter(out_col)].width = 15
            wb.save(tmp)
            wb.close()
            verify_encode_xlsx(tmp, expected, master, args.sheet)
        if errors:
            _print_errors(errors)
            _cleanup(tmp)
            return 2
        _replace(tmp, outp)
        print("已生成：%s" % outp)
        print("自校验通过：%d 行" % len(expected))
        return 0
    except SystemExit:
        _cleanup(tmp); raise
    except Exception as exc:
        _cleanup(tmp)
        print("失败：%s" % _sanitize_error(exc), file=sys.stderr)
        return 3


def verify_encode_xlsx(path, expected, master, sheet=None):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    wb.close()
    if not rows:
        raise RuntimeError("输出为空")
    header = rows[0]
    out_col = None
    for i, h in enumerate(header):
        if str(h).strip() == "编码":
            out_col = i
            break
    if out_col is None:
        raise RuntimeError("输出缺少编码列")
    # row number -> code
    seen = 0
    for sh, row_no, ident, p, code in expected:
        got = rows[row_no - 1][out_col] if row_no - 1 < len(rows) else None
        if got != code:
            raise RuntimeError("批量编码回读不一致（第 %d 行）" % row_no)
        if decode_code(str(got), master) != p:
            raise RuntimeError("批量编码自校验失败（第 %d 行）" % row_no)
        seen += 1
    if seen != len(expected):
        raise RuntimeError("校验行数不一致")


def verify_encode_csv(path, expected, master):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    header = rows[0]
    out_col = header.index("编码")
    for row_no, ident, p, code in expected:
        got = rows[row_no - 1][out_col]
        if got != code or decode_code(got, master) != p:
            raise RuntimeError("批量编码自校验失败（第 %d 行）" % row_no)


# --------------------------------------------------------------------------- #
# 批量反向
# --------------------------------------------------------------------------- #

def batch_decode(args, master: str) -> int:
    inp = args.input
    outp = args.output or _default_output(inp, "_p")
    if os.path.abspath(inp) == os.path.abspath(outp):
        raise SystemExit("输出文件不能与输入文件相同。")
    errors = []
    expected = []
    tmp = _tmp_path(outp)
    try:
        if _is_csv(inp):
            with open(inp, "r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            if not rows:
                raise SystemExit("输入 CSV 为空。")
            header = rows[0]
            code_col = _resolve_col(header, args.code_col, ["编码"], 2)
            out_rows = [header + ["p"]]
            for i, row in enumerate(rows[1:], 2):
                raw = row[code_col - 1].strip() if code_col - 1 < len(row) else ""
                if not raw:
                    out_rows.append(row + [""])
                    continue
                try:
                    p = _decode_multiline(raw, master)
                    out_rows.append(row + [str(p)])
                    expected.append((i, p, raw))
                except Exception as exc:
                    errors.append((None, i, _sanitize_error(exc)))
                    out_rows.append(row + [""])
            with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerows(out_rows)
            verify_decode_csv(tmp, expected, master)
        else:
            import openpyxl
            shutil.copyfile(inp, tmp)
            wb = openpyxl.load_workbook(tmp)
            sheets = [wb[args.sheet]] if args.sheet else wb.worksheets
            for ws in sheets:
                header = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
                code_col = _resolve_col(header, args.code_col, ["编码"], 2)
                out_col = _last_used_col(ws) + 1
                hcell = ws.cell(row=1, column=out_col, value="p")
                if out_col > 1:
                    _copy_style(ws.cell(row=1, column=out_col - 1), hcell)
                for r in range(2, ws.max_row + 1):
                    raw = ws.cell(row=r, column=code_col).value
                    if raw is None or str(raw).strip() == "":
                        continue
                    cell = ws.cell(row=r, column=out_col)
                    _copy_style(ws.cell(row=r, column=code_col), cell)
                    cell.number_format = "0"
                    try:
                        p = _decode_multiline(str(raw), master)
                        cell.value = p
                        expected.append((ws.title, r, p, str(raw)))
                    except Exception as exc:
                        errors.append((ws.title, r, _sanitize_error(exc)))
                ws.column_dimensions[openpyxl.utils.get_column_letter(out_col)].width = 10
            wb.save(tmp)
            wb.close()
            verify_decode_xlsx(tmp, expected, master, args.sheet)
        if errors:
            _print_errors(errors)
            _cleanup(tmp)
            return 2
        _replace(tmp, outp)
        print("已生成：%s" % outp)
        print("自校验通过：%d 行" % len(expected))
        return 0
    except SystemExit:
        _cleanup(tmp); raise
    except Exception as exc:
        _cleanup(tmp)
        print("失败：%s" % _sanitize_error(exc), file=sys.stderr)
        return 3


def _decode_multiline(raw: str, master: str) -> int:
    parts = [x.strip() for x in raw.replace("\r", "").split("\n") if x.strip()]
    if not parts:
        raise ValueError("空编码")
    vals = [decode_code(x, master) for x in parts]
    if len(set(vals)) != 1:
        raise ValueError("同一单元格内多个编码解出的 p 不一致")
    return vals[0]


def verify_decode_xlsx(path, expected, master, sheet=None):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheets = [wb[sheet]] if sheet else wb.worksheets
    # map (sheet,row)->p
    vals = {}
    for ws in sheets:
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            continue
        header = rows[0]
        pcol = None
        for i, h in enumerate(header):
            if str(h).strip() == "p":
                pcol = i
                break
        if pcol is None:
            raise RuntimeError("输出缺少 p 列")
        for r in range(2, len(rows) + 1):
            vals[(ws.title, r)] = rows[r - 1][pcol]
    wb.close()
    for sh, r, p, raw in expected:
        got = vals.get((sh, r))
        if got != p:
            raise RuntimeError("批量解码回读不一致（第 %d 行）" % r)
        # 反向：用 p 重新编码，必须等于原编码之一
        parts = [x.strip() for x in raw.replace("\r", "").split("\n") if x.strip()]
        for c in parts:
            if encode_code(c[:8], p, master) != c:
                raise RuntimeError("批量解码自校验失败（第 %d 行）" % r)


def verify_decode_csv(path, expected, master):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    pcol = rows[0].index("p")
    for r, p, raw in expected:
        got = rows[r - 1][pcol]
        if str(got) != str(p):
            raise RuntimeError("批量解码自校验失败（第 %d 行）" % r)
        for c in [x.strip() for x in raw.split("\n") if x.strip()]:
            if encode_code(c[:8], p, master) != c:
                raise RuntimeError("批量解码自校验失败（第 %d 行）" % r)


# --------------------------------------------------------------------------- #
# 换密码
# --------------------------------------------------------------------------- #

def batch_rekey(args, old_master: str, new_master: str) -> int:
    inp = args.input
    outp = args.output or _default_output(inp, "_新密码")
    if os.path.abspath(inp) == os.path.abspath(outp):
        raise SystemExit("输出文件不能与输入文件相同。")
    errors = []
    expected = []
    tmp = _tmp_path(outp)
    try:
        if _is_csv(inp):
            with open(inp, "r", encoding="utf-8-sig", newline="") as f:
                rows = list(csv.reader(f))
            header = rows[0]
            code_col = _resolve_col(header, args.code_col, ["编码"], 2)
            for i, row in enumerate(rows[1:], 2):
                raw = row[code_col - 1].strip() if code_col - 1 < len(row) else ""
                if not raw:
                    continue
                try:
                    new_raw, ps = _rekey_cell(raw, old_master, new_master)
                    row[code_col - 1] = new_raw
                    expected.append((i, ps, new_raw))
                except Exception as exc:
                    errors.append((None, i, _sanitize_error(exc)))
            if errors:
                _print_errors(errors); return 2
            with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
                csv.writer(f).writerows(rows)
            verify_rekey_csv(tmp, expected, new_master)
        else:
            import openpyxl
            shutil.copyfile(inp, tmp)
            wb = openpyxl.load_workbook(tmp)
            sheets = [wb[args.sheet]] if args.sheet else wb.worksheets
            for ws in sheets:
                header = [ws.cell(row=1, column=c).value for c in range(1, ws.max_column + 1)]
                code_col = _resolve_col(header, args.code_col, ["编码"], 2)
                for r in range(2, ws.max_row + 1):
                    cell = ws.cell(row=r, column=code_col)
                    raw = cell.value
                    if raw is None or str(raw).strip() == "":
                        continue
                    try:
                        new_raw, ps = _rekey_cell(str(raw), old_master, new_master)
                        cell.value = new_raw
                        cell.number_format = "@"
                        expected.append((ws.title, r, ps, new_raw))
                    except Exception as exc:
                        errors.append((ws.title, r, _sanitize_error(exc)))
            if errors:
                _print_errors(errors); _cleanup(tmp); return 2
            wb.save(tmp)
            wb.close()
            verify_rekey_xlsx(tmp, expected, new_master, args.sheet)
        _replace(tmp, outp)
        print("已生成：%s" % outp)
        print("换密码自校验通过：%d 行" % len(expected))
        return 0
    except SystemExit:
        _cleanup(tmp); raise
    except Exception as exc:
        _cleanup(tmp)
        print("失败：%s" % _sanitize_error(exc), file=sys.stderr)
        return 3


def _rekey_cell(raw: str, old_master: str, new_master: str):
    parts = [x.strip() for x in raw.replace("\r", "").split("\n") if x.strip()]
    if not parts:
        raise ValueError("空编码")
    new_parts = []
    ps = []
    for c in parts:
        p = decode_code(c, old_master)
        nc = encode_code(c[:8], p, new_master)
        if decode_code(nc, new_master) != p:
            raise ValueError("换码自校验失败")
        new_parts.append(nc); ps.append(p)
    if len(set(ps)) != 1:
        raise ValueError("同一单元格内多个编码解出的 p 不一致")
    return "\n".join(new_parts), ps[0]


def verify_rekey_xlsx(path, expected, new_master, sheet=None):
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    sheets = [wb[sheet]] if sheet else wb.worksheets
    vals = {}
    for ws in sheets:
        rows = list(ws.iter_rows(values_only=True))
        header = rows[0] if rows else []
        ccol = None
        for i, h in enumerate(header):
            if str(h).strip() == "编码":
                ccol = i
                break
        if ccol is None:
            raise RuntimeError("输出缺少编码列")
        for r in range(2, len(rows) + 1):
            vals[(ws.title, r)] = rows[r - 1][ccol]
    wb.close()
    for sh, r, p, new_raw in expected:
        got = vals.get((sh, r))
        if got != new_raw:
            raise RuntimeError("换密码回读不一致（第 %d 行）" % r)
        for c in str(got).split("\n"):
            if decode_code(c.strip(), new_master) != p:
                raise RuntimeError("换密码自校验失败（第 %d 行）" % r)


def verify_rekey_csv(path, expected, new_master):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    header = rows[0]
    ccol = header.index("编码")
    for r, p, new_raw in expected:
        got = rows[r - 1][ccol]
        if got != new_raw:
            raise RuntimeError("换密码自校验失败（第 %d 行）" % r)
        for c in got.split("\n"):
            if decode_code(c.strip(), new_master) != p:
                raise RuntimeError("换密码自校验失败（第 %d 行）" % r)


# --------------------------------------------------------------------------- #
# 错误输出（不含编码、p、密码）
# --------------------------------------------------------------------------- #

def _print_errors(errors) -> None:
    print("有 %d 行未通过，未生成最终文件：" % len(errors), file=sys.stderr)
    for sh, row, reason in errors[:50]:
        where = ("%s R%d" % (sh, row)) if sh else ("第 %d 行" % row)
        print("  %s：%s" % (where, reason), file=sys.stderr)
    if len(errors) > 50:
        print("  ……其余 %d 行略" % (len(errors) - 50), file=sys.stderr)


# --------------------------------------------------------------------------- #
# 自检
# --------------------------------------------------------------------------- #

def selftest() -> int:
    t0 = time.time()
    test_id = "07010148"
    test_master = "TEST_ONLY_DO_NOT_USE"
    print("p_codec %s selftest" % VERSION)
    print("N =", N, "rounds =", ROUNDS)
    key = key_bytes(test_master, test_id)
    for x in range(65536):
        if _dec_block(_enc_block(x, key), key) != x:
            print("FAIL block roundtrip"); return 1
    print("PASS block roundtrip 0..65535")
    seen = set()
    for p in range(N):
        y = _enc_int(p, key)
        if y in seen or _dec_int(y, key) != p:
            print("FAIL domain"); return 1
        seen.add(y)
    print("PASS domain bijection / roundtrip 0..%d" % (N - 1))
    for p in [0, 1, 2, 10, 50, 177, 800, 1400, N - 1]:
        c = encode_code(test_id, p, test_master)
        if decode_code(c, test_master) != p:
            print("FAIL code roundtrip"); return 1
    print("PASS code roundtrip samples")
    c_empty = encode_code(test_id, 177, "")
    if decode_code(c_empty, "") != 177:
        print("FAIL empty master"); return 1
    if c_empty == encode_code(test_id, 177, test_master):
        print("FAIL empty master not distinct"); return 1
    # rekey
    old = "OLD_TEST"
    new = "NEW_TEST"
    c1 = encode_code(test_id, 177, old)
    p = decode_code(c1, old)
    c2 = encode_code(test_id, p, new)
    if decode_code(c2, new) != p or c2 == c1:
        print("FAIL rekey"); return 1
    print("PASS empty master / rekey")
    print("TEST_ID =", test_id)
    print("TEST_MASTER =", test_master)
    for p in [0, 1, 10, 50, 177, 800, 1400, N - 1]:
        print("p=%-5d -> %s" % (p, encode_code(test_id, p, test_master)))
    print("selftest PASS in %.3fs" % (time.time() - t0))
    return 0


# --------------------------------------------------------------------------- #
# 命令行
# --------------------------------------------------------------------------- #

EXAMPLES = """示例：
  快捷正向：
    p_codec.py 07010148 177
    p_codec.py 07010148 177 --master-gui

  快捷反向：
    p_codec.py 07010148YTO
    p_codec.py 07010148YTO --master-gui

  完整正向：
    p_codec.py --mode encode --id 07010148 --p 177

  批量正向：
    p_codec.py --mode encode --input 新标本.xlsx --output 新标本_编码.xlsx

  批量反向：
    p_codec.py --mode decode --input 台账.xlsx --output 台账_p.xlsx

  换密码：
    p_codec.py --mode rekey --input 台账.xlsx --output 台账_新密码.xlsx --code-col 编码

  自检：
    p_codec.py --selftest

说明：
  p = 整数，范围 0..17575。
  主密码不设长度限制，可留空；留空时只用 8 位编号。
  所有模式执行强制自校验；失败不生成最终文件。
"""


def build_parser():
    ap = argparse.ArgumentParser(
        description="8 位编号 + 3 位字母的 p 编码工具（p = 整数，0..17575）",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        usage="%(prog)s [8位编号 p | 11位编码] [options]",
    )
    ap.add_argument(
        "shortcut", nargs="*", metavar="ARGS",
        help="快捷模式：8位编号 + p（正向），或 11位编码（反向）")
    g = ap.add_argument_group("完整模式")
    g.add_argument("--mode", choices=["encode", "decode", "rekey"],
                   help="正向 encode、反向 decode、换密码 rekey")
    g.add_argument("--id", help="8 位标本编号")
    g.add_argument("--p", type=int, help="p = 整数，0..17575")
    g.add_argument("--code", help="11 位编码")
    g = ap.add_argument_group("批量模式")
    g.add_argument("--input", help="批量输入 .xlsx 或 .csv")
    g.add_argument("--output", help="批量输出文件；缺省为输入名加 _编码/_p/_新密码")
    g.add_argument("--sheet", help="工作表名（Excel 批量）")
    g.add_argument("--id-col", help="编号列：列字母或表头名，默认 编号")
    g.add_argument("--p-col", help="p 列：列字母或表头名，默认 p / P")
    g.add_argument("--code-col", help="编码列：列字母或表头名，默认 编码")
    g = ap.add_argument_group("密码")
    g.add_argument("--master-gui", action="store_true", help="用密码对话框输入主密码")
    g.add_argument("--show-master", action="store_true",
                   help="输入主密码时显示明文（有肩窥风险）")
    g.add_argument("--master-env", action="store_true",
                   help="从环境变量 P_CODEC_MASTER 读取主密码（自动化）")
    g = ap.add_argument_group("其他")
    g.add_argument("--json", action="store_true", help="单条模式输出 JSON")
    g.add_argument("--selftest", action="store_true", help="运行完整自检")
    g.add_argument("--version", action="store_true", help="显示版本")
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.version:
        print("p_codec %s" % VERSION); return 0
    if args.selftest:
        return selftest()
    if args.shortcut:
        if args.input:
            ap.error("快捷模式不能与 --input 同时使用")
        if args.mode or args.id or args.p is not None or args.code:
            ap.error("快捷模式不能与 --mode/--id/--p/--code 同时使用")
        if len(args.shortcut) == 2:
            ident, ptext = args.shortcut
            try:
                p = int(ptext)
            except ValueError:
                ap.error("第二个参数必须是整数 p（0..17575）")
            args.mode, args.id, args.p = "encode", ident, p
        elif len(args.shortcut) == 1:
            code = args.shortcut[0].strip().upper()
            if not CODE_RE.fullmatch(code):
                ap.error("单参数快捷模式需要 11 位编码；编码请用“8位编号 p”两个参数")
            args.mode, args.code = "decode", code
        else:
            ap.error("快捷模式只接受 1 个（11位编码）或 2 个（8位编号 p）参数")
    if not args.mode:
        ap.error("需要 --mode encode|decode|rekey")

    if args.mode == "rekey":
        if not args.input:
            ap.error("rekey 需要 --input")
        old, new = get_masters_rekey(args)
        return batch_rekey(args, old, new)

    if args.input:
        master = get_master(args)
        if args.mode == "encode":
            return batch_encode(args, master)
        return batch_decode(args, master)

    master = get_master(args)
    if args.mode == "encode":
        if not args.id or args.p is None:
            ap.error("单条正向需要 --id 和 --p")
        try:
            code = encode_code(args.id, args.p, master)
            if decode_code(code, master) != args.p:
                raise ValueError("自校验失败")
        except Exception as exc:
            print("错误：%s" % _sanitize_error(exc), file=sys.stderr); return 1
        if args.json:
            print(json.dumps({"id": args.id, "p": args.p, "code": code}, ensure_ascii=False))
        else:
            print(code)
        return 0
    else:
        if not args.code:
            ap.error("单条反向需要 --code")
        try:
            p = decode_code(args.code, master)
            if encode_code(args.code.strip().upper()[:8], p, master) != args.code.strip().upper():
                raise ValueError("自校验失败")
        except Exception as exc:
            print("错误：%s" % _sanitize_error(exc), file=sys.stderr); return 1
        if args.json:
            print(json.dumps({"code": args.code.strip().upper(), "p": p}, ensure_ascii=False))
        else:
            print(p)
        return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        sys.exit(130)