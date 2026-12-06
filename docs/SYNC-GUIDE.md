# 新机器同步与安装指南

> 适用场景：在另一台笔记本（或重装系统后的机器）上同步 skills-maker 工作空间，
> 并安装/更新仓库内各技能。
> 最后核对：2026-12-05（对应 paper-review v2.2.1 / lit-research v1.0.1 / word-revision v3.1.0 /
> book-manuscript-overhaul v0.1.0 / p-codec v1.0.0，标签 `paper-review-v2.2.0` / `word-revision-v3.1.0` /
> `book-manuscript-overhaul-v0.1.0`）。

---

## 1. 前置条件

新机器上需具备：

| 项目 | 要求 | 检查命令 |
|------|------|---------|
| Git | 任意较新版本 | `git --version` |
| Python | 3.8+ | `python --version` |
| Python 依赖 | PyMuPDF、requests、python-docx、lxml、openpyxl（p-codec 批量 xlsx） | `pip install pymupdf requests python-docx lxml openpyxl` |
| Claude Code | 可正常启动 | — |
| GitHub 凭证 | 能访问 `searchware73/skills-maker` | `git ls-remote https://github.com/searchware73/skills-maker.git` |

## 2. 同步工作空间

**首次（新机器无仓库）：**

```bash
git clone https://github.com/searchware73/skills-maker.git
cd skills-maker
```

**更新（已有旧克隆）：**

```bash
cd skills-maker
git checkout main
git pull origin main        # 拉取最新提交
git describe --tags         # 可选：确认版本标签，如 v2.1.0
```

## 3. 安装五个技能

```bash
python install.py install lit-research
python install.py install paper-review
python install.py install word-revision
python install.py install book-manuscript-overhaul
python install.py install p-codec
python install.py list      # 验证：五个都应显示 [已安装]
```

- 安装目标目录：`~/.claude/skills/`（Windows 为 `C:\Users\<用户名>\.claude\skills\`）
- 已存在旧版本时会提示覆盖，直接覆盖即可

**开发模式（可选）**——若在新机器上继续开发技能，改用符号链接，仓库改动即时生效：

```bash
python install.py link lit-research
python install.py link paper-review
python install.py link word-revision
python install.py link book-manuscript-overhaul
python install.py link p-codec
```

> 注意：Windows 符号链接需开启「开发者模式」或以管理员运行；失败则退回 `install` 模式。

## 4. 安装外部依赖技能（⚠️ 容易漏，必查）

以下依赖**不在本仓库中**，需单独安装到 `~/.claude/skills/`（或按插件方式安装）：

| 依赖 | 被谁使用 | 必需性 |
|------|---------|--------|
| `stop-slop` | 两者去AI化阶段 | 必需 |
| `academic-humanizer` | 两者去AI化阶段 | 必需 |
| `humanize-writing` | 两者去AI化阶段 | 必需 |
| `humanizer-zh` | paper-review 阶段2 | 必需 |
| `deep-research` | lit-research Step 2 | 必需 |
| ARS 插件（含 `academic-paper-reviewer` 技能） | paper-review 阶段5 评审复查 | 必需 |

> `word-revision` 自 v3.0.0 起由本仓库管理（`python install.py install word-revision`），
> 不再作为外部依赖单独拷贝。
> `book-manuscript-overhaul` 依赖 `word-revision`（写回）与 `paper-review`（审计），
> 安装顺序：paper-review → word-revision → book-manuscript-overhaul。

最简办法：从旧机器整体拷贝 `~/.claude/skills/` 下对应目录 + ARS 插件配置。

## 5. 验证

1. **重启 Claude Code**（技能列表仅在启动时加载）
2. 输入 `/`，确认能看到 `lit-research`、`paper-review`、`p-codec`
3. 跑仓库自带测试确认脚本环境正常（应全部 OK）：

```bash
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
python tests/test_p_codec/test_p_codec.py                    # p-codec（9 用例）
```

4. 抽查安装副本与仓库一致：

```bash
diff -rq skills/paper-review ~/.claude/skills/paper-review
diff -rq skills/lit-research ~/.claude/skills/lit-research
diff -rq skills/p-codec ~/.claude/skills/p-codec
```

## 6. 日常双向同步习惯

- **开发机改完**：更新版本号（SKILL.md frontmatter）与 CHANGELOG.md →
  `git commit` → `git push` → 本机 `python install.py install <skill>`
- **其他机器更新**：`git pull` → `python install.py install <skill>` → 重启 Claude Code

**铁律：仓库是唯一权威源。** 两台机器的 `~/.claude/skills/` 只通过 `install.py`
从仓库同步；不要直接编辑安装目录里的副本（下次 install 会被覆盖，改动丢失）。

## 7. 常见问题

| 症状 | 原因与处理 |
|------|-----------|
| `/` 里看不到技能 | 未重启 Claude Code；或 SKILL.md frontmatter 损坏（`name` 须与目录名一致） |
| 脚本输出中文乱码 | Windows GBK 环境；脚本已内置 UTF-8 reconfigure，若仍乱码检查终端编码 |
| `extract_pdf.py` 报缺少依赖 | `pip install pymupdf requests` |
| `link` 模式报权限错误 | Windows 开启开发者模式或用管理员终端；或改用 `install` |
| paper-review 阶段5 复查失败 | ARS 插件未装或技能名不匹配；技能会提示降级（自行按 checklist 评审），最终报告注明 |
| pull 后技能行为没变 | 忘了重新 `install`（复制模式下安装副本不会自动更新） |
