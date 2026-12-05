# CHANGELOG

## 2026-12-05 — p-codec v1.0.0（新技能）

> 来源：`d:/WS/sundry/tools/p_codec/`，按 skills-maker 结构迁入 `skills/p-codec/`。

- **新技能**：`skills/p-codec/`（SKILL.md v1.0.0）——8 位编号 + 3 位字母的 p 编码；
  p 是 0–17575 的整数；支持单条/批量正向、单条/批量反向、换密码。
- **脚本**：`scripts/p_codec.py`（16 位 Feistel，10 轮，HMAC-SHA256 + cycle-walking；
  3 位 26 进制字母）；`p_codec` / `p_codec.cmd` 快捷入口。
- **安全与校验**：主密码通过 GUI 密码框输入，可为空；所有模式强制自校验；
  批量使用临时文件 + 回读校验 + 原子替换；失败自动清理，错误摘要不含编码/p/密码。
- **便利性**：`--help` 带示例；支持 `p_codec 8位编号 p` 与 `p_codec 11位编码`；
  批量正向默认只识别 `p` / `P` 列。
- **测试**：`tests/test_p_codec/test_p_codec.py`（9 用例）；`--selftest` 穷举 17,576 值 PASS。
- **文档**：`references/usage.md`、`algorithm.md`、`test-vectors.md`；
  `docs/handoff-20261205-p-codec.md`。

## 2026-12-03 — paper-review v2.2.1（sanitize 路径误判修复 + 真实稿冒烟）

> 来源：HM书稿-2026 真实稿（132 MB）冒烟测试发现——`https://` 中的 `s:/`
> 被盘符正则误判为本地路径：74 个外部链接被标成 external-local、URL 型
> 图片 descr 将被误清。

- **修复 `looks_like_path`**：URL（任意 `scheme://`）直接判为非本地路径；
  盘符匹配加前置负向环视（前面不得紧跟字母）；UNC 与 Unix 目录规则不变。
- **回归测试**：+2（URL 型 descr 不标 xml-attr；https 外部关系不标 external-local），
  sanitize_docx 共 14 用例。
- **真实稿冒烟（HM书稿-2026 V1 副本，132 MB）**：
  - sanitize scan：0 泄漏（修复前误报 76 项）；
  - docx_inventory：media 330 / drawing 311 / tables 153 / footnotes 274 /
    comments 2 / ext_rels 74；8886 段（1420 个纯文本可编辑段）；
  - docx_revise：dry-run applied 1 / complete；实际应用 5.7 s，计数前后一致，
    `verified=true`；
  - docx_comments：add 1 条 → 3 条批注、锚点 3/3、无问题；
  - **Word COM 校验**：in 0 修订/2 批注 → out-rev 1 修订/2 批注 →
    out-comment 0 修订/3 批注；表格 153、InlineShapes 331、脚注 274 三文件一致。
- 发版：tag `paper-review-v2.2.1`。

## 2026-12-03 — book-manuscript-overhaul v0.1.0（新技能）

> 来源：`docs/handoff-20261128-book-manuscript-overhaul.md`（HM书稿-2026 案例，
> 55.5 万字/137 MB/330 媒体/274 脚注/8,131 修订/277 批注）。按升级计划 V3 实施。

- **新技能**：`skills/book-manuscript-overhaul/`（SKILL.md v0.1.0）——长篇中文书稿
  出版前整备：Phase 0 基线 → Phase 1 规则 → Phase 2 逐章整备 → Phase 3 全局收口 →
  Phase 4 交付；门禁 G0–G4；机械项/编辑项/作者项三分与完成判据；日期+版本+阶段命名；
  里程碑与临时文件纪律（每阶段只留一个里程碑）。
- **脚本（用户可见）**：`docx_inventory.py`（基线计数+段落清单）、`docx_link_audit.py`
  （链接清单；--online 可达性，403/超时=unverified 不判死；--check-content 标题提示）、
  `docx_version_compare.py`（对象计数变化+段落 diff）、`docx_milestone.py`
  （复制+SHA-256 MANIFEST）、`skill_resolver.py`（跨技能脚本定位，环境变量优先）。
- **复用**：写回经 word-revision（docx_revise/docx_comments/docx_counts）；审计经
  paper-review（sanitize_docx/style_lint/fact_ledger/caption_audit/bib_lint）；
  不复制代码，不建 shared/ 层。
- **references**：caption-numbering / reference-gb7714 / delivery-checklist /
  fact-ledger-schema（引用 paper-review）/ comment-style（引用 paper-review）。
- **测试**：`tests/test_book_manuscript/test_book_scripts.py` 8 用例。
- 发版：tag `book-manuscript-overhaul-v0.1.0`；README/SYNC-GUIDE 技能表与依赖同步。

## 2026-12-03 — word-revision v3.1.0（批注模式）

> 来源：`docs/handoff-20261124-word-revision-improvements.md` §6.3/§8（HM书稿案例：
> 29 条待核批注、删除旧批注 39，Word `Comments.Count=30` 验证通过）。

- **新增 `scripts/docx_comments.py`（用户可见）**：`add`（按 0 基段落索引注入整段批注，
  自动创建 comments 部件/关系/内容类型；pStyle af5 + annotationRef）、`delete`
  （删 comment + 锚点；只匹配 comment* 标签，同 id 脚注引用不受影响；保留
  commentsIds/Extended/Extensible 条目）、`audit`（批注数/锚点 1:1/内部术语扫描，
  问题 exit 3）、`clean`（删空批注；`--delete-flagged` 删内部术语批注并报告原因）。
- **SKILL.md**：新增「批注模式（v3.1.0）」六步工作流（清单→comments.json→add→audit→clean→
  Word 校验）与脚本表；已知限制更新（跨容器段落仍转人工，批注可正常注入）。
