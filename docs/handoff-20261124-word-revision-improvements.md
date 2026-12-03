# word-revision 技能完善交接（2026-11-24）

> **[决策 2026-12-03]** 已纳入升级计划 V1：word-revision 先纳管进 skills-maker（用户确认自撰、无许可顾虑），
> v3.0.0 落地 P0+P1（新引擎 docx_revise.py），v3.1.0 落地批注模式与跨容器 diff。
> 写回能力唯一底座在 word-revision，其他技能跨技能调用。见 `docs/skill-upgrade-plan-20261203.md`。
>
> **状态**：候选 backlog，未实施（§8 Word 批注部分已于 2026-11-25 在本案例实施并验证）。
> **来源案例**：`paper-reviewer/HM书稿-2026` P0-4 修订模式试点（131 MB DOCX，330 图，274 脚注，2 批注）。
> **结论**：`word-revision` 的 track-changes 思路可用，但当前 `word_revision_tool.py` 对**含图片/脚注/超链接/书签/域**的文档不安全，不能直接全量运行。

---

## 1. 试点结果（安全包装版）

- 4 个纯文本段落、12 处修改（错字/标点/数字/术语/F4 润色）。
- 对象计数：媒体 330→330、drawing 311→311、脚注 274→274、批注 2→2、外部关系 74→74。
- Word `Revisions.Count` 38；`w:ins` 19 / `w:del` 19；作者“整备”。
- 未改段落 3,956 个、含对象段落 0 个，均未触碰。
- 试点报告：`paper-reviewer/HM书稿-2026/整备/reports/P0-4-pilot.md`。

---

## 2. 关键问题（按严重度）

### P0：会破坏文档

1. **清空段落内所有子元素**：`word_revision_tool.py` 的 `apply_revision_to_paragraph` 在比较前就执行
   `for child in list(p_element): if child.tag != qn('w:pPr'): p_element.remove(child)`。
   这会删除段内：图片、脚注/尾注引用、超链接、书签、交叉引用域、`w:fldSimple`、文本框、批注引用。
2. **未改段落也被清空**：`process_document` 对每个非空段落都调用 `apply_revision_to_paragraph`；
   即使 `old_text == new_text`，也会先清空再重建纯文本 run。全量运行会破坏全书对象。
3. **不验证对象计数**：没有应用前后 media/drawing/footnote/rels 对比，丢失不可见。
4. **无 dry-run / 回滚**：无法先看会改哪些段落，失败不能恢复。

### P1：对齐与覆盖

5. **段落对齐靠模糊匹配**：`find_best_match` 用 SequenceMatcher，并按“一是/二是”启发式合并段落；容易错配、合并、漏改。
6. **md 提取包含 HTML/figure 噪声**：`extract_paragraphs_from_md` 不剥离 `<figure>`/`<span>` 等，段落数与 docx 不一致（试点中 3960 vs 3961）。
7. **只处理 `doc.paragraphs`**：表格单元格、页眉页脚、脚注/尾注、文本框、图题中的表格文字不在覆盖范围。
8. **丢失 run 级格式**：`create_normal_run`/`create_insertion_element` 用空 `rPr`，被改段落的字体/加粗/颜色等 run 格式会丢。
9. **书签/交叉引用断裂**：`w:bookmarkStart/End` 被删除，图/表/节交叉引用失效。
10. **脚注引用被删**：含 `w:footnoteReference` 的段落不能直接用。

### P2：工程与可维护性

11. `w:del`/`w:ins` 的 `w:id` 用 `hash(text)`，可能碰撞；应为稳定递增 ID。
12. 默认作者写死为 `Claude`；应支持 `--author`，并最终清理作者元数据。
13. 不处理已有修订/批注；重复运行可能叠加。
14. SKILL.md 里的工具路径写成 `~/.claude/skills/word_revision_tool.py`，与实际 `~/.claude/skills/word-revision/word_revision_tool.py` 不一致。
15. 无结构化编辑输入；只能靠全文 md 重写，难以与 paper-review 的 proposed-edits 对接。

---

## 3. 改进方案

### P0（先做，1–2 人日）

