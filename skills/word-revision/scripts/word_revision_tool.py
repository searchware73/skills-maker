#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
================================================================================
Word文档逐句修订工具（Track Changes模式）
================================================================================

功能说明:
    本工具用于将Markdown格式的修订内容，逐句对比并应用到原始Word文档中。
    使用Word的Track Changes（修订追踪）功能，在Word中打开后可以直接
    查看修订、接受或拒绝每处修改。

主要特性:
    1. 真正的Word修订模式 - 支持接受/拒绝操作
    2. 字符级别的精确对比 - 准确标记每个修改
    3. 智能段落匹配 - 自动处理段落拆分/合并情况
    4. 待核实内容高亮标注 - 用黄色标记需要核实的部分
    5. 支持交互式和命令行两种使用方式

使用方法:
    方式一（命令行参数）:
        python word_revision_tool.py <原文Word文件> <修订版MD文件> [输出Word文件]

    示例:
        python word_revision_tool.py 原文.docx 修订版.md 逐句修订版.docx
        python word_revision_tool.py 原文.docx 修订版.md  # 使用默认输出文件名

    方式二（交互式）:
        python word_revision_tool.py
        # 按提示依次输入文件路径

输入文件要求:
    - 原文文件: Word文档（.docx格式）
    - 修订文件: Markdown文件（.md格式），包含修订后的内容

输出文件:
    - Word文档（.docx格式），启用修订追踪模式

修订标记说明:
    - 删除线 + 删除内容: 表示被删除的原文内容（红色）
    - 下划线 + 插入内容: 表示新增的内容（蓝色）
    - 黄色高亮 + "（待核实）": 表示需要进一步核实的内容

依赖库:
    - python-docx: 用于读写Word文档
    - 内置库: sys, io, os, re, difflib, datetime

安装依赖:
    pip install python-docx

