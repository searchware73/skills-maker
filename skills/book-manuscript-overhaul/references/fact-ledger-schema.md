# fact-ledger-schema.md — 事实台账（本技能口径）

**唯一格式来源**：paper-review 技能的 `references/fact-ledger-schema.md`（v2.2），
本技能不另立格式。工具同样使用 paper-review 的 `fact_ledger.py`（resolver 调用）。

## 本技能的使用约定

- 候选抽取后**立即** `init` + `import`（每行一条，可「章节<TAB>主张」）；
- 每处理一条（改正文/加批注）立即 `set` 回填，禁止批量到最后补；
- 阶段 G3 前 `validate --require-complete`；作者项（`commented`/`unverifiable`）
  列入交付清单，不计入已完成；
- 交付前用 `docx_comments.py audit` 校验批注数 ≥ 台账 `commented` 数，
  且批注无内部编号/路径/分级（见 comment-style.md）。

## 与整备阶段的对应

| 阶段 | 台账动作 |
|---|---|
| Phase 1 | init + import 候选 |
| Phase 2（逐章） | 每条 set；章末报告统计 pending |
| Phase 3 | validate --require-complete；冲突/存疑项复核 |
| Phase 4 | report 输出交付统计；作者项清单附交付包 |