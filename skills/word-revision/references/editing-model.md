# editing-model.md — word-revision 编辑模型（v3.0.0）

## 1. 段落 ID

`<part>:<index>`：

| part | 来源 |
|------|------|
| `document` | `word/document.xml` 全部 `w:p`（含表格单元格、文本框内段落），文档序 0 基 |
| `headerN` / `footerN` | `word/headerN.xml` / `word/footerN.xml` |
| `footnotes` | `word/footnotes.xml` 中非分隔脚注（`w:id ≥ 1`）内的 `w:p` |

`--list-paragraphs` 同时输出 `w14:paraId`（存在时）作稳定辅助键；编辑清单仍以
`paragraph_id` 为准。段落增删会改变序号——**生成清单后到应用前不要改文档结构**。

## 2. 编辑清单 schema

```json
[
  {"paragraph_id": "document:12", "old": "旧句原文。", "new": "新句原文。"}
]
```

- 也接受 `{"edits": [...]}` 包装。
- `old` 必须与清单中 `text` **逐字一致**（可见文本 = 全部 `w:t` 拼接；不修剪空白）。
- 同一次运行内同一段落只放一条编辑（第二次会命中既有修订保护 → manual）。

## 3. 对象保护清单（命中 → manual，跳过不写）

`w:drawing`、`w:pict`、`w:object`、`w:footnoteReference`、`w:endnoteReference`、
`w:hyperlink`、`w:bookmarkStart`、`w:bookmarkEnd`、`w:fldSimple`、`w:instrText`、
`w:fldChar`、`w:commentReference`、`w:commentRangeStart`、`w:commentRangeEnd`、
`w:br`、`w:tab`、`w:sym`、`w:sdt`，以及段落已有的 `w:ins`/`w:del`（既有修订）。
位于内容控件（`w:sdt`）内的段落同样跳过。

## 4. splice 算法

1. 取段落可见文本（全部 `w:t`，`w:delText` 不计）与 `old` 比对，不一致 → ambiguous。
2. 计算公共前缀/后缀（按字符）；仅把中间变更段包成一对 `w:del`/`w:ins`。
3. 前缀/后缀按原 run 切片重建，保留各 run 的 `rPr`；变更段 `rPr` 取变更起点所在 run。
4. 段内除 `pPr` 外的子元素重建（纯文本段落）；对象/域/锚点段落已被保护跳过。
5. 修订 `w:id` 从全文（含 header/footer/footnotes）现有最大值递增，稳定不碰撞。
6. 若 `word/settings.xml` 缺 `w:trackRevisions` 则补上（Word 打开即处于修订状态）。

## 5. 计数门禁

`media / drawing / tables / footnotes / comments / ext_rels` 六项前后必须一致；
写入临时文件后重新读取校验，失败 exit 3 且不替换输出。

## 6. 交付验证（手工，Word）

- `Revisions.Count` 与 `w:ins + w:del` 数量一致；
- `Comments.Count`、表格数、图片数、脚注数不变；
- 抽查一条修订的接受/拒绝；
- 复杂段落（含对象）在 `manual` 清单中，另行用 Word COM 或人工处理。

## 7. 已知限制（v3.0）

- 含对象段落不自动改写（设计如此，安全优先）；
- 批注注入/删除、跨容器（既有 ins/del）段落的最小 diff 在 v3.1；
- 表格/页眉页脚/脚注中的**纯文本**段落可编辑；其中含对象者仍跳过。