- **测试**：新增 `test_docx_comments.py` 8 用例（add/audit/delete 同 id 脚注保护/
  clean/孤立锚点 exit 3）。
- 发版：tag `word-revision-v3.1.0`。

## 2026-12-03 — paper-review v2.2.0（规范检查 / DOCX 预清理 / 事实台账 / 题注审计 / 书稿模式）

> 来源：paper-reviewer 交接（`docs/handoff-20261123/24/28`、`docs/paper-review-v2.2-standards.md`），
> 按升级计划 V2 实施（`docs/skill-upgrade-plan-20261203.md`）。

- **sanitize_docx.py（Step 0.0b，用户可见）**：DOCX 敏感信息/作者元数据预清理——
  scan/clean/verify；图片 alt 盘符路径、docProps 作者、批注作者、people.xml、
  JPEG EXIF/XMP/COM、PNG tEXt/eXIf；**只动元数据、不动 w:t**；像素 SHA-256 门禁
  （JPEG 顶层 SOS、PNG IDAT）；EXIF Orientation≠1 跳过；同盘原子写回；备份默认生成
  （`--no-backup` 仅敏感清理用）；`--keep-image-credits` 保留第三方署名。
- **style_lint.py（Step 0.4b，用户可见）**：中文规范确定性检查——S1 标点（半角标点/
  直引号/ASCII 省略号/破折号/书名号嵌套）、S2 数字（两位年份/范围连接号）、
  S3 中英混排空格、S5 单位空格；规则 ID 带 GB/T 15834、GB/T 15835、CY/T 154、
  GB 3100 条款依据；输出 JSON + markdown。
- **规范资源政策（决策 2026-12-03）**：标准原文不入公开仓库；新增
  `references/standards/fetch_standards.py`（check/from-dir/download，SHA-256 还原）；
  `references/standards-checklist.md` 为操作清单（S1–S17，含术语核查卡与双来源规则）。
- **fact_ledger.py（Step 0.3b，用户可见）**：事实台账 init/import/set/report/validate；
  候选抽取后立即建行；空台账或全部 pending 校验失败；schema 见
  `references/fact-ledger-schema.md`（来源分级 A/B/C、完成判据、反模式）。
- **caption_audit.py（Step 0.4c，用户可见）**：图/表题注三方审计——正文题注 vs
  图/表目录 vs 交叉引用（REF→书签）；重号/断档/SEQ 域与字面混用/失效引用告警。
- **书稿整备模式（用户可见）**：`setup_env.py --manuscript/--milestone`（记入
  config/result）；SKILL 新增「书稿整备模式」节：0.0b→0.3b→0.4b→0.4c 固定顺序、
  待核项不删不改只加批注、`validate --require-complete` 把关、V1/V2/V3+日期命名；
  批注风格见 `references/comment-style.md`（只写「请核实」，禁内部编号/路径/分级）。
- **测试**：新增 sanitize_docx 12 / style_lint 7 / fact_ledger 13 / caption_audit 7 /
  setup_env +2 = 41；全套 **391 用例全绿**（paper-review 23 文件 366 + word-revision 24 +
  lit-research 1）。
- 发版：tag `paper-review-v2.2.0`；README/SYNC-GUIDE/移交说明（v2.2 增量节）同步。

## 2026-12-03 — word-revision v3.0.0（纳管 + 安全修订引擎，P0+P1）

> 来源：`docs/handoff-20261124-word-revision-improvements.md`（HM书稿-2026 实测：
> 原工具会清空含图片/脚注/超链接/书签/域/批注锚点的段落，不能直接运行）。
> 按升级计划 V1 实施（`docs/skill-upgrade-plan-20261203.md`）。

- **技能纳管（用户可见）**：`~/.claude/skills/word-revision`（用户自撰，无第三方许可顾虑）
  纳入本仓库 `skills/word-revision/` 作为唯一权威源；`install.py install word-revision` 安装。
- **新增 `scripts/docx_revise.py` 引擎（用户可见）**：run 级 splice——公共前后缀保留原 run
  与 `rPr`，仅变更段包 `w:del`/`w:ins`；`--list-paragraphs` 输出 `容器:序号` 段落 ID
  （document/header/footer/footnotes）与 `w14:paraId`；`--edits` 结构化清单 +
  `--old-text/--new-text` 简式；`--dry-run`、`--report`、`--rollback`；
  稳定递增修订 ID、`--author`；`old` 不一致记 ambiguous 不猜改；含对象/域/锚点/非文本/
  既有修订段落记 manual 跳过；应用前后 media/drawing/tables/footnotes/comments/ext_rels
  计数门禁（不一致 exit 3 不写回）；同盘原子写入、源文件只读。
- **新增 `scripts/docx_counts.py`（用户可见）**：DOCX 对象计数（zipfile 直读，不整份加载），
  供引擎门禁与外部基线盘点。
- **legacy 补丁（`word_revision_tool.py`）**：未改段落直接跳过（原先会清空重建）、
  含对象/域/既有修订段落跳过并告警、支持第 4 参数 `--author`、启动提示改用新引擎。
- **SKILL.md 重写（v3.0.0）**：显式调用流程（清单 → edits.json → dry-run → 应用 →
  Word 打开人工校验 → 回滚）、硬性安全规则、脚本表、依赖与边界；修正原工具路径错误。
- **新增 `references/editing-model.md`**：段落 ID、编辑清单 schema、对象保护清单、
  splice 算法、计数门禁、交付验证与 v3.0 已知限制。
- **测试**：新增 `tests/test_word_revision/`（fixtures + 18 + 6 = 24 用例）；
  全套 24 + 既有 326 = 350 用例全绿。
