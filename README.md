# skills-maker

Claude Code 自定义技能开发与发布工作空间。

## 技能列表

| 技能 | 版本 | 说明 |
|------|------|------|
| **lit-research** | 1.0.1 | 文献调研：deep-research 检索 → 查新 → 下载提取 → 建卡 → 去AI化 → 验证入库 |
| **paper-review** | 2.2.1 | 论文审查：七席合并面板（含数值审计专席）→ 去AI多智能体研讨 → 合并报告 → 修改执行 → 收敛循环；v2.1 扁平目录（每篇论文一目录 + 工程根 INDEX.md）、PDF 全文提取、阶段产物完整性门禁、交付后同轮追加对账；v2.2 新增 DOCX 元数据预清理、中文规范检查（GB 标准依据）、事实台账、图/表题注三方审计、书稿整备模式（--manuscript）；支持稿件类型准则绑定、多版本复审、专家意见对账、三轨定位、RESUME 续跑 |
| **word-revision** | 3.1.0 | Word 修订与批注写回（Track Changes）：run 级 splice 只改目标文本，保图片/脚注/超链接/书签/交叉引用域/批注锚点；含对象段落自动跳过转人工；对象计数门禁 + dry-run/回滚；批注注入/删除/审计/清理（整段锚定） |
| **book-manuscript-overhaul** | 0.1.0 | 长篇中文书稿出版前整备：基线盘点 → 规则 → 逐章整备（事实台账/术语/图表/引注/批注）→ 全局收口 → 交付；里程碑与 MANIFEST、链接/版本对比、完成判据三分（机械/编辑/作者） |
| **p-codec** | 1.0.0 | 8 位编号 + 3 位字母的 p 编码：p 是 0–17575 的整数；单条/批量正向、单条/批量反向、换密码；GUI 主密码、全模式自校验 |

## 安装

### 方法一：从 GitHub 安装（推荐）

```bash
git clone https://github.com/<your-username>/skills-maker.git
cd skills-maker
python install.py install lit-research
python install.py install paper-review
python install.py install word-revision
python install.py install book-manuscript-overhaul
python install.py install p-codec
```

### 方法二：开发模式（符号链接）

```bash
python install.py link lit-research   # 修改即时生效
python install.py list                 # 查看状态
```

安装后重启 Claude Code，技能即可通过 `/lit-research`、`/paper-review`、`/word-revision`、
`/book-manuscript-overhaul` 或 `/p-codec` 调用。

> 在新机器上同步工作空间与安装技能，见 [docs/SYNC-GUIDE.md](docs/SYNC-GUIDE.md)。

## 使用方法

### lit-research（文献调研）

```
/lit-research 数字孪生在军事训练中的应用 --max-papers 8
```

流程：deep-research 检索 → 本地查新 → 用户选择 → 下载提取 → 质量评分 → 建卡 → 去AI化 → 验证 → 入库

### paper-review（论文审查）

```
/paper-review 论文.md --doctype full-paper        # 完整论文（类型必声明，缺失会询问）
/paper-review 论文.pdf --doctype thesis           # PDF 稿：extract_pdf.py 全文提取（页标记/图表题/参考文献）
/paper-review 论文.md --quick                     # 快速模式（S1+S6 两席）
/paper-review 论文.md --focus de-ai               # 仅去AI审查（panel=仅面板）
/paper-review 论文.md --no-fix                    # 仅报告不修改
/paper-review 论文.md --source tex目录            # 源位置三轨定位（tex/docx/pdf）
/paper-review draft-v2.md --re-review --response response-v2.md   # 核验式复审
/paper-review 论文.md --expert-comments 专家意见.md               # 专家意见对账（md/docx；交付后可同轮追加，产出 reports/rN-综合审阅意见.md）
/paper-review 书稿.docx --manuscript --milestone p4-0-20261203    # 书稿整备模式（元数据预清理/事实台账/题注审计/批注工作流）
```

流程：Step 0（doctype 绑定/转换审计/引文 lint/成本预估）→ 七席面板（独立审查→讨论撤回→编辑综合）→ 去AI研讨（四代理审计→交叉质询→终裁）→ 合并报告 → 修改执行 → 收敛循环

