# fact-ledger-schema.md — 事实台账 schema（v2.2）

> 工具：`scripts/fact_ledger.py`（init / import / set / report / validate）。
> 目标：候选抽取后**立即建行**、逐条回填，禁止「空台账 + 口头声称已核」
> （HM书稿案例：948 条候选长期只有表头，最后无法量化「已改/已批注/未核」）。

## 1. 列定义（固定，不得改名）

| 列 | 说明 |
|---|---|
| `id` | `F-0001` 起四位递增；全表唯一 |
| `chapter` | 章/节号（可空） |
| `claim` | 主张原文（逐字摘录，含数字与限定语） |
| `v2_status` | `pending` / `changed` / `commented` / `unverifiable` |
| `conclusion` | 核验结论（简短；如「改为 X」「口径冲突，见批注」） |
| `source_tier` | `A` 原文 / `B` 官方二手 / `C` 可靠参考 / 空 |
| `source_url` | 依据 URL 或文献标识（A/B 级必须可追溯） |
| `page` | 依据页码/条款号 |
| `confidence` | `高` / `中` / `低` / 空 |
| `action` | 处置：`changed`（改正文）/ `commented`（加批注）/ `keep`（保留原文）/ `delete` |
| `notes` | 备注（别译、冲突来源、待作者确认等） |

## 2. 状态语义

| 状态 | 含义 | 谁做 |
|---|---|---|
| `pending` | 候选已入账，尚未核验 | — |
| `changed` | 确认错误且已改正文（须有 A/B 依据） | 编辑/整备 |
| `commented` | 无法确认：**保留原文**，Word 批注「请核实：…」 | 编辑/整备 |
| `unverifiable` | 来源不可得/解释性主张，保留原文并记录 | 编辑/整备 |

规则：
- 只有 A/B 级来源可支撑 `changed`；C 级只提示，正文不改（标 `pending` 或 `commented`）。
- `commented` 必须在文档中真实存在对应批注（批注计数校验）。
- 禁止把 `pending` 计入「已完成」。

## 3. 工作流

```bash
# 1) 候选抽取后立即建账并导入
python fact_ledger.py init   --ledger .review/r1/fact-ledger.csv
python fact_ledger.py import --ledger .review/r1/fact-ledger.csv --input candidates.txt

# 2) 逐条核验回填（每条一次 set；先改正文/加批注，再回填）
python fact_ledger.py set --ledger .review/r1/fact-ledger.csv --id F-0001 \
  --status changed --conclusion "型号改为 MH-60R" --tier A \
  --url "https://www.secnav.navy.mil/..." --page "p.3" --confidence 高 --action changed

# 3) 阶段3 前校验（有候选未回填即失败）
python fact_ledger.py validate --ledger .review/r1/fact-ledger.csv --require-complete

# 4) 报告
python fact_ledger.py report --ledger .review/r1/fact-ledger.csv --output fact-ledger-report.md
```

## 4. 完成判据（机械项 / 编辑项 / 作者项）

- **机械项**：`validate --require-complete` 通过；报告计数与正文改动/批注数一致。
- **编辑项**：所有 `changed` 有 A/B 依据；抽样复核通过。
- **作者项**：所有 `commented`/`unverifiable` 在交付清单中列明，**不计入已完成**。

## 5. 来源分级（与 standards-checklist 一致）

| 层级 | 来源 | 使用规则 |
|---|---|---|
| A 原文 | 标准/指令官方 PDF/HTML | 可直接引用条款改稿 |
| B 官方二手 | DoD Instruction、军种指令/事实页、厂商 datasheet、data.af.mil、CRS/GAO | 可作主要依据，注明「官方二手」 |
| C 可靠参考 | designation-systems.net、维基百科、权威防务媒体 | 只作线索/佐证，不能单独改稿 |
| D 不可用 | 论坛、社交媒体、AI 摘要、匿名转载 | 不作依据 |

## 6. 反模式（案例教训）

- 候选 948 条、台账长期只有表头 → 完成度无法量化；
- 章节级批注「本章仍有 31 条待核」→ 作者无法处理，应逐条批注；
- 批注写 `F-0005` / `fact-ledger.csv` / `A/B 级来源` → 内部术语，交付前清理
  （批注只留「请核实：具体内容」）。