- 发版：tag `word-revision-v3.0.0`；README/SYNC-GUIDE 技能表与依赖同步
  （word-revision 不再列为外部依赖）。

## 2026-11-23 — 交接材料与规范依据入库（docs only；已随 v2.2.0 实施）

- 新增 [docs/paper-review-v2.2-standards.md](docs/paper-review-v2.2-standards.md)：
  术语/标点/数字/中英混排/参考文献/计量单位/军语/译名的规范依据清单（S1–S11），
  含 GB/T 15834、GB/T 15835、CY/T 154、GB/T 7714—2025、GB 3100 系列、军语、新华社译名、术语在线等。
- 新增 [docs/handoff-20261123-paper-review-v2.2-backlog.md](docs/handoff-20261123-paper-review-v2.2-backlog.md)：
  DOCX 敏感信息与作者元数据预清理（`sanitize_docx.py` + Step 0.0b）backlog。
- 新增技能资源 `skills/paper-review/references/standards/`：GB/T 15834、GB/T 15835、CY/T 154、
  GB/T 7714—2025、GB 3100 原文与 README。**标准原文不入 git**（决策 2026-12-03：公开仓库、
  无再分发许可）；仓库只版本化 README、哈希、`US-STANDARDS.md` 与
  `standards/fetch_standards.py`（check/from-dir/download 三子命令，SHA-256 校验还原）。
- 规范依据补充 S12–S17：MIL-STD-196G（JETDS）、DoD 4120.15-L/DoD Instruction 4120.15（MDS）、
  SECNAVINST 5030.8D（舰艇命名）、1963 Tri-Service 导弹命名、JP 1-02（美军术语）、data.af.mil；
  并记录"术语核查卡 + 双来源规则"与独立 `claim-verify` 技能候选（v3.0 考虑）。
- 新增 [docs/handoff-20261124-word-revision-improvements.md](docs/handoff-20261124-word-revision-improvements.md)：
  word-revision 技能完善交接（对象保护、run 级 splice、dry-run/回滚、表格/页眉页脚/脚注覆盖、回归夹具）。
- 新增 [docs/word-revision-safe-wrapper.py](docs/word-revision-safe-wrapper.py)：安全包装参考实现
  （跳过未改/含对象段落 + 1:1 段落映射 + 对象计数校验）。
- 新增 [docs/handoff-20261128-book-manuscript-overhaul.md](docs/handoff-20261128-book-manuscript-overhaul.md)：
  书稿整备专用技能交接（book-manuscript-overhaul 候选，Phase 0–4 + 门禁 G0–G4）。
- 新增 [docs/skill-upgrade-plan-20261203.md](docs/skill-upgrade-plan-20261203.md)：技能升级计划
  （V0 文档治理 → V1 word-revision 3.0.0 → V2 paper-review 2.2.0 → V3 word-revision 3.1.0 +
  book-manuscript-overhaul 0.1.0；claim-verify 留 v3.0 设计记录）。
- **架构决策（2026-12-03）**：不建通用 `shared/` 层（install.py 只 copytree 技能目录）——
  DOCX 写回能力只在 word-revision 实现一份，其余技能经 resolver 跨技能调用；只读审计随技能自带。
  交接文档已按此修订口径（handoff-20261123/24/28、paper-review-v2.2-standards §1.1）。
- `.gitignore` 恢复 `*.pdf` 忽略（删除 standards 例外）；标准原文本机留存、不入库。
- 未发版，不影响 v2.1.1 安装副本。

## 2026-11-12 — paper-review v2.1.1（回流修复 R-1–R-6）

> 来自 paper-reviewer 工作空间 `/v21-adopt` 实测回流
> （`.claude/v21-adopt-log.md`「回流缺陷」节），六条全部闭环：
> R-2 经流分离实证当前版不可复现（警告本就走 stderr、stdout 纯 JSON；
> 下游所见为 Bash 合并显示），其警告路径随 R-1 修复整体消除；
> R-4 属 migrate_layout 既有口径，落文档注记。

- **R-1 低版本拒绝初始化（用户可见）**：`setup_env.py` 对文件版本低于 config
  `current_version` 的输入拒绝初始化（success=false、exit 1，指明该版本对应的
  历史轮次并给出 `--new-run` / 换用当前版本草稿两条出路），不再把历史版本稿
  绑到当前轮并改写既有轮次元数据（started_at/re_review）；拒绝时 config 字节级不变。
- **R-2 stdout 纯净锁定**：「文件版本低于 config」警告路径随 R-1 删除；
  回归测试锁定该场景 stdout 为纯 JSON。
- **R-3 图像阈值默认提高（用户可见）**：`extract_pdf.py --min-image-size`
  默认 60 → 150（60 在 186 页学位论文上把表格/碎片误当图片导出 531 张，
  图题仅 95 个）；细粒度文档可显式调低。
- **R-4 迁移改写范围注记**：`v21-migration-notes.md` 明示 migrate_layout
  只重写机器字段（config/chain/RESUME/anchor_map*.json）；`.review/` 叙述性
  文本中的旧路径属历史记录，保留原样。
- **R-5 校验器粗体容错（用户可见）**：`validate_report.py` squash 同时剥离
  markdown 粗体星号，合并统计行数字被 `**粗体**` 包裹不再报「未找到」；
  `templates/final-report.md` 合并统计行增机器解析注释（字样不得缺省改名）。
- **R-6 pandoc 转义还原（用户可见）**：`bib_lint.py` GB/T 模式先把
  `\[N\]`/`\[J\]`/`\[C\]` 等还原为 `[N]`/`[J]`/`[C]` 再切块，docx/tex→md
  稿件的参考文献节不再解析为 0 条（实测 19 条 → 0 条的误判消除）。
