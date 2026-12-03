# 书稿整备专用技能交接（book-manuscript-overhaul）

> **[决策 2026-12-03]** 已纳入升级计划 V3（v0.1.0）。不建通用 `shared/` 层（install.py 只 copytree
> 技能目录）：DOCX 写回能力只在 word-revision 实现一份，只读审计脚本随本技能自带，跨技能调用用
> resolver（`WORD_REVISION_DIR` → `~/.claude/skills/word-revision/scripts`）。见
> `docs/skill-upgrade-plan-20261203.md`。
>
> **状态**：候选技能 / backlog，未实施。
> **来源案例**：`D:/WS/paper-reviewer/HM书稿-2026`，137 MB DOCX 书稿，约 55.5 万字，13 章 + 前言/结语/参考文献。
> **案例周期**：2026-11-22 至 2026-11-28。
> **结论**：现有 `paper-review` / `word-revision` / `word-comment-annotator` 能覆盖部分环节，但缺少一个面向“长篇中文书稿出版前整备”的端到端技能。建议新增 `book-manuscript-overhaul`，并把本案例暴露的通用问题回流到现有技能。

---

## 1. 案例规模与最终状态

| 项 | 数值 |
|---|---:|
| 正文字数 | 约 55.5 万 |
| DOCX 体积 | 137 MB |
| 图 | 314 |
| 表 | 149 |
| 媒体文件 | 330 |
| 脚注 | 274 |
| Track Changes | 8,131（Word 统计） |
| 批注 | 277 |
| 事实候选 | 948 |
| 参考文献 | 124（原 125，删除 1 条重复） |
| 唯一 URL | 324 |

关键文件：

- V1 原稿：`book.20261122.docx`，`68f9cd1d…95a3`
- P4-0 里程碑：`v2/book.20261122-v2.docx`，`7ac2091d…f902`
- P4-1a 交付留痕稿：`v2/delivery/book.20261127-v2-p4-1a.docx`，`d694d016…7b08`
- P4-1a clean：`v2/delivery/book.20261127-v2-p4-1a-clean.docx`，`3c826c77…2077`

---

## 2. 建议的新技能：`book-manuscript-overhaul`

### 2.1 定位

面向**长篇中文书稿/专著/研究报告**（DOCX 为主，10 万字以上、图文表混排、已有修订/批注）的出版前整备技能：

- 不是论文同行评审；
- 不是单纯 Word 修订工具；
- 不是代写/重著；
- 是“事实、术语、编号、图表、引注、图片、元数据、交付”的工程化整备流程。

### 2.2 适用输入

- DOCX（首选，保留修订/批注/图表）；
- PDF（先 `extract_pdf.py` 提取，扫描版需 OCR）；
- LaTeX 工程（先 pandoc/源码审阅）；
- Markdown（轻量）。

### 2.3 核心能力

1. **版本管理**：V1 只读，V2 整备留痕，V3 作者回稿，final 定稿；日期命名。
2. **事实台账**：候选抽取 → 三态回填 → 逐条核验 → 来源审计。
3. **术语/名称/去匿名化**：术语卡、名称规则、ASCII/标点/单位。
4. **图表编号**：正文题注、图/表目录、交叉引用、SEQ 域/字面号混用。
5. **参考文献/脚注**：GB/T 7714—2025、重复条目、缺项、URL。
6. **图片台账**：媒体清单、图号映射、alt、EXIF、版权。
7. **批注工程**：逐句批注、批注清理、批注锚点校验。
8. **交付打包**：元数据清空、对象校验、里程碑、临时文件清洗。

---

## 3. 建议的阶段与门禁

### Phase 0 基线

- 复制 V1，记录 SHA-256；
- 统计段落/表格/图/媒体/脚注/批注/修订/外部关系；
- 生成 `baseline.md`。

**门禁 G0**：zip/XML/Word 可打开；对象计数记录完整。

### Phase 1 规则与工具

- 文风/标点/数字/单位/名称/去匿名化规则；
- 术语卡、事实候选、编号映射、引注体例；
- 冻结 v1.0 规则文件并记 hash。

**门禁 G1**：规则文件齐全；样例试改通过；对象计数不变。

### Phase 2 逐章整备

每章固定流水线：

```
事实核查 → 术语/标点 → 去匿名化 → 图表题/局部编号
→ 章内交叉引用 → 文字缺陷修复 →（叙事章）润色
→ 待核项批注 → 台账/校验 → 章末报告
```

**门禁 G2**：每章有“已改/已批注/未核”台账；旧串复扫为 0；对象计数不变。

### Phase 3 全局收口

- 图/表统一重编号；
- 目录/缩略语/图目录/表目录；
- 参考文献/脚注/URL；
- 事实台账复核；
- 前言/结语/批注；
- 敏感信息/元数据终检；
- 交付包。

