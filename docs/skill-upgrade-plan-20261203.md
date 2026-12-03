# 技能升级计划 — paper-reviewer 交接落地（2026-12-03）

> **状态**：已获用户批准（2026-12-03），实施中。本文件是升级工作的决策权威。
> 来源：`docs/handoff-20261123-paper-review-v2.2-backlog.md`、`docs/handoff-20261124-word-revision-improvements.md`、
> `docs/handoff-20261128-book-manuscript-overhaul.md`、`docs/paper-review-v2.2-standards.md`。

## Context

paper-reviewer 侧 HM书稿-2026 案例（55.5 万字书稿，2026-11-22～28）暴露出三处能力缺口：

1. **word-revision 不安全**：原工具会清空含图片/脚注/超链接/书签/域的段落，不能直接运行；
2. **paper-review 缺**：规范检查（S1–S17）、DOCX 元数据清理、事实台账、题注三方校验、书稿模式；
3. **缺长篇书稿端到端整备技能**。

**已认可的两项决策（2026-12-03）**：
1. 不建通用 `shared/` 层（install.py 只 copytree 技能目录，实测不支持）。DOCX **写回能力**
   只在 word-revision 实现一份，其余技能跨技能调用；只读审计脚本可随技能自带。
2. 标准原文**不入公开仓库**（仓库 PUBLIC，GB/T 文本无再分发许可）：入库规则文本+哈希，
   原文本地留存，新增 fetch 脚本按哈希还原。

## 总体路线（4 个版本，按依赖排序）

| 阶段 | 交付物 | 依赖 |
|---|---|---|
| V0 | 文档与资源治理（交接材料入库、口径修订、fetch_standards.py） | — |
| V1 | **word-revision 3.0.0**：纳管 + 新修订引擎（P0+P1） | V0 |
| V2 | **paper-review 2.2.0**：sanitize + 规范检查 + fact-ledger + 题注审计 + 书稿模式 | V1（批注工作流） |
| V3 | **word-revision 3.1.0**（批注模式/跨容器 diff）+ **book-manuscript-overhaul 0.1.0** | V1/V2 |
| 以后 | claim-verify（v3.0 候选，本期只留设计记录） | V2 稳定后 |

每个版本走既有发版纪律：测试全绿 → CHANGELOG → 版本号 → commit → tag → push → install → `diff -rq` 校验。

---

## Phase V0 — 文档与资源治理（约 0.5 人日）

1. **`.gitignore`**：删除 `!skills/paper-review/references/standards/*.pdf` 例外，恢复 PDF 忽略。
2. **`skills/paper-review/references/standards/README.md`**：更新「版权说明」「维护」两节
   （原文本地留存不入库；`fetch_standards.py` 还原；哈希保留为校验基准）。
3. **新增 `skills/paper-review/references/standards/fetch_standards.py`**：
   - 子命令：`check`（校验本地文件哈希）/ `from-dir <dir>`（跨机拷贝并校验）/ `download`（已知直链：
     仅 GB/T 7714—2025 高校镜像；openstd/NPPA 为落地页，打印手动获取指引）
   - 内嵌清单（文件、版本、官方入口、sha256、source_status）
   - 仓库规范：`--help`、stdout JSON、stderr 报错、退出码 0/1/2、win32 UTF-8 reconfigure
4. **修订交接文档口径**（避免后续实施者照抄旧建议）：
   - `handoff-20261128-book-manuscript-overhaul.md` §6.4/§7：`shared/scripts` → 「写回底座在
     word-revision；只读审计脚本随技能；跨技能调用用 resolver」
   - `paper-review-v2.2-standards.md` §1.1：「已入库」→「本地留存 + fetch 还原」
   - 各交接文档顶部加「[决策 2026-12-03]」注记
5. **本计划入库** `docs/skill-upgrade-plan-20261203.md`（内容同本文件）。
6. **提交**：`docs: 收录 paper-reviewer 交接材料、升级计划与标准资源治理`
   （含 CHANGELOG Unreleased 节、备忘 §十一 指引、.gitignore）。标准 PDF 不进入提交。