- 测试：+8 回归（setup_env 33 / validate_report 23 / bib_lint 12 /
  extract_pdf 27）；`tests/test_paper_review/` 19 文件 325 用例全绿 +
  `tests/test_lit_research/test_extract_pdf.py` 1 用例绿。

## 2026-11-11 — paper-review v2.1.0（G1–G4 已交付）

> v2.1 按 `docs/handoff-20261108-paper-review-v2.md` §十一 分 G1–G4 四组实施。
> SKILL.md frontmatter 版本号已升为 2.1.0；移交说明见
> `skills/paper-review/references/v21-migration-notes.md`（随技能安装，
> 下游 /v21-adopt 以其为权威口径，与备忘有出入处以其为准）。

### G1 目录扁平化 + CLI/文档对齐 + 一致性守卫（条目 19/12/13/21/23/24）

- **目录扁平化（条目 12，用户可见）**：改为「每篇论文一目录」的 v2.1 扁平结构——
  工程根 `INDEX.md`（一行一篇）；`<paper-name>/` 内：v1 源（根单文件 **或** `v1/` 目录，
  二选一，并存报错）、`vN/`（v2+ 源包，开审后不可变）、`draft/`（draft.md/draft-vN.md/figures/）、
  `response/`（response-vN.md、expert-*.md）、`reports/`（rN-审阅报告.md/rN-复审报告.md 交付副本，
  **复制而非软链接**）、`.review/`（config.json/chain.md/RESUME.md/rN/ 过程产物）。
  `config.json` 增 `"layout": "flat-v2.1"`；v1.x 与 v2.0 存量产物保持只读兼容。
- **setup_env.py 重写（条目 12/13，用户可见）**：`paper_dir` 从 `draft/` 反推（不再 `dirname(file_path)`）；
  v1 二选一检测；`source_root` ∈ `"." | "v1" | "vN"`（旧 `sources/vN` 只读兼容）；
  `unregistered_sources()` 忽略 v1/ vN/ draft/ response/ reports/ figures/ media/，并按 r1 开审时间截断；
  根 `INDEX.md` 不存在时创建；新增 `--source/--format/--focus/--no-fix` 并透传 conversion_audit/anchor_map；
  非 md 输入给 Step 0.0 分派指引后 exit 1；`.docx` 专家意见做 zip 魔数校验（exit 2）。
- **新增 scripts/migrate_layout.py（条目 12，用户可见）**：存量 `papers/`+`output/` 工作空间 →
  v2.1 扁平结构迁移；`--root` + `--dry-run`（默认）/`--apply`/`--rollback` + `--report`；
  幂等（二次 apply 零改动）、可回滚（manifest + backups/ 字节级复原，`papers.bak/`/`output.bak/`
  只移动不删除）；5 类人工判定项（非标准报告名/LaTeX 工程/media/figures/output 非报告）**只列 report 不猜**。
- **migrate_rounds.py 同步（条目 12/19）**：「另建目录」轮次形态就地规范化为扁平口径
  （`sources/vK`→`vK`、根 draft/response 归位、config 补 `layout` 戳），保持可用。
- **专家意见 docx 原生支持（条目 21，门禁 G2 用户裁决，用户可见）**：`expert_reconcile.py --comments`
  接受 `.docx`，zipfile+ElementTree 原生解析 word/document.xml（零第三方依赖，与 conversion_audit.py
  同一模式）；Word 自动列表段落（w:numPr）转 `- ` 条目行，多行续接规则不变；损坏/伪 docx exit 1 明确报错。
  §10.4 / SKILL 用法表 / 脚本实现三处口径统一为 `<md|docx>`。
- **Step 0.0 输入类型分派（条目 23，用户可见）**：`.docx/.tex/目录` → pandoc 转 `draft/draft.md`
  （docx 图落 media/ 后归位 figures/ 并改写引用）；`.pdf` → PyMuPDF 提取（逐页 `%% [PDF p.N]` 标记，
  anchor_map pdf 源坐标依据）；实际转换命令与参数写入 conversion_audit.md「## 转换链路」节；
  图片产物统一收敛 `draft/figures/`。
- **文档同步（条目 19）**：SKILL.md（用法表/数据流目录树/Step 0.0/0.1 输出键/护栏 vN/ 选项/
  Step 6.4 交付副本+INDEX 行/脚本清单）、re-review-protocol.md（v2.1 口径 + §9 双迁移脚本入口）、
  templates/chain.md、templates/final-report.md、format-notes.md（第 4 条悬空引用改写 + 第 6 条转换留痕）；
  备忘条目 5/7/8/21 加 v2.1 注记（保留历史原文）。
- **新增守卫测试（条目 24）**：`test_docs_cli_consistency.py`（SKILL 用法块/用法表/调用行 flag ×
  各脚本 argparse AST 双向对账 + 全脚本 `--help` 实测，10 例）；`test_referenced_files_exist.py`
  （文档引用的 scripts/templates/references 路径存在性 + 孤儿文件反向收录守卫，5 例）。
- **新增迁移夹具**：`tests/test_paper_review/fixtures/layout_legacy/`（按备忘「存量实测清单」构造
  5 类最小样例，50 文件）+ `test_migrate_layout.py`（dry-run 不改盘/apply 结构/幂等/回滚字节级复原/
  判定项进 report/合成冲突场景，24 例）。
- 测试：`tests/test_paper_review/` 15 文件 212 用例全绿；G1 验证命令通过
  （夹具 dry-run：5 类待确认项、26 moves、5 rewrites、零文件改动）。

### G2 条目不静默丢失与计数自洽（条目 15/14/20/16/17）

