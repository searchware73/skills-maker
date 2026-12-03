# paper-review v2.2 backlog：DOCX 敏感信息与作者元数据预清理（2026-11-23）

> **[决策 2026-12-03]** 已纳入升级计划 V2：sanitize_docx.py 在 paper-review 内实施（仅元数据、
> 像素 SHA-256 校验，与 word-revision 的正文写回不重叠）；标准原文不入公开仓库。
> 见 `docs/skill-upgrade-plan-20261203.md`。
>
> **状态**：候选 backlog，未实施；待 v2.2 统一改版时评估。
> **来源案例**：某 134 MB DOCX 书稿（612 页，330 张图），2026-11-23 手工清理。
> **结论**：现有技能中**没有**现成的敏感信息/元数据清理能力；`word-revision` 只做 Track Changes，`stop-slop`/`humanizer-*` 只处理文本风格。建议在 paper-review 内新建脚本与 Step 0 前置步骤。

---

## 1. 问题

论文/书稿 DOCX 常在**元数据层**携带不应外发的信息，而现有 Step 0 只做转换与 `conversion_audit`，不检查、不清理：

| 泄漏位置 | 本案例实测（已脱敏） | 风险 |
|---|---|---|
| `word/document.xml` 图片 `descr` 属性 | 170 处含本地盘符路径与敏感目录名（示例：`F:\<用户名>（<密级>）\…\<项目代号>（<密级>）\…`） | 本地路径、项目代号、密级目录名外泄 |
| `docProps/core.xml` | `dc:creator=<作者名>`、`cp:lastModifiedBy=<用户名>` | 作者/操作者身份 |
| `word/comments.xml` | 2 条批注 `w:author=<批注人>`、`w:initials=<缩写>` | 批注人身份 |
| `word/people.xml` | `w15:person` 含 Windows Live `userId` | 账号标识 |
| 嵌入图片 EXIF/XMP | 20 张 JPEG 含 EXIF；第三方摄影者/版权署名 | 第三方版权/署名信息；与书稿作者信息混淆 |
| 图片文本块 | 6 个 PNG `tEXt`、2 个 `iTXt` | 软件/来源信息 |
| 外部链接 | 74 个正文超链接（fandom 53、radartutorial 10 等） | 非敏感，但属来源/编校问题（另列整备） |

**为什么不能只靠会话临时处理**：本次用了 5 个一次性脚本，踩到跨盘替换失败、JPEG 缩略图 SOS 误判、PNG/JPEG 压缩数据假阳性、EXIF Orientation 等坑；每次重写既慢又易错。

---

## 2. 提议能力：Step 0.0b `scripts/sanitize_docx.py`

在输入分派/转换（Step 0.1）**之前**运行，确保 `draft/draft.md` 与 `draft/figures/` 不继承泄漏。

### 2.1 子命令

```
sanitize_docx.py scan   <docx> [--json]
sanitize_docx.py clean  <docx> [--scope metadata|images|all] [--dry-run]
sanitize_docx.py verify <docx> [--against <backup>]
```

### 2.2 清理范围

| 范围 | 对象 | 处理 |
|---|---|---|
| A. XML 图片属性 | `document.xml`/headers/footers 中 `descr`、`title`、`name`、`alt` | 含盘符路径或敏感词的值置空；**不改 `w:t` 正文** |
| B. 文档属性 | `docProps/core.xml` | `dc:creator`、`cp:lastModifiedBy` 置空；可选 title/subject/keywords/description |
| C. 应用属性 | `docProps/app.xml` | `Company`、`Manager` 可选置空 |
| D. 批注/人员 | `comments.xml`、`people.xml`、`commentsExtended.xml` | author/initials 置空；`w15:person` 删除 |
| E. 嵌入媒体 | JPEG `APP1/APP13/COM`；PNG `tEXt/iTXt/zTXt/eXIf` | 剥离元数据段/块；保留 APP0、APP2(ICC)、APP14；校验 EXIF Orientation |
| F. 外部关系 | `*.rels` | 列出 http(s) 与本地路径；本地路径告警，不自动改正文 |
| G. 其他 | `customXml/`、`settings.xml` 的 `attachedTemplate` | 扫描并告警 |

### 2.3 安全约束（硬性）

1. **只动元数据，不动可见正文**；正文中的"机密/秘密/蓝军"等正常词保留并列入报告。
2. **像素数据不变**：JPEG 比较顶层 SOS 至 EOF 的 SHA-256；PNG 比较 IDAT 载荷 SHA-256；不一致则拒绝写回。
3. **方向安全**：JPEG 先读 EXIF Orientation；≠1 时默认跳过并告警（或 `--rotate` 显式处理），不得静默旋转。
4. **保留色彩配置**：APP2 ICC / PNG iCCP 不删。
5. **原子替换**：临时文件必须与目标**同盘**（Windows `os.replace` 跨盘会失败）。
6. **幂等**：重复 clean 不产生新变更；`--dry-run` 只输出计划。
7. **备份策略**：默认 `backup/<name>.orig.docx`；支持 `--no-backup`。**仅敏感清理**允许清理后删除备份/记录（记录本身可能含敏感值）；常规整备/审阅必须保留备份与变更记录。

### 2.4 输出