- **跳过未改段落**：`old == new` 时直接 `continue`，不得调用清空逻辑。
- **对象保护**：段落含 `w:drawing`/`w:pict`/`w:object`/`w:footnoteReference`/`w:endnoteReference`/`w:hyperlink`/`w:bookmarkStart`/`w:fldSimple`/`w:instrText`/`w:commentReference` 时，默认跳过并记 `manual`。
- **应用前后计数校验**：media/drawing/docPr/blip/footnotes/comments/ext_rels；不一致即失败。
- **dry-run / report / rollback**：`--dry-run` 只报告将改段落；`--report` 输出 applied/skipped/manual/ambiguous；失败恢复备份。
- **稳定修订 ID**：顺序递增；`--author` 可配置。

### P1（2–4 人日）

- **run 级 splice**：只替换目标文本 run；`w:del` 包旧文本、`w:ins` 包新文本；保留非文本 run（图片/脚注/超链接/书签/域）。
- **保留 rPr**：插入 run 复制原 run 的 `rPr`；不重建整段。
- **1:1 段落映射**：从 DOCX 生成段落清单（带段落 ID/锚点），不要靠 md 模糊匹配；支持“原文段落 → 新文本”的结构化输入。
- **覆盖表格/页眉页脚/脚注/文本框**：分别处理 `w:tbl`、`w:hdr/ftr`、`w:footnotes/endnotes`、`w:txbxContent`。
- **书签/域**：保留 `bookmarkStart/End`；对 `REF`/`PAGEREF` 域只改文本不删域，必要时提示更新域。

### P2（1–2 人日）

- 结构化输入：`[{paragraph_id, old, new, type}]`，与 paper-review 的 `proposed-edits.json` 对接。
- 与 `sanitize_docx.py`/`apply_edits.py` 共享“单写者 + 快照 + 计数校验”。
- 回归夹具：含图片、脚注、超链接、书签、表格、页眉页脚的 DOCX；验证对象计数、修订可见、接受/拒绝。
- 更新 SKILL.md：修正工具路径；写明“仅纯文本段落”“对象保护”“先 dry-run”。

---

## 4. 过渡方案（本案例已用）

**安全包装 vs 原工具**

| 能力 | 原 `word_revision_tool.py` | 安全包装 |
|---|---|---|
| 纯文本正文段落修订 | 可，但会清空重建 | 可，且跳过未改/含对象段落 |
| 未改段落保护 | ❌ 会清空重建 | ✅ 直接跳过 |
| 含图片/脚注/超链接段落 | ❌ 会删对象 | ⚠️ 跳过（不修订，转 manual） |
| 表格/页眉页脚/脚注/文本框 | ❌ 不覆盖 | ❌ 不覆盖 |
| run 级格式 | ❌ 空 `rPr` | ❌ 同原工具 |
| 段落合并/拆分 | ⚠️ 模糊匹配 | ❌ 1:1 映射，不支持 |
| 对象计数校验 | ❌ | ✅ |
| 功能覆盖 | 广但不安全 | 窄而安全 |

**结论**：安全包装**更安全但更窄**，不是原工具的超集；只适合纯文本正文段落。含对象/表格/页眉页脚/脚注的段落改用 Word COM 或人工。

在工具修复前，使用安全包装 `word_revision_safe.py`：

- 从 DOCX 的 `doc.paragraphs` 生成 1:1 段落清单（非空文本）；
- 跳过 `old == new`；
- 跳过含对象的段落；
- 只对纯文本段落调用原工具的 `apply_revision_to_paragraph`；
- 应用后核对 media/drawing/footnotes/comments/ext_rels。

脚本：`paper-reviewer/HM书稿-2026/整备/scripts/word_revision_safe.py`。
参考实现：`docs/word-revision-safe-wrapper.py`（通用路径/作者参数，含对象计数校验）。

**最小可行补丁（原工具）**：在 `process_document` 调用 `apply_revision_to_paragraph` 之前加：

```python
if old_text == new_text:
    revised_idx += consumed
    continue
if any(para._element.findall(".//" + t) for t in BAD_TAGS):
    print("SKIP object paragraph:", old_text[:40])
    revised_idx += consumed
    continue
```

这是防止“未改段落也被清空”和“含图/脚注段落被破坏”的最低成本补丁。

**经验要点**：