工作空间采用 v2.1 扁平结构（工程根 `INDEX.md` + 每篇论文一目录，论文目录内自带 `draft/`、`reports/`、`.review/`）。存量 `papers/`+`output/` 工作空间用迁移脚本升级（缺省 dry-run，人工判定项只列不猜）：

```bash
python ~/.claude/skills/paper-review/scripts/migrate_layout.py --root <工作空间根>   # 预演
python ~/.claude/skills/paper-review/scripts/migrate_layout.py --root <工作空间根> --apply
```

迁移参数、待确认项处置与下游校验清单详见 [skills/paper-review/references/v21-migration-notes.md](skills/paper-review/references/v21-migration-notes.md)。

### word-revision（Word 修订写回）

```
/word-revision 报告.docx            # 说明修改要求；写回走 docx_revise.py
```

流程：`docx_revise.py --list-paragraphs` 生成 1:1 段落清单 → 编辑清单 `edits.json` →
`--dry-run` 预演（applied/manual/ambiguous）→ 应用（run 级 splice + 对象计数门禁）→
Word 打开人工校验（Revisions.Count/Comments.Count/对象数）。含图片/脚注/超链接/书签/域/
批注锚点/既有修订的段落自动跳过并列入 manual，不在自动流程中改写。

### book-manuscript-overhaul（书稿整备）

```
/book-manuscript-overhaul 书稿.docx
```

流程：Phase 0 基线（docx_inventory + 里程碑 SHA-256）→ Phase 1 规则（规范清单/术语卡/
事实台账）→ Phase 2 逐章整备（事实核查→术语→图表题→引注→文字→批注→台账）→
Phase 3 全局收口（图表重编号/目录/参考文献/元数据）→ Phase 4 交付（留痕稿 + MANIFEST）。
写回经 word-revision（修订/批注），审计经 paper-review（sanitize/style/fact/caption）。

### p-codec（11 位编码）

```
/p-codec 07010148 177                 # 单条正向：8 位编号 + p
/p-codec 07010148YTO                  # 单条反向：11 位编码
/p-codec 批量编码 新标本.xlsx          # 批量正向（表头 编号 / p）
/p-codec 批量解码 台账.xlsx            # 批量反向（编码列 编码）
/p-codec 换密码 台账.xlsx              # 换密码
```

流程：GUI 输入主密码（可留空）→ 编码/解码/换码 → 强制自校验 → 输出新文件。
批量正向默认只识别 `p` / `P` 列，可用 `--p-col` 指定其他列。

交接说明见 [docs/handoff-20261205-p-codec.md](docs/handoff-20261205-p-codec.md)。

## 测试