- `.review/rN/sanitize_report.md`：泄漏清单（位置/旧值/处置）、可见正文命中项、需人工裁决项。
- `.review/rN/sanitize_manifest.jsonl`：逐条 `part / attribute / old / new / action`。
- stdout JSON 摘要（供 Step 0 传递）：`{scanned, cleaned, skipped, needs_review, pixel_verified}`。

### 2.5 退出码

| 码 | 含义 |
|---|---|
| 0 | 未发现敏感项 |
| 1 | 发现并已清理 |
| 2 | 发现但需人工裁决（第三方版权、Orientation≠1、可见正文含敏感词） |
| 3 | 校验失败/未写回（像素变化、XML 损坏） |

### 2.6 CLI 参数建议

```
--scope metadata|images|all     默认 all
--dry-run
--no-backup
--keep-image-credits            保留第三方 EXIF/XMP 署名（版权合规优先）
--author-name NAME              仅清理指定作者名（默认清空所有作者字段）
--json
```

---

## 3. 与现有流程的接线

- `SKILL.md` Step 0.0b：输入为 `.docx` 时，先 `sanitize_docx.py scan`；有命中则按 `--sanitize` 策略 clean，再进 Step 0.1 转换。
- `conversion_audit.md` 增加"sanitize 摘要"行（scanned/cleaned/needs_review）。
- `config.json` 增加 `sanitize: {mode, keep_image_credits, backup}`，跨轮继承。
- 与条目 23（Step 0 输入分派）配套：sanitize 先于 pandoc/extract_pdf，避免 `draft.md` 的 alt 文本与 `draft/figures` 继承泄漏。
- 与 `word-revision` 的边界：word-revision 处理正文 Track Changes；sanitize 只处理元数据，二者不重叠。

---

## 4. 验收标准

- [ ] 170 处路径类 `descr` 清零；docProps/comments/people 作者字段为空。
- [ ] 媒体 EXIF/XMP 中作者/版权字段清零；ICC/APP0/APP14 保留；像素 SHA-256 不变。
- [ ] 图片可正常打开；DOCX zip/XML/python-docx 校验通过。
- [ ] `draft.md` 无盘符路径、无作者名；正文"机密/秘密"等正常词保留并列入报告。
- [ ] 幂等；`--dry-run` 无副作用；跨盘输出正常。
- [ ] 回归用例：构造含路径 alt、creator、批注作者、people、EXIF/XMP 的 fixture DOCX；覆盖 scan/clean/verify、像素不变、Orientation、假阳性、`--no-backup`。

---

## 5. 本案例踩坑（实施时直接复用）

1. **跨盘 `os.replace` 失败**（C:→D:，WinError 17）：临时文件与目标同盘。
2. **JPEG 像素校验不能 `find(b"\xff\xda")`**：EXIF 缩略图内含 SOS，会误判"像素变化"；须按段解析顶层 SOS。
3. **压缩数据假阳性**：PNG IDAT / JPEG 扫描数据中偶发盘符路径、姓名缩写、"秘密"字节，不是元数据；必须按 chunk/segment 判定，绝不能直接改像素。
4. **Orientation**：本案例 178 张 JPEG 全为 1；通用脚本仍须检查，≠1 时告警。
5. **第三方版权 vs 书稿作者**：图片 EXIF 中的摄影者/版权是第三方信息，是否清除需产品决策（版权合规 vs 隐私）；建议默认 `--keep-image-credits` 可配置。
6. **"不留记录"需求（仅限敏感清理）**：敏感信息清理的备份/记录本身可能含敏感数据，本案例用户要求清理后删除；脚本需支持 `--no-backup` 与 `--purge-report`（或报告只写脱敏后的计数/位置，不写原值）。**常规整备/审阅仍须保留记录与备份**，不得把该需求泛化。

---

## 6. 优先级与工作量

- **P1**（出版前合规/保密；对涉密或敏感项目是 P0）。
- 估 **1.5–2 人日**：脚本 ~0.8 天、测试 ~0.5 天、SKILL/文档接线 ~0.3 天、回归 ~0.2 天。
- 若 v2.2 只做一项 DOCX 增强，建议优先此项。

---

## 7. 关联

- **规范依据**：[paper-review-v2.2-standards.md](paper-review-v2.2-standards.md)（S1–S11：标点/数字/中英混排/参考文献/单位/军语/译名）
- `docs/handoff-20261108-paper-review-v2.md` §十一（v2.1 backlog）
- 条目 23：Step 0 输入类型分派
- `skills/paper-review/scripts/conversion_audit.py`、`extract_pdf.py`
- `word-revision` 技能（正文 Track Changes，不处理元数据）
- 本案例工作空间：`paper-reviewer` 下的某书稿目录（具体路径不入库）

---

## 8. 关联候选：独立 `claim-verify` 技能（v3.0 考虑）

- **定位**：可审计的事实/技术核查流水线（抽取主张 → 分类 → 查权威来源 → 记录证据 → 台账/报告），不是"真值判定器"。
- **输入**：文档 + 领域包（如 `military-equipment`）+ 来源策略；**输出**：`fact-ledger.csv` + `verification-report.md`。
- **复用**：paper-review D1、lit-research 事实核查、academic-paper 引用校验。
- **建议**：v2.2 先在 paper-review 内固化事实台账与核查方法；v3.0 再抽独立技能，避免两套台账格式。
- **依据**：见 [paper-review-v2.2-standards.md](paper-review-v2.2-standards.md) §2.7（术语核查卡/双来源规则）与 §3.6（独立技能设计）。