- **merge_findings.py 完整性（条目 15，用户可见）**：`_v2_table_rows()` 表格中间的手工空行/
  散文行不再截断解析，收集同节全部表格（重复表头行自动跳过）；合并后校验「roadmap 声明的
  R-ID 集合 ⊆ 合并清单∪撤回记录」，缺失即 exit 1 列出 ID 且**不写半成品输出**
  （回归实测缺陷：空行曾致 R-40~R-45 静默丢失而 sources_missing 仍为空）。
- **去AI双口径计分（条目 16，用户可见）**：deai_confirmed.md 表后固定三行
  `确认总数 confirmed_total: N（…）` / `计分总数 scored_total: M（重叠 k 项不重复计入）` /
  `质量评分: N/50`；质量分只按 scored_total 口径计（与阶段1 重叠项不得二次扣分）；
  merge_findings.py 复核双口径并输出 `deai_confirmed_total`/`deai_scored_total`/
  `quality_score_basis`，声明与表格不符 stderr 告警 + `quality_basis_warnings`（不中断）；
  deai-discussion-protocol.md 2c 模板与 SKILL 2c 提示词同步。
- **anchor_map.py 二进制 PDF 与 fill 完整性（条目 14，用户可见）**：按 `%PDF-` 魔数判定
  二进制 PDF → PyMuPDF 提取（lazy import fitz/pymupdf）→ 回退 draft `%% [PDF p.N]` 页标记 →
  均失败**显式报错**，绝不再 gbk 解码乱码假装成功；`source_extract`（method/pages）留痕于
  anchor_map.json 与 fill 输出。fill 一律以 id 为键（自动 id 防碰撞），重复请求 id exit 1；
  同段重复 quote 多条保留标 `ambiguous`+`dup_quote`；无引文请求保留为 `structural_only`
  条目；fill 后强制校验 `requests 数 == entries 数`，条目静默丢失即 exit 1。
- **新增 scripts/build_anchor_requests.py（条目 20，用户可见）**：从 merged_findings.md
  自动构建 anchor_requests.json，取代 3.2a 手写 Write——引文抽取（「」/『』/“”/"" 最长片段）、
  位置四形态解析（`L\d+`/`行N`→draft_line；`§X.Y`/`表N`/`式N`→structural）；引文 <15 字或
  含省略号（示意性片段）标 `weak`、draft 多处命中标 `ambiguous`、未命中标 `not_in_draft`、
  无行号标 `structural_only`，全部进 `needs_manual_quote` 待人工补引文清单（**不静默丢弃**）；
  draft 唯一命中自动回填 draft_line；S-# 交叉引用行不重复生成、跨表 id 去重；与条目 14 的
  fill 校验串成闭环。
- **新增 scripts/validate_report.py（条目 17，用户可见；备忘二选一取校验器方案）**：
  final_report.md 交付前机器校验——合并统计 8 数/决议（报告↔merged↔roadmap 三方）/质量评分
  ↔ merged_findings.md；反查统计 ↔ anchor_map.json entries 计数；seat_reports/ 份数与非空
  （`--seats`）；交付副本字节一致 + INDEX.md 行；chain.md 本轮节。收集全部 problems 后
  exit 1，**不得带着不一致交付**（回归实测缺陷：7→9 P0、39→47 项中间态靠人工发现）。
  SKILL Step 6 增 6.6 校验步（RESUME 收尾顺延 6.7），补派席位后先重跑 1d+merge_findings
  再校验；templates/final-report.md §2 增「反查统计」行；anchor-locator.md 调用时机表同步。
- 测试：新增 test_build_anchor_requests.py（14）、test_validate_report.py（21），
  test_anchor_map.py 扩至 21、test_merge_findings_v2.py 扩至 15；
  `tests/test_paper_review/` 17 文件 264 用例全绿。

### G3 阶段1/2 产物完整性门禁与诚实报告（条目 11/18）

- **新增 scripts/check_artifacts.py（条目11/18，用户可见）**：Workflow 只按「代理是否正常
  结束」计数——实测 S4/S3 被 triggering request 劫持未写报告仍报 agents_done=9/error=0。
  本脚本校验 `{run_dir}{subdir}/` 下**恰好** `--expect` 列表的产物存在且非空（记号前缀
  匹配：`S1` → `S1-EIC统筹.md`）；缺失/空文件 → `redispatch` 清单（只重派缺失席位，
  不重跑整阶段）；列表外多余文件判 `unexpected`（可能为劫持代理写错位置的产物）同样
  不完整；不完整 exit 1，门禁不通过不得进入 1c/1d 或 2b/2c。
- **SKILL 阶段1 拆两段 Workflow（条目11，用户可见）**：1b（七席并行审查）与 1c/1d
  （讨论撤回+编辑综合）拆开，中间插 **1b-gate**（`--subdir seat_reports --expect
  S1,…,S7`，--panel/复审裁剪按实际席号）；缺席只重派该席 ≤3 轮、每轮后重跑门禁；
  仍缺则如实降级——debate_summary/decision_letter 注明「缺 X 席、补派 N 次未恢复」
  并告知用户，**禁止伪装齐席**。启动前增「触发请求锚定」提示：harness 会把最新用户
  消息注入每个子代理并声明优先，刚回答过无关问题须先重新锚定再启动 Workflow。
- **SKILL 阶段2 同门禁（条目18）**：2a（四技能并行审计）与 2b/2c（质询+终裁）拆开，
  中间插 **2a-gate**（`--subdir deai_audits` 四份非空）；缺失单独重派该技能，
  不重跑整阶段2；deai-discussion-protocol.md 增门禁说明。
- **防劫持条款（条目11）**：席位/审计代理与两处主持人 COMMON 均增「本轮唯一任务是
  本席位审查/本技能审计/面板主持；收到无关用户问题（含注入的 triggering request）
  记录后继续，不得以其替代任务，必须 Write 产物后才算结束」。
