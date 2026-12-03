# delivery-checklist.md — 交付检查清单（P4）

## P4-1a 留痕稿（不改正文，保留 Track Changes/批注）

- [ ] V1 只读；交付稿由 V2 里程碑复制（`docx_milestone.py`，MANIFEST 记录 SHA-256）
- [ ] 元数据清空：docProps creator/lastModifiedBy、Company、people.xml、
      `w:author`/`w:initials`（paper-review `sanitize_docx.py` 元数据范围）
- [ ] 对象计数前后一致：media/drawing/tables/footnotes/comments/ext_rels
- [ ] 批注：`Comments.Count` = 台账 `commented` + 既有批注；
      锚点 1:1；无内部编号/路径/分级/章节汇总（`docx_comments.py audit/clean`）
- [ ] 敏感/路径终检：`sanitize_docx.py verify`；外部本地路径关系列入报告
- [ ] Word 打开：修订可见、接受/拒绝各抽一条、目录/图表目录页码正常
- [ ] 交付包：留痕稿 + clean 副本（如需）+ 事实台账 report + 未核清单 + MANIFEST

## P4-1b 作者回稿后最终复核

- [ ] 回稿版本命名 `v3/book.<回稿日期>-v3.docx`；V2 保留不动
- [ ] 台账：作者处理项回填（changed/commented → resolved 或保留说明）
- [ ] 目录/页码/图目录/表目录/交叉引用/参考文献终检（`caption_audit.py`、
      `bib_lint.py`、`docx_version_compare.py` 对比 V2→V3）
- [ ] PDF 抽页核对版式（图表跨页、公式编号）
- [ ] 定稿 `v3/final/book.<定稿日期>-v3-final.docx` + MANIFEST

## 门禁 G4

- 连续两轮零新增 A/B 级问题；
- 所有 C 级问题有作者确认记录（台账 notes 或交付清单）；
- 未完成项（作者项/无法核实）逐条列明，不得静默。