1. **未改段落必须跳过**：原工具在 `old == new` 时仍会清空并重建段落，这是最危险的行为。
2. **对象保护清单**：`w:drawing`、`w:pict`、`w:object`、`w:footnoteReference`、`w:endnoteReference`、`w:hyperlink`、`w:bookmarkStart`、`w:fldSimple`、`w:instrText`、`w:commentReference`。
3. **1:1 段落映射**：不要靠 md 模糊匹配；从 DOCX 生成段落清单，逐段对应。
4. **对象计数门禁**：应用前后对比 media/drawing/footnotes/comments/ext_rels，不一致即失败。
5. **只对纯文本段落**：含对象段落改用 Word COM 或人工；不要为了“快”牺牲对象。
6. **格式限制**：安全包装仍会重建被改段落的 run，可能丢失 run 级格式；正式修复应做 run 级 splice。

**限制**：被改段落仍会丢失 run 级格式；表格/页眉页脚/脚注/文本框不覆盖。只适合纯文本段落的试点或小批修订。

---

## 5. 验收标准

- [ ] 含图片/脚注/超链接/书签/域的段落：应用修订后对象计数不变。
- [ ] 未改段落完全不触碰（字节级/哈希级）。
- [ ] dry-run 报告 applied/skipped/manual/ambiguous；失败可回滚。
- [ ] 修订在 Word 中可见，`Revisions.Count` 与 `w:ins/w:del` 一致。
- [ ] 表格/页眉页脚/脚注/文本框有覆盖或明确标 `manual`。
- [ ] 修订作者可配置，接受后作者元数据可清理。
- [ ] 回归夹具覆盖上述对象，测试全绿。

---

## 6. 建议

- **在修复 P0 前，禁止对含图片/脚注的整本书直接运行 `word_revision_tool.py`**。
- 本书整备（HM书稿-2026）继续使用安全包装 + 对象计数校验；表格/脚注/图题等含对象段落改用 Word COM 或人工修订。
- 若 v2.2/v3.0 要把修订能力产品化，优先做 P0+P1；P2 与 `apply_edits.py` 合并为一个“单写者修订器”。

## 7. 关联

- `paper-reviewer/HM书稿-2026/整备/reports/P0-4-pilot.md`
- `paper-reviewer/HM书稿-2026/整备/scripts/word_revision_safe.py`
- `docs/handoff-20261123-paper-review-v2.2-backlog.md`
- `docs/paper-review-v2.2-standards.md`

---

## 8. 追加（2026-11-25）：待核项的 Word 批注标注

> **状态**：已在本案例实施并验证；建议纳入 word-revision / paper-review 的 P2 工作流。
> **案例**：HM书稿-2026 P2-1（第 1–2 章），131 MB DOCX、330 图、274 脚注、3,885 处修订；新增 29 条批注、删除 1 条旧批注，Word 正常打开（Comments.Count=30）。

### 8.1 使用场景

事实核查后：

- **确认错误**（A/B 级来源）：直接改正文，用 Track Changes 留痕；
- **无法确认**：**保留原文，不删除、不弱化、不改否定句**；在对应段落加 Word 批注，写明：
  1. 待核的具体文字/数字；
  2. 目前查到的口径或冲突（来源/日期）；
  3. 建议作者核对的文件/页码/来源。

批注是给作者看的“待办”，不是审阅结论；作者处理后可“解决/删除”。

### 8.2 OOXML 要点

| 部分 | 作用 | 注意 |
|---|---|---|
| `word/document.xml` | `w:commentRangeStart` / `w:commentRangeEnd` / `w:commentReference` 锚点 | 可覆盖整段；三者的 `w:id` 必须一致 |
| `word/comments.xml` | 批注正文 | 批注段落需 `pStyle=af5` + `w:annotationRef` run；否则 Word 可能报损坏 |
| `word/commentsIds.xml` | 批注段落 `w14:paraId` ↔ `w16cid:durableId` | **新增批注可不写**；Word 自己也不为新批注写 |
| `word/commentsExtended.xml` | 批注已解决状态 | 新增可不写；删除批注时**保留**原条目 |
| `word/commentsExtensible.xml` | durableId + dateUtc | 新增可不写；删除批注时**保留**原条目 |

### 8.3 已踩过的坑（必须记住）