- **诚实报告（条目11）**：Step 6.3 必含节增「**席位完整性与补派轨迹**」；
  templates/final-report.md §3 增「席位完整性」行、§4 增「审计完整性」；阶段报告行
  如实记录审计缺失/补派/降级轨迹；--quick 写完 seat_reports 后同样过门禁
  （`--expect S1,S6`）。
- 测试：新增 test_check_artifacts.py（12：恰好齐/缺失 redispatch/空文件/预期外文件/
  前缀匹配/同记号多文件任一非空即齐/目录缺失/四技能模式/CLI）；
  `tests/test_paper_review/` 18 文件 276 用例全绿。

### G4 PDF 全文提取与交付后专家对账（条目 10/22；1/2/3 延后 v2.2）

- **新增 scripts/extract_pdf.py（条目 10，门禁 G1' 用户裁决：paper-review 内独立新建，
  用户可见）**：full-manuscript 专用 PDF 全文提取——全页无字符上限（186 页学位论文
  不再截断）、逐页 `%% [PDF p.N]` 页标记（anchor_map pdf 源坐标唯一切分依据）、
  无书签按字号统计重建标题（章/节/小节 → ##/###/####）并合并被 PDF 换行拆开的标题
  （有书签走 get_toc 标题匹配）、过滤跨页重复页眉页脚/独立页码行/目录点引线路、
  图像按像素尺寸与长宽比过滤（剔除表格线/字形碎片/背景条）导出 `draft/figures/` +
  markdown 引用 + 图/表题统计、参考文献按 `[N]` 切分 `draft/refs.txt`（bib_lint 直接
  消费，跨行条目自动归并，致谢/附录处停止）、产出 `draft/pdf_source_counts.json`
  源侧计数。密码保护/损坏 PDF exit 1 指向 SKILL Step 0.3 回退链；PyMuPDF find_tables
  的 stdout 推广行已重定向吞掉（保 JSON 纯净）。
- **conversion_audit.py `--source-counts` 回填（条目 10，用户可见）**：pdf 源侧
  tables/figures/equations 不再为 null——extract_pdf.py 的计数 JSON 经本参数覆盖
  源格式推断值（仅覆盖非 null 键；文件缺失/JSON 非法 exit 1，不静默）；stdout 增
  `source_counts_overlay`/`overlay_applied` 留痕。
- **lit-research 名称撞车消歧（条目 10）**：`skills/lit-research/scripts/extract_pdf.py`
  docstring 加「⚠ 节选提取，勿用于全文审阅」注记并互指两脚本（行为零改动，
  tests/test_lit_research/test_extract_pdf.py 保持绿）；format-notes.md 第 4 条
  悬空引用改为实指 scripts/extract_pdf.py 并附调用示例与辨析。
- **交付后追加对账（条目 22，门禁 G2' 用户裁决：同轮追加，用户可见）**：
  expert_reconcile.py 新增 `report` 子命令——rN 报告交付后才收到专家意见时，
  补跑 init/match/verify 后执行 `report --paper-dir --round N`，产出
  `<paper>/reports/rN-综合审阅意见.md`（三态对账表 + 未决分歧节 + 合并后严重度
  分布，新增项标来源=专家）；chain.md 该轮节自动追加「专家对账」行（**原决议不变**，
  重复运行幂等替换）；INDEX.md 报告路径列同步（失败仅告警）。计数规则：吻合不重复计、
  专家新增按 verify 严重度计入合并分布、冲突与未核实遗漏入未决分歧交用户裁决；
  pending 未 match / merged 统计行缺失 / chain 无该轮节均 exit 1 不产半成品。
  SKILL 新增「交付后追加对账」节（Step 6 之后，含 AskUserQuestion 裁决步）；
  templates/chain.md 增可选「专家对账」行示例；用法表 --expert-comments 行注明
  交付后路径。
- **SKILL/文档同步**：Step 0.0 .pdf 分派改调 extract_pdf.py（产物清单+回退链）、
  0.4 增 --source-counts 必带条件、0.6 注明 PDF 稿 refs.txt 直供 bib_lint、
  目录树补 draft/refs.txt、pdf_source_counts.json 与 reports/rN-综合审阅意见.md、
  脚本清单 +extract_pdf 行并更新 conversion_audit/expert_reconcile 行；
  守卫 meta EXPECTED_MENTIONED_SCRIPTS +extract_pdf。
- **条目 1/2/3（门禁 G4 用户裁决：全部延后 v2.2）**：图表审计专趟、Response Letter
  骨架、severity-precedents.md 判例库不进入 v2.1，账本记 deferred → v2.2；
  条目 9（报告格式统一化）维持冻结。
- 测试：新增 test_extract_pdf.py（25：PyMuPDF 合成 3 页学位论文风格夹具——页标记/
  过滤/标题重建与被拆标题合并/书签模式/图像三形态过滤/refs 切分与边界/源侧计数/
  加密 PDF/CLI）；test_conversion_audit.py +6（overlay 回填/覆盖 pages/未知键忽略/
  全 null 告警/缺失与非法 JSON exit 1）；test_expert_reconcile.py +10（report 产物
  内容/未决分歧节/stdout 分布/chain 追加与决议不变与幂等/INDEX 同步一次/五类失败
  路径/嵌套 run_dir chain 回退）；`tests/test_paper_review/` 20 文件 317 用例全绿 +
  `tests/test_lit_research/test_extract_pdf.py` 1 用例绿。

### 发版（Step 5）

- SKILL.md frontmatter `version: 2.1.0`，description 同步 v2.1 能力与扁平结构口径
  （触发短语不变）。