作者: Claude
版本: 2.0
日期: 2026-04-29
"""

import sys
import io
import os
import re
import difflib
from datetime import datetime

# Windows平台编码处理
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

from docx import Document
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# v3.0 legacy P0 补丁：含对象/域/锚点/非文本/既有修订的段落一律跳过（转人工）。
# 新流程请使用 scripts/docx_revise.py（run 级 splice + 对象保护 + dry-run/回滚）。
BAD_TAGS = [
    qn("w:drawing"), qn("w:pict"), qn("w:object"),
    qn("w:footnoteReference"), qn("w:endnoteReference"),
    qn("w:hyperlink"), qn("w:bookmarkStart"), qn("w:bookmarkEnd"),
    qn("w:fldSimple"), qn("w:instrText"), qn("w:fldChar"),
    qn("w:commentReference"), qn("w:commentRangeStart"), qn("w:commentRangeEnd"),
    qn("w:br"), qn("w:tab"), qn("w:sym"), qn("w:sdt"),
    qn("w:ins"), qn("w:del"),
]


def has_objects(paragraph):
    """段落含对象/域/既有修订等 → 不得清空重建。"""
    return any(paragraph._element.findall(".//" + tag) for tag in BAD_TAGS)


def enable_track_revisions(doc):
    """启用文档的修订追踪功能"""
    settings = doc.settings.element
    track_revisions = OxmlElement('w:trackRevisions')
    settings.append(track_revisions)


def create_deletion_element(text, author="Claude", date=None):
    """创建Word删除修订元素（w:del）"""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

    del_element = OxmlElement('w:del')
    del_element.set(qn('w:id'), str(abs(hash(text)) % 1000000))
    del_element.set(qn('w:author'), author)
    del_element.set(qn('w:date'), date)

    r_element = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    r_element.append(rPr)

    del_text = OxmlElement('w:delText')
    del_text.set(qn('xml:space'), 'preserve')
    del_text.text = text

    r_element.append(del_text)
    del_element.append(r_element)

    return del_element


def create_insertion_element(text, author="Claude", date=None):
    """创建Word插入修订元素（w:ins）"""
    if date is None:
        date = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

    ins_element = OxmlElement('w:ins')
    ins_element.set(qn('w:id'), str(abs(hash(text)) % 1000000 + 500000))
    ins_element.set(qn('w:author'), author)
    ins_element.set(qn('w:date'), date)

    r_element = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    r_element.append(rPr)

    t_element = OxmlElement('w:t')
    t_element.set(qn('xml:space'), 'preserve')
    t_element.text = text

    r_element.append(t_element)
    ins_element.append(r_element)

    return ins_element


def create_normal_run(text):
    """创建普通文本运行元素"""
    r_element = OxmlElement('w:r')
    rPr = OxmlElement('w:rPr')
    r_element.append(rPr)

    t_element = OxmlElement('w:t')
    t_element.set(qn('xml:space'), 'preserve')
    t_element.text = text
    r_element.append(t_element)

    return r_element


def apply_revision_to_paragraph(paragraph, old_text, new_text, author="Claude"):
    """对段落应用修订"""
    p_element = paragraph._element

    for child in list(p_element):
        if child.tag != qn('w:pPr'):
            p_element.remove(child)

    if old_text == new_text:
        r_element = create_normal_run(new_text)
        p_element.append(r_element)
        return

    matcher = difflib.SequenceMatcher(None, old_text, new_text)
    date = datetime.now().strftime("%Y-%m-%dT%H:%M:%SZ")

    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            r_element = create_normal_run(old_text[i1:i2])
            p_element.append(r_element)
        elif tag == 'delete':
            del_element = create_deletion_element(old_text[i1:i2], author, date)
            p_element.append(del_element)
        elif tag == 'insert':
            ins_element = create_insertion_element(new_text[j1:j2], author, date)
            p_element.append(ins_element)
        elif tag == 'replace':
            del_element = create_deletion_element(old_text[i1:i2], author, date)
            p_element.append(del_element)
            ins_element = create_insertion_element(new_text[j1:j2], author, date)
            p_element.append(ins_element)


def read_md_content(md_file):
    """读取Markdown文件内容"""
    with open(md_file, 'r', encoding='utf-8') as f:
        content = f.read()
    return content


def extract_paragraphs_from_md(md_content):
    """从Markdown内容中提取正文段落"""
    lines = md_content.split('\n')
    paragraphs = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith('|'):
            continue
        if stripped.startswith('---') or stripped.startswith('==='):
            continue
        if stripped.startswith('{#') or stripped.endswith('}'):
            continue
        if stripped.startswith('>'):
            continue

        if stripped.startswith('#'):
            clean_line = stripped.lstrip('#').strip()
        else:
            clean_line = stripped

        clean_line = re.sub(r'\*\*([^*]+)\*\*', r'\1', clean_line)
        clean_line = re.sub(r'~~([^~]+)~~', r'\1', clean_line)
        clean_line = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', clean_line)

        if clean_line:
            paragraphs.append(clean_line)

    return paragraphs


def find_best_match(old_text, revised_paragraphs, start_idx):
    """
    在修订版段落中找到与原文最佳匹配的段落范围

    策略：
    1. 检测原文中的"一是...二是...三是..."模式，判断需要合并的段落数
    2. 尝试匹配单个段落
    3. 尝试匹配连续多个段落（处理原文一个段落对应修订版多个段落的情况）

    返回: (匹配的修订文本, 消耗的段落数)
    """
    if start_idx >= len(revised_paragraphs):
        return "", 0

    # 检测原文中的要点数量模式
    # 统计"一是"、"二是"、"三是"等出现次数
    point_patterns = ['一是', '二是', '三是', '四是', '五是']
    points_in_old = sum(1 for p in point_patterns if p in old_text)

    # 如果原文包含多个要点，尝试合并对应数量的修订段落
    if points_in_old > 1:
        # 检查修订版中是否也有相同数量的要点段落
        points_found = 0
        for j in range(start_idx, min(start_idx + points_in_old + 2, len(revised_paragraphs))):
            for p in point_patterns:
                if p in revised_paragraphs[j]:
                    points_found += 1
                    break

        # 如果修订版中的要点数量与原文匹配，合并这些段落
        if points_found == points_in_old:
            merged = ''.join(revised_paragraphs[start_idx:start_idx + points_in_old])
            # 验证合并后的文本是否与原文开头相似
            if difflib.SequenceMatcher(None, old_text[:30], merged[:30]).ratio() > 0.5:
                return merged, points_in_old

    # 尝试单个段落匹配
    single_match = revised_paragraphs[start_idx]
    single_score = difflib.SequenceMatcher(None, old_text[:50], single_match[:50]).ratio()

    best_text = single_match
    best_count = 1
    best_score = single_score

    # 尝试合并多个段落匹配
    for count in range(2, min(6, len(revised_paragraphs) - start_idx + 1)):
        merged = ''.join(revised_paragraphs[start_idx:start_idx + count])
        merged_score = difflib.SequenceMatcher(None, old_text[:100], merged[:100]).ratio()

        # 如果合并后相似度明显提高
        if merged_score > best_score + 0.1 or (merged_score > 0.6 and best_score < 0.5):
            best_text = merged
            best_count = count
            best_score = merged_score

    return best_text, best_count


def process_document(original_docx, revised_md, output_docx, author="Claude"):
    """处理文档主函数"""
    print("原始文档: " + original_docx)
    print("修订文档: " + revised_md)
    print("输出文档: " + output_docx)
    print("修订作者: " + author)
    print()

    # 读取原始Word文档
    print("正在读取原始Word文档...")
    doc = Document(original_docx)

    # 启用修订追踪
    print("正在启用修订追踪模式...")
    enable_track_revisions(doc)

    # 读取修订版Markdown
    print("正在读取修订版内容...")
    revised_content = read_md_content(revised_md)
    revised_paragraphs = extract_paragraphs_from_md(revised_content)

    # 获取原文档的非空段落
    original_paragraphs = [p for p in doc.paragraphs if p.text.strip()]

    print("原文档非空段落数: " + str(len(original_paragraphs)))
    print("修订版段落数: " + str(len(revised_paragraphs)))
    print()

    # 处理每个原文段落
    revised_idx = 0
    processed = 0

    for i, para in enumerate(original_paragraphs):
        old_text = para.text.strip()

        if revised_idx >= len(revised_paragraphs):
            print("警告: 修订版内容不足，原文剩余段落无法匹配")
            break

        # 查找最佳匹配的修订内容
        new_text, consumed = find_best_match(old_text, revised_paragraphs, revised_idx)

        if consumed == 0:
            continue

        # v3.0 legacy 补丁（P0）：未改段落绝不触碰；含对象段落跳过转人工
        if old_text == new_text:
            revised_idx += consumed
            continue
        if has_objects(para):
            print("SKIP 含对象/域/既有修订段落（未改写）: " + old_text[:30] + "...")
            revised_idx += consumed
            continue

        print("处理段落 " + str(processed + 1) + ": " + old_text[:30] + "...")

        # 检查是否有"待核实"标记
        has_verify_mark = '（⚠️待核实）' in new_text or '(⚠️待核实)' in new_text

        if has_verify_mark:
            new_text = new_text.replace('（⚠️待核实）', '').replace('(⚠️待核实)', '')

        # 应用修订
        apply_revision_to_paragraph(para, old_text, new_text, author)

        # 添加待核实标记
        if has_verify_mark:
            p_element = para._element
            r_element = OxmlElement('w:r')
            rPr = OxmlElement('w:rPr')
            highlight = OxmlElement('w:highlight')
            highlight.set(qn('w:val'), 'yellow')
            rPr.append(highlight)
            r_element.append(rPr)
            t_element = OxmlElement('w:t')
            t_element.text = '（待核实）'
            r_element.append(t_element)
            p_element.append(r_element)

        revised_idx += consumed
        processed += 1

    print()
    print("共处理 " + str(processed) + " 个段落")

    # 检查是否有未处理的修订段落
    if revised_idx < len(revised_paragraphs):
        print("警告: 修订版有 " + str(len(revised_paragraphs) - revised_idx) + " 个段落未使用")

    # 保存文档
    output_dir = os.path.dirname(output_docx)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir)

    print("正在保存修订后的文档...")
    doc.save(output_docx)
    print("完成！输出文件: " + output_docx)
    print()
    print("提示: 在Word中打开文档后，可通过审阅选项卡查看所有修订，")
    print("      并使用接受或拒绝功能确认每处修改。")


def main():
    """主函数"""
    print("=" * 50)
    print("Word文档逐句修订工具（真正修订模式）v2.0-legacy")
    print("=" * 50)
    print()
    print("提示：本工具为 legacy 入口；含图片/脚注/超链接/书签/域/既有修订的文档请使用")
    print("      scripts/docx_revise.py（run 级 splice + 对象保护 + dry-run/回滚）。")
    print()

    if len(sys.argv) < 3:
        print("使用方法:")
        print("  python word_revision_tool.py <原文Word文件> <修订版MD文件> [输出Word文件]")
        print()
        print("示例:")
        print("  python word_revision_tool.py 原文.docx 修订版.md 逐句修订版.docx")
        print()

        original_docx = input("请输入原始Word文件路径: ").strip()
        if not original_docx:
            print("错误: 必须提供原始Word文件路径")
            return

        revised_md = input("请输入修订版Markdown文件路径: ").strip()
        if not revised_md:
            print("错误: 必须提供修订版Markdown文件路径")
            return

        output_docx = input("请输入输出Word文件路径 (直接回车使用默认): ").strip()
        if not output_docx:
            base_name = os.path.splitext(os.path.basename(original_docx))[0]
            output_dir = os.path.dirname(original_docx) or '.'
            output_docx = os.path.join(output_dir, base_name + "_逐句修订版.docx")
            print("使用默认输出路径: " + output_docx)
    else:
        original_docx = sys.argv[1]
        revised_md = sys.argv[2]
        if len(sys.argv) >= 4:
            output_docx = sys.argv[3]
        else:
            base_name = os.path.splitext(os.path.basename(original_docx))[0]
            output_dir = os.path.dirname(original_docx) or '.'
            output_docx = os.path.join(output_dir, base_name + "_逐句修订版.docx")

    author = sys.argv[4] if len(sys.argv) >= 5 else "Claude"

    if not os.path.exists(original_docx):
        print("错误: 原始文件不存在: " + original_docx)
        return
    if not os.path.exists(revised_md):
        print("错误: 修订文件不存在: " + revised_md)
        return

    print()
    process_document(original_docx, revised_md, output_docx, author)


if __name__ == '__main__':
    main()
