# comment-style.md — 批注风格（本技能口径）

**唯一规则来源**：paper-review 技能的 `references/comment-style.md`（v2.2）。
实现：word-revision 的 `docx_comments.py`（v3.1，add/delete/audit/clean）。

## 摘要

- 只写两件事：**请核实的具体对象**（逐字引用）+ 可选矛盾点/建议核对来源；
- 禁止：内部编号（`F-0005`）、外部文件路径（`fact-ledger.csv`）、来源分级
  （`A/B级`）、章节汇总（`本章仍有 N 条`）、内部术语（`unverifiable`）；
- 整段锚定 + 批注内引用原句；作者/缩写统一（如「整备 / ZB」）；
- 交付前 `docx_comments.py audit`：锚点 1:1、内部术语清单；`clean --delete-flagged`
  删除命中项，报告删除原因；
- 编辑与批注互斥：一条台账状态要么 `changed`（改正文留痕），要么 `commented`
  （正文不动只批注）。