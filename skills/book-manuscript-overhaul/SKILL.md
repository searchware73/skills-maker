---
name: book-manuscript-overhaul
version: 0.1.0
description: |
  长篇中文书稿/专著出版前整备技能：面向 10 万字以上、图文表混排、已有修订/批注的
  DOCX 书稿，按「基线 → 规则 → 逐章整备 → 全局收口 → 交付」工程化推进。覆盖
  事实台账、术语/标点、图表编号与目录、参考文献、批注工程、元数据清理、里程碑与
  交付打包。不是论文同行评审、不是修订工具、不是代写。触发条件：用户说
  "书稿整备"、"出版前整备"、"专著整备"、"书稿清理"、"长篇书稿"、"整备这本书"等。
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - Grep
  - Glob
  - Skill
  - Workflow
  - AskUserQuestion
---

# book-manuscript-overhaul — 书稿整备（v0.1.0）

## 定位与边界

- **是**：事实、术语、编号、图表、引注、图片、元数据、交付的工程化整备流程。
- **不是**：同行评审（用 paper-review）、单纯 Word 修订（用 word-revision）、代写/重著。
- **写回单写者**：DOCX 正文修订/批注只经 word-revision（脚本经 resolver 调用）；
  本技能只做只读盘点、链接/版本对比、里程碑文件管理。
- **只读 V1**：原稿 V1 永不修改；V2 整备留痕；V3 作者回稿；final 定稿。

## 依赖

| 技能 | 用途 | 解析 |
|---|---|---|
| word-revision ≥ 3.1 | 修订（docx_revise）/批注（docx_comments）/对象计数（docx_counts） | `WORD_REVISION_DIR` → `~/.claude/skills/word-revision/scripts` |
| paper-review ≥ 2.2 | sanitize_docx / style_lint / fact_ledger / caption_audit / bib_lint | `PAPER_REVIEW_DIR` → `~/.claude/skills/paper-review/scripts` |
| ARS 插件（可选） | 审稿/引文核查辅助 | — |

缺失时脚本明确报错并给安装指引（`install.py install <skill>`）。

## 阶段与门禁

### Phase 0 基线（G0）

1. `docx_inventory.py --docx <V1> --output baseline.md` 记录段落/表格/图/媒体/脚注/
   批注/修订/关系计数。
2. `docx_milestone.py --src <V1> --root milestone --name v1-<日期>` 复制 V1 + MANIFEST（SHA-256）。
**G0**：Word 可打开；计数与 SHA-256 已记录。

### Phase 1 规则与工具（G1）

- 以 paper-review 的 `references/standards-checklist.md` 为规范依据，生成项目级
  `style-sheet.md`（例外与出版社要求）与 `term-bank.md`（术语核查卡）；
- 事实候选抽取后**立即**建 `fact-ledger.csv`（paper-review `fact_ledger.py init/import`）；
- 规则文件冻结 v1.0 并记 hash；小样试改通过（对象计数不变）。
**G1**：规则文件齐全；样例试改通过；计数不变。

### Phase 2 逐章整备（G2）

每章固定流水线：

```
事实核查 → 术语/标点 → 去匿名化 → 图表题/局部编号
→ 章内交叉引用 → 文字缺陷修复 →（叙事章）润色
→ 待核项批注 → 台账/校验 → 章末报告
```

- 确认项改正文（word-revision `docx_revise.py`，先行 `--dry-run`）；
- 待核项**不删不改**，加批注（`docx_comments.py add`），只写「请核实：…」
  （参考 paper-review `references/comment-style.md`）；
- 每章末：`docx_counts.py` 计数对比 + 旧串复扫为 0 + 台账逐条回填。
**G2**：每章有「已改/已批注/未核」台账；旧串复扫 0；对象计数不变。

### Phase 3 全局收口（G3）

- 图/表统一重编号（正文题注为唯一编号源；目录由正文生成）；
- 目录/缩略语/图目录/表目录；
- 参考文献/脚注/URL（paper-review `bib_lint.py` + `docx_link_audit.py`）；
- 事实台账复核（`fact_ledger.py validate --require-complete`）；
- 敏感信息/元数据终检（paper-review `sanitize_docx.py scan/verify`）；
- 题注三方校验（paper-review `caption_audit.py`）。
**G3**：正文题注数 = 目录条数；编号连续；交叉引用全部可解析；批注锚点一致。

### Phase 4 交付（G4）

- **P4-1a 留痕稿**：清 docProps/people/w:author/w:initials（sanitize 元数据范围）；
  对象/锚点/敏感/路径检查；`docx_milestone.py` 里程碑 + 交付清单。
- **P4-1b 作者回稿后最终复核**：目录/页码/图表目录/交叉引用/参考文献；PDF 抽页；
  定稿版本。
**G4**：连续两轮零新增 A/B 问题；所有 C 类有作者确认。

## 版本命名（强制）

- `book.<日期>-v2.docx`（V2 里程碑）、`book.<日期>-v2-<阶段>.docx`（交付留痕）、
  `v3/book.<回稿日期>-v3.docx`、`v3/final/book.<定稿日期>-v3-final.docx`。
- 禁止 `final-final`、`new`、`最新`；里程碑 `--name` 统一「阶段-日期」。

## 完成判据（机械项 / 编辑项 / 作者项）

| 类型 | 完成判据 |
|---|---|
| 机械项 | 数量/零残留/可复扫（如旧串复扫 0、计数不变、台账 validate 通过） |
| 编辑项 | 逐段清单 + 抽样确认 + 作者确认比例 |
| 作者项 | 批注/待核清单列明，**不计入已完成** |

## 脚本

| 脚本 | 用途 |
|---|---|
| `scripts/skill_resolver.py` | 解析 word-revision / paper-review 已安装脚本目录（环境变量优先） |
| `scripts/docx_inventory.py` | 基线盘点：对象计数（复用 docx_counts）+ 非空段落清单（`document:N`） |
| `scripts/docx_link_audit.py` | 链接清单；`--online` 可达性（403/超时=unverified 不判死）；`--check-content` 标题提示 |
| `scripts/docx_version_compare.py` | 版本对比：对象计数变化（硬信号）+ 段落 diff 统计与示例 |
| `scripts/docx_milestone.py` | 里程碑复制 + MANIFEST.json（SHA-256/计数/时间） |

写回类（修订/批注/接受修订）调用 word-revision；本技能不复制其代码。

## 纪律

1. V1 只读；每次写回前 `--dry-run`，写回后计数校验。
2. 每阶段只留一个里程碑；中间稿放 `preview/` 并在阶段末删除；过程 CSV 压缩归档。
3. Word COM 仅人工复核用；未正常 Quit 会残留 WINWORD.EXE 导致替换失败；
   优先 OOXML 直改（word-revision）。
4. 批注禁止内部编号/文件路径/来源分级/章节汇总（交付前 `docx_comments.py audit`）。
5. 事实核查按章/≤70 条拆分；联网核查设超时，失败降级本地对账 + unverifiable，不臆造。
6. 链接 403/超时不判死；HTTP 200 ≠ 内容正确（内容层抽样人工核）。

## 失败回退

- 脚本 exit 1：按 stderr 修正输入；resolver 报缺失 → 安装对应技能或设环境变量。
- 计数变化（word-revision exit 3）：不绕过门禁，转人工/Word COM。
- Word 打不开：用里程碑 MANIFEST 对应的上一步副本回滚；不交付未通过 Word 打开验证的文件。