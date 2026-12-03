#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""fixtures.py — word-revision 测试夹具（python-docx 程序化生成）

提供：
  build_text_docx(path)    纯文本：标题 + 两段正文
  build_object_docx(path)  含对象：纯文本段 + 图片段 + 表格
  build_field_docx(path)   含域：正文 + fldSimple(REF)
  inject_parts(path, extra) 向 zip 追加部件（footnotes.xml/comments.xml 等）
"""
import base64
import io
import os
import zipfile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

# 1x1 透明 PNG
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQ"
    "DwAEhQGAhKmMIQAAAABJRU5ErkJggg==")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

FOOTNOTES_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:footnotes xmlns:w="%s">'
    '<w:footnote w:id="-1"/><w:footnote w:id="0"/>'
    '<w:footnote w:id="1"><w:p><w:r><w:t>脚注正文。</w:t></w:r></w:p></w:footnote>'
    '</w:footnotes>' % W_NS
)

COMMENTS_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<w:comments xmlns:w="%s">'
    '<w:comment w:id="0" w:author="审阅人"><w:p><w:r><w:t>批注。</w:t></w:r></w:p></w:comment>'
    '</w:comments>' % W_NS
)


def build_text_docx(path):
    doc = Document()
    doc.add_heading("测试文档", level=1)
    doc.add_paragraph("第一段：这是原文句子。")
    doc.add_paragraph("第二段：无需修改。")
    doc.save(path)


def build_object_docx(path):
    doc = Document()
    doc.add_paragraph("纯文本段落：可以修改。")
    p = doc.add_paragraph("图片段落：")
    p.add_run().add_picture(io.BytesIO(PNG_1PX))
    doc.add_paragraph("表格前文字。")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "表头A"
    table.cell(0, 1).text = "表头B"
    doc.save(path)


def build_field_docx(path):
    doc = Document()
    doc.add_paragraph("普通段落：照常可改。")
    p = doc.add_paragraph("参见：")
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), r"REF _Ref1 \h")
    run = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "图1"
    run.append(t)
    fld.append(run)
    p._p.append(fld)
    doc.save(path)


def inject_parts(path, extra):
    """把 extra{部件名: 文本} 追加进 docx（就地重写 zip）。"""
    tmp = path + ".tmp"
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w",
                                                       zipfile.ZIP_DEFLATED) as zout:
        for info in zin.infolist():
            zout.writestr(info, zin.read(info.filename))
        for name, data in extra.items():
            zout.writestr(name, data.encode("utf-8") if isinstance(data, str) else data)
    os.replace(tmp, path)