- 新增 `skills/paper-review/references/v21-migration-notes.md`（随技能安装到目标机）：
  实际落地目录树、与备忘的偏差 10 条逐条含原因（下游 /v21-adopt 不读备忘）、
  migrate_layout.py 全参数与 dry-run JSON 字段、9 类 pending 人工判定情形与推荐处置、
  下游校验命令 7 条、新增/变更脚本与参数一览；SKILL.md 参考文件表收录。

## 2026-11-09 — paper-review v2.0.1（阶段5 评审复查调用修正）

- **修复**：阶段5.2 的
  `Skill(skill="academic-research-skills:ars-reviewer")` 改为
  `Skill(skill="academic-research-skills:academic-paper-reviewer", args="re-review 模式：…")`。
  `ars-reviewer` 是 ARS 插件的斜杠命令（`commands/ars-reviewer.md`，且
  `disable-model-invocation: true`），不是技能，原调用必然失败并静默降级；
  改为直接调用技能并显式指定 `re-review` 模式（Revision verification checklist），
  与「对照 revision_roadmap 逐条核验改进情况」的语义一致。
- 同步更新：失败回退措辞（`SKILL.md`）、`references/convergence-criteria.md`、
  `README.md`、`docs/SYNC-GUIDE.md`（ARS 插件依赖名）。
- 新增静态回归测试 `tests/test_paper_review/test_skill_invocation.py`，
  锁定阶段5 必须调用 `academic-paper-reviewer` 技能且不得把命令名当技能调用。
- 依赖版本核对：stop-slop `8da1f03`、humanize-writing 2.0.0、
  academic-humanizer 0.3.3、ARS 插件 3.24.2 均为上游最新；
  humanizer-zh 本地落后上游 1 个提交（`f4518a8`，中文改写保义性修复），
  由用户在 `~/.claude/skills/humanizer-zh` 执行 `git pull` 更新，不随本仓库发布。

## 2026-11-08 — paper-review v2.0.0（架构级重构）

按 `docs/handoff-20261108-paper-review-v2.md` 规格实施
（证据基础：li/xue/he/zhang/q10/仿真稿件 5+ 篇真实审阅复盘；
用户确认决策①–⑪）。lit-research 不变（v1.0.1）。

### 架构重构（决策①②③）