**门禁 G3**：正文题注数 = 图/表目录条数；编号连续；交叉引用有效；批注锚点一致。

### Phase 4 交付

- **P4-1a**：留痕稿交付（不接受修订、不处理批注）；
  - 清 `docProps` 作者、`people.xml`、`w:author`/`w:initials`；
  - 对象/锚点/敏感/路径检查；
  - 里程碑 + 交付清单。
- **P4-1b**：作者回稿后最终复核；
  - 最终目录/页码/图表目录/交叉引用/参考文献；
  - PDF 抽页；
  - 定稿版本。

**门禁 G4**：连续两轮零新增 A/B 问题；所有 C 类有作者确认。

---

## 4. 本案例实际做过的可复用脚本

路径均在 `paper-reviewer/HM书稿-2026/整备/scripts/`：

| 脚本 | 用途 | 备注 |
|---|---|---|
| `p2_apply_edits.py` | run 级 tracked 替换 | 基础工具 |
| `p2_replace_paragraphs_diff.py` | 段落级最小 diff + 批注锚点保留 | 本案例主力 |
| `accept_revisions.py` | 生成接受修订后的 clean 副本 | 支持 `--src/--out` |
| `p3_renumber_captions.py` | 图/表题注顺序号 | 处理 SEQ 域 |
| `p3_insert_frontmatter.py` | 缩略语/图目录/表目录 | 表格行 tracked |
| `p3_apply_refs.py` | 参考文献格式化 | 保留书签 |
| `p2_add_comments2.py` | Word 批注注入 | 需按当前文档改造 |
| `p2_add_comments_point.py` | 点批注 | 同上 |

本案例临时脚本（未沉淀）：

- 图片台账生成（PIL + zipfile）；
- 图号→媒体映射（`a:blip` + VML）；
- 链接可达性/内容检查（requests + BeautifulSoup）；
- 元数据清空（docProps/people/w:author）；
- 题注/正文引用重编号（章内旧号→新号）；
- 批注清理（去 F-编号、外部文件、A/B 术语）。

建议把这些整理为技能自带 `scripts/`。

---

## 5. 经验教训（按重要性）

### 5.1 计划必须区分“机械项 / 编辑项 / 作者项”

本案例计划把 B 级润色写成“第1/4/8/9/12章”，但没有定义“每章改多少段、改到什么程度算完成”。执行时只做了 12 处定向修改，最后无法称完成。

**建议**：每个阶段必须写“完成判据”：

- 机械项：数量/零残留/可复扫；
- 编辑项：逐段清单 + 抽样确认 + 作者确认比例；
- 作者项：批注/待核清单，不计入“已完成”。

### 5.2 事实台账不能到最后才回填

本案例 P0-3 抽了 948 条候选，但 `fact-ledger.csv` 长期只有表头；最后才做三态回填，导致“已改/已批注/未核”无法量化。

**建议**：候选抽取后立即建 948 行台账，每处理一条就写状态；禁止“空台账 + 口头声称已核”。

### 5.3 图/表编号不能只看目录

本案例 P3-1 只核了图/表目录，声称“286/146 无重号”；正文实际有 314/149 条题注，28 个图号、3 个表号重号。原因是正文同时存在：

- Word `SEQ` 域题注；
- 字面题注（章内局部编号）；
- 合并题注（一行两个图号）；
- 目录/正文两套编号。

**建议**：

- 以正文段落为唯一编号源，目录由正文生成；
- 区分 `SEQ` 域与字面号；
- 核验口径改为“正文题注数 = 目录条数；编号连续；引用全部可解析”。

### 5.4 批注只写“要核什么”，不要写内部术语

本案例批注一度出现：

- `F-0005（1962年）：…`
- `详见 fact-ledger.csv`
- `A/B级来源`
- `按作者2026-11-27口径：保留原文+批注`
- “本章仍有 31 条待核事实……”

作者无法处理。最终全部清理为“请核实：具体内容”。

**建议**：

- 批注正文只保留“请核实 + 待核对象/矛盾点”；
- 禁止出现内部编号、外部文件路径、来源分级、政策口径、章节汇总；
- 章节级批注在逐条批注完成后删除；
- 批注清理要有独立门禁：扫描 `F-\d+`、`fact-ledger`、`A/B`、`本地`、“本章仍有”。

### 5.5 Word 修订工具必须 run 级、保对象

本案例已验证：

- 原 `word_revision_tool.py` 会清空段落内图片/脚注/超链接/书签/域；
- 段落级最小 diff 可保留批注锚点，但会重建中间 run；
- 含超链接/脚注的段落必须 run 级 splice。