```bash
python tests/test_p_codec/test_p_codec.py                  # p-codec（9 用例）
# paper-review（19 文件 317 用例，逐文件运行；一次性 unittest discover 汇总跑会因
# 测试模块重复包装 sys.stdout 在解释器收尾崩溃，属存量问题）
python tests/test_paper_review/test_setup_env_v2.py           # doctype/轮次/护栏/预估/扁平结构（31）
python tests/test_paper_review/test_merge_findings_v2.py      # 合并完整性/双口径（15）
python tests/test_paper_review/test_merge_findings.py         # v1 兼容回归（7）
python tests/test_paper_review/test_anchor_map.py             # 三轨定位/二进制 PDF/fill 完整性（21）
python tests/test_paper_review/test_build_anchor_requests.py  # merged → 锚点请求（14）
python tests/test_paper_review/test_resume.py                 # RESUME 续跑（20）
python tests/test_paper_review/test_diff_scope.py             # 版本 diff 分域（13）
python tests/test_paper_review/test_conversion_audit.py       # 转换审计 + 源侧计数回填（21）
python tests/test_paper_review/test_numeric_checks.py         # S7 数值检查库（17）
python tests/test_paper_review/test_bib_lint.py               # 引文 lint（10）
python tests/test_paper_review/test_expert_reconcile.py       # 专家对账 + 交付后同轮追加（36）
python tests/test_paper_review/test_validate_report.py        # 交付前机器校验（21）
python tests/test_paper_review/test_check_artifacts.py        # 产物完整性门禁（12）
python tests/test_paper_review/test_extract_pdf.py            # PDF 全文提取（25，需 PyMuPDF）
python tests/test_paper_review/test_sanitize_docx.py          # DOCX 元数据预清理（12）
python tests/test_paper_review/test_style_lint.py             # 中文规范检查（7）
python tests/test_paper_review/test_fact_ledger.py            # 事实台账（13）
python tests/test_paper_review/test_caption_audit.py          # 题注三方审计（7）
python tests/test_paper_review/test_migrate_layout.py         # 存量迁移 dry-run/apply/幂等/回滚（24）
python tests/test_paper_review/test_migrate_rounds.py         # 轮次迁移（11）
python tests/test_paper_review/test_docs_cli_consistency.py   # 守卫：SKILL/CLI 一致性（10）
python tests/test_paper_review/test_referenced_files_exist.py # 守卫：引用路径存在性（5）
python tests/test_paper_review/test_skill_invocation.py       # 阶段5 技能调用名（4）
python tests/test_word_revision/test_docx_revise.py           # 修订引擎：splice/对象保护/计数门禁/回滚（18）
python tests/test_word_revision/test_docx_comments.py         # 批注注入/删除/审计/清理（8）
python tests/test_word_revision/test_docx_counts.py           # DOCX 对象计数（6）
python tests/test_book_manuscript/test_book_scripts.py        # 书稿整备脚本（8）
python tests/test_lit_research/test_extract_pdf.py            # PDF 页标记（需 PyMuPDF）
```

## 依赖

- Python 3.8+
- PyMuPDF (`pip install pymupdf`)
- requests (`pip install requests`)
- python-docx、lxml（word-revision：`pip install python-docx lxml`）
- openpyxl（p-codec 批量 xlsx：`pip install openpyxl`）
- openpyxl（p-codec 批量 Excel；单条/CSV 不需要）
- tkinter（p-codec GUI 密码框；Python 自带）
- Claude Code（含 ARS 插件用于同行评审）

## 项目结构

```
skills/                  技能目录
  lit-research/          文献调研技能
    SKILL.md             流程编排
    scripts/             Python 脚本（6个）
    references/          可替换模板（4个）
  paper-review/          论文审查技能
    SKILL.md             流程编排
    scripts/             Python 脚本（21个 + numeric_checks/ 检查库）
    references/          可替换模板（13个：七席章程/研讨协议/doctype准则/复审协议/规范清单/v2.1 移交说明等）
    templates/           报告与谱系模板（final-report.md / chain.md）
  word-revision/         Word 修订写回技能
    SKILL.md             流程编排
    scripts/             docx_revise.py（引擎）/ docx_comments.py（批注）/ docx_counts.py / word_revision_tool.py（legacy）
    references/          editing-model.md（段落 ID/编辑 schema/对象保护清单）
  book-manuscript-overhaul/  书稿整备技能
    SKILL.md             阶段/门禁/完成判据
    scripts/             inventory / link_audit / version_compare / milestone / skill_resolver
    references/          caption-numbering / reference-gb7714 / delivery-checklist 等
  p-codec/               11 位编码技能
    SKILL.md             流程编排
    scripts/             p_codec.py + 快捷入口
    references/          usage / algorithm / test-vectors
shared/scripts/          共享模块
install.py               安装工具
tests/                   测试用例
docs/                    文档
CHANGELOG.md             变更日志
```

## 自定义

每个技能的 `references/` 目录包含可替换模板：
- **card-template.md** — 卡片格式模板，按项目需求定制
- **quality-rubric.md** — 评分标准，可调整维度和权重
- **panel-roles.md** — 七席面板章程，可增减席位或调整检查清单
- **doctype-criteria.md** — 稿件类型准则（机器版在 setup_env.py，两处需同步）

替换这些文件即可适配不同项目，无需修改核心流程。

## 许可证

MIT