- **阶段2+阶段3 合并为单面板**：七席（S1 EIC/S2 方法论/S3 领域/S4 写作编辑/
  S5 跨学科/S6 魔鬼代言人/**S7 数值审计新专席**），职责边界互不重叠；
  保留原阶段2 辩论-撤回机制与原阶段3 编辑决议信/验收标准两侧独占产出
  （`references/panel-roles.md` 取代 agent-roles.md）
- **去AI审查后置**（内容审查决定稿件生死，优先执行）且改为**多智能体研讨模式**：
  2a 四技能代理并行 audit-only → 2b 交叉质询（模式堆叠合并）→ 2c 主持人终裁
  （确认清单 D-# + 豁免清单留痕 + 与阶段1 重叠打标）；主上下文零技能目录加载
  （`references/deai-discussion-protocol.md`）
- 垄断规则：结构核查仅 S1、数值复算仅 S7、引文格式仅 bib_lint.py——消除重复上报源

### 新决策④–⑪

- **④ doctype 准则绑定**：`--doctype` 8 类型（full-paper/thesis/proposal/
  problem-collection/extended-abstract/technical-report/section-draft/review/other:），
  必备/豁免/置换/合规四组规则（`references/doctype-criteria.md` + setup_env.py
  机器版）；未声明必须 AskUserQuestion，禁止臆测；类型适配异议单条仲裁；
  q10「零参考文献误报 P0」案根治
- **⑤ 同目录多版本与复审协议**：v1 源留根、v2+ 入 `sources/v<N>/`、产物按
  `.review/r<N>/` 轮次路由；config.json 为跨轮唯一权威源（doctype/豁免/撤回/裁决
  继承）；核验式复审=diff 驱动分域 + R&R 追溯矩阵（不得橡皮图章）+ 席位裁剪；
  chain.md 版本谱系；`migrate_rounds.py` 存量迁移（`references/re-review-protocol.md`）
- **⑥ 转换审计前置**：`conversion_audit.py` 源侧 vs draft 结构计数（tex 环境/
  docx zipfile+ET/pdf 页标记），丢失清单注入配置卡（xue 案制度化）
- **⑦ 数值检查库**：`numeric_checks/`（weighted_identity/table_sums/
  abstract_numbers/percent_basis 四检查器 + S7 复算表输出；xue 表3.1、
  仿真稿 Ex、li 表3.4 三案为测试夹具）
- **⑧ 引文 lint 脚本化**：`bib_lint.py`（GB/T 7714 空会议名/双句点/逗号空格/
  页码格式/键名-年份/arXiv-正式发表（CrossRef 可选联网）/姓名倒置/双语配对）；
  S3 改为仅语义核对
- **⑨ 专家意见对账**：`--expert-comments` + `expert_reconcile.py`
  init/match/verify/show；隔离区机制强制「遗漏项读原文核实后才可入报告」
  （he-paper「多域客户端」误判回归用例）
- **⑩ 英文摘要专检**：2a 审计代理固定四项（机译痕迹/中英术语一致/全半角/Tier1）
- **⑪ Step 0 成本预估**：席位/代理数/墙钟/token 量级/--quick 建议，用户可当场改判

### 可靠性（§五）

- **RESUME.md 制度化**：`resume.py`（init/set/next/show/check），每阶段边界强制更新，
  跨终端续跑凭此恢复
- **代理级 API 故障重试**：子代理 API 错误 ≠ 阶段失败，重试该代理 ≤3 次，
  不得重跑整阶段（仿真稿 400 Arrearage 案）
- 密码保护 PDF 回退链（PyMuPDF 抽文本→抽表→渲染页图）；docx 高亮观察不计缺陷
  但提请清除（均入 SKILL.md 失败回退与报告模板）

### 脚本变更

- `setup_env.py` v2：版本/轮次解析与 r<N>/ 路由、config.json 维护（合并保留）、
  --doctype 绑定与检测线索、覆盖护栏、--re-review/--response/--expert-comments/
  --panel/--new-run、estimate 输出（v1 旧键全保留）
- `merge_findings.py` v2：`--run-dir` 双权威清单模式（revision_roadmap.md R-# +
  deai_confirmed.md D-#，重叠→S-# 交叉引用不重复计入，撤回记录自动跳过，
  Decision/质量评分提取）；`--review-dir` v1 三来源模式保留一个版本
- 新增：resume.py / diff_scope.py / conversion_audit.py / numeric_checks/（4检查器）/
  bib_lint.py / expert_reconcile.py / migrate_rounds.py；deai_audit.py 降为 v1 遗留
- 新增 `templates/`：final-report.md（类型适配/数据完整性关切/专家对账表/三轨列/
  CRITICAL 专节）、chain.md

### 测试（新增 8 个测试文件，全部通过）

test_setup_env_v2（15）/ test_merge_findings_v2（8）/ test_resume（20）/
test_diff_scope（13）/ test_conversion_audit（15）/ test_numeric_checks /
test_bib_lint / test_expert_reconcile（22）/ test_migrate_rounds（9）；
v1 回归（test_anchor_map 11、test_merge_findings 7、test_extract_pdf）保持全绿；
SKILL.md 两段 Workflow 脚本经 node --check 验证

### 版本

- paper-review 1.1.0 → **2.0.0**（--quick 映射 S1+S6 两席；--focus 取值改为
  panel/de-ai；--roles 参数由席位体系取代）

## 2026-10-15 — paper-review v1.1.0 / lit-research v1.0.1

按 `docs/handoff-20261013-paper-review-hardening.md` 规格实施加固
（来源：paper-reviewer 工作空间 4 篇论文全流程审阅实测）。

### A. 新功能：源位置三轨定位（paper-review）

- 新增 `scripts/anchor_map.py`：`init`（Step 0 生成空表）/ `fill`（阶段4 填充），
  维护 `{review_dir}/anchor_map.json`（md行 ↔ 源定位 ↔ 结构坐标）
  - tex=文件:行号（源可为目录，遍历 *.tex）；docx=段落序号（zipfile+XML 解析，无新依赖）；
    pdf=页码（按 `%% [PDF p.N]` / 旧式 `--- Page N ---` 标记切分）
  - 归一化反查（NFKC 全半角统一、大小写折叠、tex 去注释/命令/花括号）+ 压缩匹配兜底；
    多处命中 → `ambiguous:true`、0 命中 → `not_found`，均回退结构坐标
- SKILL.md：新增 `--source` / `--format` 参数；Step 0 init、阶段4 fill、
  Step 6 问题表增加「源位置」列（三轨并列）与坐标漂移说明
- 新增 `references/anchor-locator.md`：三轨定义、反查机制、诚实边界
  （同句多处/转换改标点/宏展开必失败，结构坐标+引文永远兜底）、
  synctex 与 word-revision Track Changes 可选增强
- lit-research `extract_pdf.py`：提取时逐页植入标准页标记 `%% [PDF p.N]`
  （保留 `--- Page N ---` 兼容旧格式），固化为标准动作

### B. 缺陷修复与纪律固化（paper-review）

- **B1（必修）**：重写 SKILL.md 内嵌阶段2 Workflow 脚本，对齐真实 Workflow API——
  `parallel()` 改传 thunk 数组；`agent()` 改为 `(promptString, {label, phase})` 签名，
  删除无效的对象式入参与 `tools` 键；增加 `typeof args === "string"` 防御解析
  （harness 可能字符串化 args，实测踩坑两次）
- **B2**：SKILL.md 新增「写入与路径纪律」节——长 prose 用 Write 禁 heredoc
  （撇号冲突致 unexpected EOF）、脚本/Edit/Read 一律绝对路径、跨工具传文件禁用 /tmp
- **B3**：新增 `references/format-notes.md`——pandoc 转 LaTeX 摘要被吸收/table*·tikz 丢失
  （数值核验以编译 PDF 为准）、pandoc 转 DOCX 公式破损抽查、PDF 页标记标准动作；
  Step 0 增加转换质量核对入口，Step 6 报告注明转换链路
- **B4**：`merge_findings.py` 对 discussion_minutes.md 启用小节白名单——只解析
  「共识发现/结构化发现/P0/P1/P2」小节，叙述性小节（参与角色/分歧记录/评分汇总/决议信）
  中含严重度字样的散文与表格行不再误解析为发现（li-paper 6 条/xue 7 条噪声回归）；
  SKILL.md 阶段4 明示手工语义归并规则（同问题多源取最高严重度、保留裁决轨迹、撤回项不得复活）

### 测试

- 新增 `tests/test_paper_review/test_anchor_map.py`（11 用例：tex/docx/pdf 三格式、
  resolved/ambiguous/not_found、归一化容差、draft 行号反查、新旧页标记）
- 新增 `tests/test_paper_review/test_merge_findings.py`（7 用例：白名单防噪声回归、
  三来源解析、计数、缺失来源忽略）
- 新增 `tests/test_lit_research/test_extract_pdf.py`（页标记植入，需 PyMuPDF）
- 全部通过；阶段2 Workflow 脚本经 node --check 语法验证

### 版本

- paper-review 1.0.0 → **1.1.0**；lit-research 1.0.0 → **1.0.1**