**建议**：`word-revision` 升级为 run 级替换 + 对象白名单 + 前后计数；含对象段落默认跳过并记 `manual`。

### 5.6 python-docx 加批注的边界

- `Document.add_comment(runs, text)` 可用；
- `paragraph.runs` 不包含超链接内 run；需要 `Run(r_element, doc)` 包装 `w:hyperlink` 内 run；
- 参考文献可能在 `w:sdt`/content control，`doc.paragraphs` 看不到，需遍历 `body.iter(w:p)`；
- 批注作者/缩写要最后统一清空。

### 5.7 大文件 + Word COM 的锁问题

- Word COM 未正常 `Quit` 会残留 `WINWORD.EXE`，导致 `os.replace` 报 `WinError 5 拒绝访问`；
- 解决：检查/结束 `WINWORD.EXE`，或全部用 OOXML 直改，不用 COM；
- Word 重新保存会改变 hash、可能减少修订计数，交付前要重新记 hash。

### 5.8 子 agent 不适合长时联网事实核查

本案例 5 个事实核查 agent：

- 第12/13、第2/5、第1/3/4/6/9/10 三路成功；
- 第11章 207 条连续卡死/输出超时，最终只能本地保守对账；
- 有的 agent 在“加载 WebSearch”阶段停 2 小时。

**建议**：

- 按章/按 70 条拆分；
- 明确“禁止联网”或“允许联网”两种模式；
- 输出分块写文件，避免单次 JSON 过大；
- 设定超时/心跳，超时即停，不无限等待；
- 失败章节降级为本地对账 + `unverifiable`，不臆造。

### 5.9 链接检查：可达 ≠ 内容正确

本案例 324 个唯一 URL：

- 84 个 HTTP 200；
- 12 个 404；
- 30 个 403；
- 147 ConnectTimeout、59 ConnectionError、2 ReadTimeout、1 SSL。

后来又对 84 个 200 链接做标题/关键词核对：

- 61 个标题明显对应；
- 5 个主题相关但权威性一般；
- 4 个 PDF 无标题；
- 4 个通用标题/JS 页面；
- 10 个抓取时 403/502。

**建议**：

- 分“可达性检查”和“内容核对”两层；
- 403/超时不能判死；
- 404 加批注；
- PDF/JS/通用标题单独列人工清单；
- 不把 HTTP 200 当“内容正确”。

### 5.10 临时文件会爆炸，里程碑要早做

本案例工作空间一度 39 GB：

- `v2/` 28 GB（200+ 中间 DOCX）；
- `backup/` 7.4 GB；
- `pilot/` 3.9 GB。

清理后 1.1 GB。做法：

- 每阶段只留一个里程碑 DOCX；
- 中间稿统一 `preview/` 并在阶段末删除；
- 旧快照只留 baseline + 当前里程碑；
- 过程 CSV/审计扫描压缩为 zip；
- 里程碑 `milestone/<phase-date>/` + MANIFEST。

### 5.11 版本命名要带日期

本案例最终采用：

- V2 里程碑：`book.20261122-v2.docx`
- P4-1a 交付：`book.20261127-v2-p4-1a.docx`
- 作者回稿：`v3/book.<回稿日期>-v3.docx`
- 定稿：`v3/final/book.<定稿日期>-v3-final.docx`

**建议**：技能强制“日期 + 版本 + 阶段”命名；禁止 `final-final`、`new`、`最新`。

### 5.12 作者元数据清理是独立步骤

P4-1a 需要清：

- `docProps/core.xml` creator/lastModifiedBy；
- `docProps/app.xml` Company；
- `word/people.xml`；
- 所有 `w:author`（document/comments）；
- 所有 `w:initials`。

注意：`w:delText` 中会保留旧代称（如 `M国`），这是 Track Changes 原始文本；接受修订后消失，拒绝会恢复。不要在“敏感扫描”里把它误判为可见残留。

---

## 6. 对现有技能的改进建议

### 6.1 `paper-review`

- 增加 `--manuscript` / `book-manuscript-overhaul` 模式；
- 增加“产物完整性门禁”：台账、图目录、批注、链接清单缺失即失败；
- 增加“正文题注 vs 目录”校验；
- 支持 V1/V2/V3 版本与 `--milestone`；
- 事实核查输出统一 schema：`id/chapter/claim/v2_status/conclusion/source_tier/source_url/page/confidence/action/notes`。

### 6.2 `word-revision`

- run 级 splice（保图片/脚注/超链接/书签/域）；
- 对象白名单 + 前后计数；
- 支持批注注入/清理；
- 支持超链接内 run；
- 支持 `--author`、`--scrub-metadata`；
- 修复 SKILL.md 中工具路径错误。

### 6.3 `word-comment-annotator`

