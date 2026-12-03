---
name: word-revision
version: 3.1.0
description: |
  Word 文档修订模式（Track Changes）与批注写回技能：run 级 splice 只改目标文本，
  不碰图片/脚注/超链接/书签/交叉引用域/批注锚点/既有修订；含对象段落自动跳过
  转人工；应用前后对象计数校验，dry-run/报告/回滚齐备；v3.1 支持批注注入/
  删除/审计/清理（整段锚定，不误删同 id 脚注引用）。用于把审阅意见落成
  Word 修订留痕稿、把待核项写成 Word 批注。触发条件：用户说"Word 修订"、
  "留痕修改"、"Track Changes"、"逐句修订"、"在 Word 上标注修改"、"修订模式"、
  "加批注"、"Word 批注"等。
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - Grep
  - Glob
---

# word-revision — Word 修订写回（v3.0.0）

**定位**：DOCX 写回能力的唯一底座（单写者）。只负责把"段落原文 → 新文"的编辑清单
落成 Word 修订，不负责审稿/生成意见——内容由 paper-review、book-manuscript-overhaul
或用户提供。其他技能通过已安装路径调用本技能脚本，不另造 Word 编辑层。

## 硬性安全规则（不得违反）

1. **源文件只读**：`--src` 永不修改；输出路径不得等于源路径。
2. **先 dry-run 再应用**：`--dry-run` 确认 applied/manual/ambiguous 清单后才真正写盘。
3. **old 必须逐字一致**：段落当前可见文本 ≠ `old` 时记 `ambiguous`，不猜不改。
4. **含对象段落一律跳过**（`manual`）：图片/图形/文本框/脚注尾注引用/超链接/书签/
   域（fldSimple/instrText/fldChar）/批注锚点/换行制表/内容控件/既有修订——这些段落
   用 Word COM 或人工处理，绝不为"快"牺牲对象。
5. **对象计数门禁**：应用前后 media/drawing/tables/footnotes/comments/ext_rels 必须
   一致，不一致 exit 3、不写回。
6. **一稿一段一次**：同一段落一次运行只允许一条编辑（第二次编辑会命中"既有修订保护"）。
7. **Word 打开验证是交付门禁**：zip/XML 通过 ≠ Word 通过；交付前必须用 Word 打开
   核对 Revisions.Count / Comments.Count / 表格与对象数（本机手工步骤）。

## 工作流（显式调用）

1. 生成段落清单（1:1 映射，不靠 md 模糊匹配）：
   执行：`Bash("python {SKILL_DIR}/scripts/docx_revise.py --src <in.docx> --list-paragraphs")`
   → `paragraphs[]` 含 `paragraph_id` / `text` / `protected` / `para_id`。
2. 构造编辑清单 `edits.json`（结构见 references/editing-model.md）：
   `[{"paragraph_id": "document:12", "old": "…", "new": "…"}]`；
   `old` 必须逐字复制清单中的 `text`（含标点，不含首尾空白）。
3. 预演：
   执行：`Bash("python {SKILL_DIR}/scripts/docx_revise.py --src <in.docx> --out <out.docx> --edits <edits.json> --author <名> --dry-run")`
   → 检查 `applied / manual / ambiguous / missing`；`complete=false` 时先把
   manual/ambiguous 项处理掉或明确告知用户。
4. 应用：
   执行：`Bash("python {SKILL_DIR}/scripts/docx_revise.py --src <in.docx> --out <out.docx> --edits <edits.json> --author <名>")`
   → `verified=true` 且 stdout JSON `counts_before == counts_after`；报告默认落
   `<out>.revreport.json`。
5. 人工 Word 校验（必做）：打开 `<out>.docx` → 审阅 → 修订计数、批注计数、表格数、
   图片/脚注完好；抽查接受/拒绝各一条。
6. 回滚（需要时）：
   执行：`Bash("python {SKILL_DIR}/scripts/docx_revise.py --out <out.docx> --rollback")`
   （应用前已存在同名输出时自动备份为 `<out>.bak`）。

## 脚本

| 脚本 | 用途 |
|------|------|
| `scripts/docx_revise.py` | 新引擎：`--list-paragraphs` / `--edits` 应用 / `--dry-run` / `--rollback`；run 级 splice、对象保护、计数门禁、稳定修订 ID、`--author` |
| `scripts/docx_comments.py` | 批注模式（v3.1）：add（按段落索引注入整段批注）/ delete / audit（数量·锚点·内部术语）/ clean（空批注与 --delete-flagged）；保留 commentsIds/Extended/Extensible，不误删同 id 脚注引用 |
| `scripts/docx_counts.py` | 对象计数（media/drawing/tables/footnotes/comments/ext_rels），供引擎与外部盘点 |
| `scripts/word_revision_tool.py` | legacy 入口（原 md 全文重写流程）；已打 P0 补丁：未改段落跳过、含对象段落跳过、`--author`。**仅兼容旧用法，新流程一律用 docx_revise.py** |

## 批注模式（v3.1.0）

用于「无法确认、保留原文、请作者核实」的条目（批注不是审阅结论）：

1. 取段落索引：`Bash("python {SKILL_DIR}/scripts/docx_revise.py --src <in.docx> --list-paragraphs")`
2. 写 `comments.json`：`{"<0基段落索引>": "请核实：{逐字引用的待核对象}。", …}`
3. 注入：`Bash("python {SKILL_DIR}/scripts/docx_comments.py add --src <in.docx> --out <out.docx> --comments-json <comments.json> --author 整备 --initials ZB")`
4. 审计：`Bash("python {SKILL_DIR}/scripts/docx_comments.py audit --src <out.docx> --output <report.md>")`
   —— 锚点必须 1:1（start/end/ref 各一）；内部术语批注（F-编号/台账文件名/A-B 分级/本地路径/章节汇总）列入清单；
   problems 非空 exit 3。
5. 清理：`Bash("python {SKILL_DIR}/scripts/docx_comments.py clean --src <out.docx> --out <clean.docx> --delete-flagged")`
6. Word 打开验证：`Comments.Count` 与预期一致；接受修订不影响批注。

批注风格（只写「请核实」、禁内部术语）见 paper-review 的 `references/comment-style.md`。
**删除批注**：`docx_comments.py delete --src … --out … --ids 39,40`
（保留 commentsIds/Extended/Extensible 条目；只匹配 comment* 标签，同 id 脚注引用不受影响）。

## 依赖与边界

- 依赖：`python-docx`（legacy 与夹具）、`lxml`（新引擎；python-docx 附带）。
- 与 paper-review：paper-review 产出结构化编辑清单（proposed-edits/修订路线图执行项），
  本技能只负责写回；"待核项"用批注模式（v3.1）而非修订。
- 与 book-manuscript-overhaul：书稿整备的写回步骤调用本技能；resolver 解析
  `WORD_REVISION_DIR` → `~/.claude/skills/word-revision/scripts`。
- 不支持（v3.1）：表格/页眉页脚/脚注/文本框内的**含对象**段落自动改写（跳过记 manual）、
  跨容器（段落已有 ins/del）的自动修订（仍跳过；批注可正常注入）。

## 失败回退

- exit 3（计数变化）：检查是否误改了含对象段落/域；不要绕过门禁，改用 Word COM 或人工。
- exit 1（old 不一致）：重新生成段落清单，逐字核对 `old`。
- Word 打不开：用 `<out>.bak` 回滚并报告；不要交付未通过 Word 打开验证的文件。