1. **删除批注时不能只删 `w:comment`**：还要删 `commentRangeStart/End/Reference`；锚点可能在 `w:hyperlink` 里面，必须用 `p.iter(tag)`，不能用 `p.findall(tag)`（只找直接子元素）。
2. **不能按 `w:id` 盲删所有元素**：`w:footnoteReference` 等也可能有相同数字 id；只匹配 `comment*` 标签。误删脚注引用会直接损坏文档。
3. **删除批注时保留 `commentsIds/Extended/Extensible` 条目**：Word 自己删除批注时也保留；手工删这些元数据反而可能导致“文件已损坏”。
4. **新增批注不需要写 `commentsIds/Extended/Extensible`**：写了不一致的条目可能损坏；Word 对新批注不写这些条目。
5. **批注段落必须有 `pStyle=af5` + `w:annotationRef`**：缺这两个，Word 可能报损坏。
6. **批注不是修订**：`Comments.Count` 与 `Revisions.Count` 分开统计；接受修订不会删除批注。
7. **整段锚定 + 批注内引用原句**：比精确切分 run 更稳；批注文字里写“待核：……”，作者仍能定位。
8. **必须用 Word 打开验证**：zip/XML 通过不代表 Word 通过；以 `Documents.Open` + `Comments.Count` 为准。

### 8.4 配套脚本

`docs/word-comment-annotator.py`（通用版）；本案例实现为 `paper-reviewer/HM书稿-2026/整备/scripts/p2_add_comments2.py`。

```bash
python word-comment-annotator.py \
  --src in.docx --out out.docx \
  --comments-json comments.json \
  --author 整备 --initials ZB \
  --delete-ids 39
```

`comments.json` 为 `{ "段落索引": "批注文字" }`，索引是 `word/document.xml` 中 `w:p` 的 0 基顺序（含表格单元格段落；不含页眉/脚注）。脚本行为：

- 删除 `--delete-ids` 指定的批注及其锚点（保留元数据条目）；
- 为每个段落追加一条整段批注；
- 保留所有图片/脚注/超链接/域/既有修订；
- 输出新 docx，不修改源文件。

### 8.5 建议纳入技能

- `word-revision` 增加 `--comment-mode`：把“无法确认/待作者核”的编辑写成批注，而不是修订。
- `paper-review` P2 工作流增加固定步骤：**事实核查 → 确认项改正文 → 待核项加批注 → 批注计数/Word 打开校验**。
- 回归夹具：含既有批注、脚注、超链接、表格、修订的 DOCX；验证删除批注不误删脚注、批注数正确、Word 可打开。
- 批注作者统一“整备”；交付前由作者决定删除/保留，不在自动流程中清理。

### 8.6 本案例结果

- 新增 29 条批注，删除 2.4 旧批注 39；保留 11.10 批注 487。
- Word：`Revisions.Count=3,885`、`Comments.Count=30`、表 153、可正常打开。
- 对象计数：媒体 330、drawing 311、脚注 274、外部关系 74。
- 报告：`paper-reviewer/HM书稿-2026/整备/reports/P2-1-batch.md`。
- 计划已加入“待核项不删除/不弱化，用 Word 批注标注”的工作要求。

## 9. 追加（2026-11-26）：多轮修订后的正文补正

### 9.1 问题

同一段落已有 P1-5/P2 前批的 `w:ins/w:del` 后，run 会被拆到不同容器（`w:p` 与 `w:ins`）。只按“同一容器内连续 run”匹配的替换器会返回 `manual_cross_container`，导致报告声称“已改”而正文未落稿。P2-7 复核发现 14 处此类漏改。

### 9.2 方法

用 **段落级最小 diff**：

1. 取当前可见文本（只取 `w:t`，不含 `w:delText`）与目标文本；
2. 计算公共前缀/后缀，只把中间变更段包成一对 `w:del`/`w:ins`；
3. 保留 `pPr` 与 `commentRangeStart/End`、`commentReference` 锚点；
4. 前缀/后缀用普通 run 保留，避免整段红线；
5. 应用后核对段落数、媒体/drawing/脚注/批注/外部关系数，以及 `commentRangeStart/End/Reference` 与 `comments.xml` 一一对应；
6. 必须用 Word 打开验证 `Revisions.Count/Comments.Count/Tables.Count`。

参考实现：`paper-reviewer/HM书稿-2026/整备/scripts/p2_replace_paragraphs_diff.py`；清单 CSV 为 `idx,new`。

### 9.3 经验

- 报告里的“已改”必须用**可见文本复扫**验证，不能只看对象计数/批注数。
- 跨容器失败不要整段重建；整段重建会丢批注锚点、把前批修订一并吞掉。
- 接受修订后的 clean 副本只用于分析；正文源始终是保留 Track Changes 的 V2。