- 增加 `clean` 模式：删 F-编号、外部文件、A/B 术语、章节汇总；
- 增加“空批注自动删除”；
- 增加“批注内容只留请核实项”模板；
- 增加批注锚点/数量校验；
- 支持脚注/文本框/超链接内锚点。

### 6.4 新增脚本归属（决策 2026-12-03：不建 shared/ 层）

实测 install.py 只 `copytree(skills/<名>)`，不携带 shared/ 模块，放 `shared/scripts/` 的脚本装到目标机
必然 import 失败。落法：**写回类只在 word-revision 一份**，只读审计随使用技能自带（本技能为主），
跨技能调用用 resolver 解析已安装路径。下表按此标归属（原建议的"通用脚本"拆为两类）：

| 脚本 | 功能 | 归属 |
|---|---|---|
| `docx_inventory.py` | 段落/表格/图/媒体/脚注/批注/修订/关系计数 | 本技能（只读） |
| `docx_metadata_scrub.py` | 清 docProps/people/w:author/w:initials | paper-review `sanitize_docx.py`（本技能调用） |
| `docx_comment_audit.py` | 批注数量/锚点/内容清理 | 审计→本技能；注入/删除→word-revision |
| `docx_caption_audit.py` | 正文题注 vs 图/表目录 vs 交叉引用 | paper-review `caption_audit.py`（本技能调用） |
| `docx_link_audit.py` | URL 可达性 + 标题/关键词核对 | 本技能（只读） |
| `docx_accept_revisions.py` | 生成 clean 副本（保留批注） | word-revision（写回） |
| `docx_version_compare.py` | V1/V2/V3 文本/对象 diff | 本技能（只读） |
| `docx_milestone.py` | 里程碑复制 + MANIFEST + 清理 | word-revision（写回） |

---

## 7. 建议的技能目录（决策 2026-12-03 后的落法）

```
skills/book-manuscript-overhaul/
├── SKILL.md
├── scripts/
│   ├── docx_inventory.py       ← 只读：baseline 全量计数 + 段落 ID 清单
│   ├── docx_comment_audit.py   ← 只读审计；注入/清理调 word-revision
│   ├── docx_link_audit.py      ← 只读：可达性 + 内容抽样
│   ├── docx_version_compare.py ← 只读：V1/V2/V3 文本/对象 diff
│   └── skill_resolver.py       ← 解析 word-revision / paper-review 已安装路径
├── references/
│   ├── fact-ledger-schema.md   ← 引用 paper-review 的 schema（同一格式，不另立）
│   ├── comment-style.md
│   ├── caption-numbering.md
│   ├── reference-gb7714.md
│   └── delivery-checklist.md
└── assets/
    └── manuscript-audit-template.md
```

写回类脚本（`docx_accept_revisions.py`、`docx_milestone.py`、批注注入/清理）在
`skills/word-revision/scripts/`；元数据清理与题注审计在 `skills/paper-review/scripts/`
（`sanitize_docx.py`、`caption_audit.py`），本技能经 resolver 调用。

---

## 8. 回归夹具建议

至少准备 3 个 DOCX：

1. **纯文本**：段落、标题、脚注；
2. **含对象**：图片、表格、超链接、书签、交叉引用域、批注；
3. **病态**：SEQ 域 + 字面题注混用、重复图号、合并题注、脚注内 URL、文本框。

每个夹具验证：

- 对象计数前后一致；
- 修订可见/可接受/可拒绝；
- 批注锚点一致；
- 元数据清空后 Word 可打开；
- 图/表目录与正文题注一致。

---

## 9. 本案例未完成项（供技能设计参考）

- 第7/8章 113 张参数表未逐格核实（已写入 P4-2a 后续专项）；
- 2,134 条术语候选未全部合并；
- 125 条文献↔正文映射未建立；
- 308 张图片未逐张核对图题；
- 第1/4/8/9/12章 B 级润色只做定向修改，未全章逐段；
- 231 条 unverifiable、108 条 flagged 仅保留+批注。

这些不是技能“失败”，而是说明新技能必须把“机械项/编辑项/作者项”分开，并给每类定义完成判据。

---

## 10. 结论

建议 skills-maker 新增 `book-manuscript-overhaul`，优先实现：

1. `docx_inventory` + `docx_metadata_scrub` + `docx_comment_audit`；
2. 正文题注/目录/引用三方校验；
3. 事实台账 schema + 三态回填；
4. 批注“只留请核实项”清理器；
5. 里程碑/临时文件管理；
6. 链接可达性 + 内容抽样；
7. 版本命名与 V1/V2/V3 流转。

现有 `word-revision` 的 run 级 splice、对象保护、批注注入/清理应作为共用底座，不建议再单独造一套 Word 编辑层。