**验证**：`git status` 不再出现 standards/*.pdf；`fetch_standards.py check` 对本地 5 个文件哈希全过。

---

## Phase V1 — word-revision 3.0.0（P0+P1，约 4–6 人日）

### V1.1 纳管
- 将 `~/.claude/skills/word-revision/` 复制为 `skills/word-revision/`（仓库成为唯一权威源；
  用户确认该技能为本人所写，无第三方来源/许可顾虑）。
- 目录：`SKILL.md`（重写：frontmatter `version: 3.0.0`、正确工具路径、强制 dry-run 先行、
  对象保护与依赖申明）、`scripts/docx_revise.py`（新引擎）、`scripts/docx_counts.py`（对象计数，
  供引擎与外部复用）、`scripts/word_revision_tool.py`（legacy，打 P0 最小补丁）、
  `references/editing-model.md`（段落 ID/结构化输入/对象清单）。
- 测试：`tests/test_word_revision/`（fixtures 生成器 + 2 个测试文件）。

### V1.2 新引擎 `docx_revise.py`
- **输入**：结构化 JSON `[{paragraph_id, old, new, type: "text"}]`；兼容简式 `--old-text/--new-text`。
- **段落 ID**：`容器路径:索引`（body / tbl:N/tr:N/tc:N / hdr|ftr:N / footnotes:N / txbx:N），
  同时输出 `w14:paraId`（存在时）作稳定辅助键；清单子命令 `--list-paragraphs` 供 1:1 映射。
- **run 级 splice**：可见文本 = 容器内 `w:t` 拼接（跳过 `w:delText`）；公共前缀/后缀按字符切，
  仅中间变更段包 `w:del`+`w:ins`；`rPr` 复制自被替换的首个 run；`w:bookmarkStart/End`、
  `fldSimple`、`commentRangeStart/End/commentReference` 原样保留，不进入 splice 区。
- **对象保护**：段落含 `w:drawing/pict/object/footnoteReference/endnoteReference/hyperlink/
  bookmarkStart/fldSimple/instrText/commentReference` → 跳过记 `manual`。
- **计数校验**：zipfile 直读 XML 统计 media/drawing/footnote(>0)/comments/ext_rels，
  前后不一致 → 不写回、exit 3。
- **dry-run / report / rollback**：`--dry-run` 只输出计划；成功写 `<out>.revreport.json`
  （applied/skipped/manual/ambiguous + 前后计数）；`--rollback` 用同盘备份复原；
  写入用 `NamedTemporaryFile(dir=目标目录)` + `os.replace`（同盘原子）。
- **CLI/退出码**：`--src --out [--edits JSON | --old-text --new-text] [--author] [--dry-run]
  [--report FILE] [--rollback] [--list-paragraphs]`；0 成功 / 1 输入错误 / 2 参数 / 3 校验失败未写回。
- **old 不匹配**：当前段落可见文本与 `old` 不一致 → 记 `ambiguous`，不猜、不改。

### V1.3 legacy 补丁（`word_revision_tool.py`）
- `old == new` 直接 continue；含 BAD_TAGS 段落跳过并告警；`--author`；提示改用新引擎。

### V1.4 测试（夹具用 python-docx 程序化生成）
- A 纯文本（标题/段落/脚注）；B 含对象（图片/表格/超链接/书签+REF 域/批注）；
  C 病态（SEQ 域+字面题注混用、重号、合并题注、脚注内 URL、文本框）。
- 用例：未改段落 XML 字节不变；对象计数前后一致；`w:ins/w:del` 数正确；书签/批注锚点保留；
  `old` 不匹配 → ambiguous 且不写；dry-run 不产生输出；rollback 复原；`--author`；help/退出码。
- Word 打开验证：CI 不可用，SKILL 固定手工步骤（Revisions.Count/Comments.Count/对象数），
  测试只做 zip/XML 结构断言。
- 回归：既有 19+1 测试全绿；README/SYNC-GUIDE 技能表更新。

**发版**：word-revision 3.0.0（tag `word-revision-v3.0.0`，避免与 paper-review 标签混用）。

---

## Phase V2 — paper-review 2.2.0（约 8–12 人日）

### V2.1 `sanitize_docx.py`（Step 0.0b，交接 P1）
- `scan / clean / verify`；`--scope metadata|images|all`；清 `descr/title/name/alt` 路径、
  docProps 作者、批注作者、people.xml、图片 EXIF/XMP；保留 APP0/ICC/APP14 与 iCCP。
- 安全约束：像素 SHA-256 不变（JPEG 顶层 SOS 至 EOF、PNG IDAT）、EXIF Orientation≠1 默认跳过、
  同盘原子替换、幂等、`--dry-run/--no-backup/--keep-image-credits/--json`；退出码 0/1/2/3。
- 接线：SKILL Step 0.0b（.docx 先 scan→clean→转换）、`config.sanitize`、conversion_audit 摘要行、
  报告/清单落 `.review/rN/`。**边界**：仅元数据，绝不动 `w:t`；与 word-revision 写回不重叠。
- 测试：fixture DOCX（盘符 descr、creator、批注作者、people、EXIF JPEG、PNG tEXt）+ 像素不变
  + 假阳性（压缩数据内字节）+ Orientation + 幂等 + 大文件。

### V2.2 规范检查规则化（standards → `scripts/style_lint.py`）
- 新增 `references/standards-checklist.md`（操作级规则+条款号；依据 docs/paper-review-v2.2-standards.md）
  与 `references/comment-style.md`、`references/fact-ledger-schema.md`。
- `style_lint.py` 覆盖机器可判子集（规则 ID S1-x…）：引号嵌套、书名号误用、破折号/省略号形态、
  数值范围"～"、年份不简写、中文夹英文首字母小写与空格、单位与数值空格、全半角混用。
- 语义子集进 S3/S4 检查清单与 term-bank/style-sheet 模板；GB/T 7714—2025 可判项并入 `bib_lint.py`
  （作者首字母大写、年份（期号）不加逗号、[D] 须页码、[PP/OL]）。
- 接线：Step 0 审计段（0.4 之后新增 0.4b）、S4 复核、Step 6 报告增加规范检查摘要。

### V2.3 事实台账 `scripts/fact_ledger.py`
- `references/fact-ledger-schema.md`：列 `id/chapter/claim/v2_status/conclusion/source_tier/
  source_url/page/confidence/action/notes`。
- 子命令 `init / import / set / report / validate`；候选抽取后立即建行；**空台账禁止**
  （有候选未回填时 validate exit 1，防"口头声称已核"）。
- 接线：Step 0.3 候选抽取、D1/阶段3 逐条状态、Step 6 报告计数。

### V2.4 题注三方审计 `scripts/caption_audit.py`
- 输入 DOCX：正文题注（SEQ 域 vs 字面）计数、图/表目录条数、交叉引用（REF/书签）可解析性、
  重号/合并题注。校验口径：正文题注数=目录条数、编号连续、引用全部可解析。
- 测试用病态 fixture（与 word-revision C 类夹具共用生成器思路）。

### V2.5 书稿模式与批注工作流
- SKILL：`--manuscript`、`--milestone`（V1/V2/V3 日期命名规则）；阶段 3/4 增"待核项不删不改、
  加 Word 批注"步骤（调用 word-revision 3.1 批注模式）；产物完整性门禁扩展
  （fact-ledger/caption/link 清单缺失即失败）。
- 批注风格：只写"请核实：…"，禁内部编号/文件路径/来源分级（交接 §5.4）。
- 版本 2.2.0；CHANGELOG/README/SYNC-GUIDE 同步；迁移说明增量。

---

## Phase V3 — word-revision 3.1.0 + book-manuscript-overhaul 0.1.0（约 5–7 人日）

### V3.1 word-revision 3.1.0
- 批注注入/清理（移植 `docs/word-comment-annotator.py`，逐条落实交接 8.3 的 8 个坑）；
- 跨容器段落级最小 diff（交接 §9 方法：已有 `w:ins/w:del` 的段落，用可见文本前后缀切分）；
- 批注内容清理器（F-编号/外部路径/A/B 分级/章节汇总扫描）。

### V3.2 新技能 `skills/book-manuscript-overhaul/`（0.1.0）
- `SKILL.md`：定位、输入、Phase 0–4 + 门禁 G0–G4、**机械项/编辑项/作者项三分与完成判据**、
  日期+版本+阶段命名、里程碑与临时文件纪律（每阶段只留一个里程碑）、依赖
  （word-revision、paper-review 脚本、ARS）。
- `scripts/`：`docx_inventory.py`（baseline 全量计数+段落 ID 清单）、`docx_comment_audit.py`、
  `docx_link_audit.py`（可达性与内容抽样两层，403/超时不当判死）、`docx_version_compare.py`、
  `skill_resolver.py`。写回类（accept revisions、milestone、批注注入）调 word-revision。
- 跨技能调用 resolver：`WORD_REVISION_DIR` → `~/.claude/skills/word-revision/scripts`；
  paper-review 脚本同法；缺失时明确报错并给安装指引（resolver 函数在每个技能的 `scripts/`
  各一份，逻辑 10 行内，不建 shared）。
- `references/`：fact-ledger-schema（引用 paper-review）、comment-style、caption-numbering、
  reference-gb7714、delivery-checklist。
- 测试：`tests/test_book_manuscript/`（inventory/comment audit/version compare；
  link audit 离线 mock）；fixtures 复用 V1 生成器。
- README/SYNC-GUIDE 技能表与依赖表 +1；发版 0.1.0。

---

## Phase V4（不实施）— claim-verify

- 记录决策：v2.2 先在 paper-review 固化 fact-ledger 与核查方法；v3.0 再抽独立技能，
  避免两套台账格式（依据 standards §3.6）。本期只在计划与交接文档留注记。

---

## 关键文件清单（按阶段）

| 阶段 | 新增 | 修改 |
|---|---|---|
| V0 | `docs/skill-upgrade-plan-20261203.md`、`standards/fetch_standards.py` | `.gitignore`、`standards/README.md`、3 份交接文档、`CHANGELOG.md` |
| V1 | `skills/word-revision/**`、`tests/test_word_revision/**` | `README.md`、`SYNC-GUIDE.md`、`CHANGELOG.md` |
| V2 | `paper-review/scripts/{sanitize_docx,style_lint,fact_ledger,caption_audit}.py`、`references/{standards-checklist,fact-ledger-schema,comment-style}.md`、tests | `SKILL.md`、`references/format-notes.md`、`v21-migration-notes.md`、`CHANGELOG.md`、守卫 meta |
| V3 | `skills/book-manuscript-overhaul/**`、`tests/test_book_manuscript/**`、word-revision 批注模块 | 同上 + 依赖表 |

## 验证

- 每阶段：受影响测试文件全绿 → 全套逐文件运行（当前基线 326 用例）→ 守卫测试（docs_cli / referenced_files）
  随新脚本/新 references 更新 → install 后 `diff -rq` 空。
- 手工门禁（写入 SKILL，不作为自动测试）：Word 打开修订稿验证 Revisions.Count/Comments.Count/
  表格与对象数；HM书稿-2026 副本上试跑 `sanitize_docx scan` 与 `docx_inventory` 做真实规模冒烟。
- 发版冒烟：在 paper-reviewer 工作空间用 HM 书稿跑 Step 0.0b + style_lint 抽样，确认与移交说明一致。

## 主要风险

1. **python-docx / PIL 依赖**：脚本内 try-import + pip 指引；大文档（137 MB）优先 zipfile+ElementTree，
   避免整份加载。
2. **Word COM 不能进 CI**：结构断言 + 手工门禁；避免 COM 残留 WINWORD 锁文件（交接 §5.7）。
3. **标准原文许可**：已决策不入库；fetch 只做还原，不做再分发。
4. **交接文档与实现偏差**：实施时在交接文档加「[已实施]」注记（沿用 v2.1 做法），本计划为决策权威。
5. **范围蔓延**：claim-verify、链接内容核对全量、术语候选全合并等明确不进 0.1/v2.2（交接 §9 未完成项）。

## 已确认事项

- word-revision 纳管：用户确认该技能为本人所写，无第三方来源/许可顾虑（2026-12-03）。
- 两项架构决策（不建 shared/；标准原文不入公开仓库）已于 2026-12-03 认可。
- claim-verify 本期不实施，仅留设计记录。

## 实施进度

| 阶段 | 状态 | 提交 / 标签 | 验证 |
|---|---|---|---|
| V0 | done | `f29fc6c`（已推送） | fetch_standards check 5/5 哈希通过；守卫 15 绿 |
| V1 | done | `8bd720a` + tag `word-revision-v3.0.0`（已推送） | 350 用例全绿（新增 24）；install 后 diff -rq 空 |
| V2 | done | `f9c64d6`/`1ee8b20`/`375f4bc`/`47c01fc`，发版 `3b627bd` + tag `paper-review-v2.2.0`（已推送） | 391 用例全绿（新增 41）；install 后 diff -rq 空 |
| V3 | done（附说明） | word-revision `26f1263` + tag `word-revision-v3.1.0`（已推送）；book-manuscript-overhaul `5cd8b4c` + tag `book-manuscript-overhaul-v0.1.0`（**本地，待补 push**） | 407 用例全绿（新增 16）；两技能 install 后 diff -rq 空 |

### V3 范围说明

- 已交付：word-revision 3.1.0 批注模式（add/delete/audit/clean）；
  book-manuscript-overhaul 0.1.0（SKILL + 5 脚本 + 5 references + 8 用例）。
- **未实现（明确记录）**：跨容器段落（已有 `w:ins/w:del`）的自动最小 diff 修订——
  实现风险高（可能吞掉前批修订/批注锚点），v3.1 仍按 manual 跳过并在 SKILL 注明；
  书稿整备实际流程（纯文本段落修订 + 批注）不受影响。
- claim-verify 维持 v3.0 候选，本期未实施。

### 真实稿冒烟（2026-12-03，HM书稿-2026 V1 副本，132 MB）

产物目录：`D:/WS/paper-reviewer/.claude/smoke-20261203/`（in.docx 副本、out-rev.docx、
out-comment.docx、各步 JSON/Markdown 报告；原稿未动）。

| 步骤 | 结果 |
|---|---|
| sanitize scan | 0 泄漏（修复前误报 76 项）→ 发现 `https://` 的 `s:/` 被盘符正则误判，已修复并发 v2.2.1 |
| docx_inventory | media 330 / drawing 311 / tables 153 / footnotes 274 / comments 2 / ext_rels 74；8886 段（1420 纯文本可编辑） |
| docx_revise | dry-run applied 1 / complete；实际应用 5.7 s，对象计数前后一致，verified=true |
| docx_comments | add 1 条 → 3 条批注，锚点 3/3，无问题 |
| Word COM | in：0 修订/2 批注；out-rev：1 修订/2 批注；out-comment：0 修订/3 批注；表格 153 / InlineShapes 331 / 脚注 274 三文件一致 |
| 人工目视 | **2026-12-03 用户确认**：打开 out-rev.docx 可见作者「冒烟」的 1 处修订 |

结论：四技能在真实 132 MB 书稿上端到端可用；paper-review 补丁版 `v2.2.1`
（tag `paper-review-v2.2.1`）。

### 待补 push（2026-12-03 网络重置）

本地 tag `book-manuscript-overhaul-v0.1.0` 未推送（main 已推送至 `5cd8b4c`）。
恢复网络后执行：

```bash
git push origin book-manuscript-overhaul-v0.1.0
```