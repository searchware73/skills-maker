# paper-review 规范依据资源（standards）

> 存放 paper-review 术语/标点/数字/引文/单位检查所用的国家标准与行业标准原文，供**本机离线查阅**。
> **快速规则**见 [docs/paper-review-v2.2-standards.md](../../../../docs/paper-review-v2.2-standards.md)。
> **原文不入 git**（决策 2026-12-03，仓库为公开仓库、标准文本受著作权保护）：
> 仓库只版本化本清单与哈希；换机/重建时用同目录 `fetch_standards.py` 按哈希还原。

## 文件清单

| 文件 | 标准 | 版本/状态 | 官方入口 | 备注 |
|---|---|---|---|---|
| `GBT15834-2011.pdf` | GB/T 15834—2011《标点符号用法》 | 现行 | [openstd](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=22EA6D162E4110E752259661E1A0D0A8) | 扫描版，无文本层；条款核对需 OCR/视觉阅读 |
| `GBT15835-2011.html` | GB/T 15835—2011《出版物上数字用法》 | 现行（2025-09-05 复审继续有效） | [openstd](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=F5DAC3377DA99C8D78AE66735B6359C7) | HTML 全文，可直接检索 |
| `CYT154-2017.pdf` | CY/T 154—2017《中文出版物夹用英文的编辑规范》 | 现行 | [NPPA](https://www.nppa.gov.cn/xxgk/fdzdgknr/hybz/202210/t20221004_445147.html) | 扫描版，无文本层 |
| `GBT7714-2025.pdf` | GB/T 7714—2025《信息与文献 参考文献著录规则》 | 2025-12-02 发布，2026-07-01 实施，代替 2015 版 | [高校镜像 PDF](https://yjsy.hunau.edu.cn/xwgz/xgxz_1462/202603/P020260325593367788140.pdf) | 扫描版，无文本层；引用示例以附录 B 为准 |
| `GB3100-1993.pdf` | GB 3100—1993《国际单位制及其应用》 | 现行 | [openstd](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=ADAA308A0BE559EC29E773B71591F463) | 10 页 |
| `US-STANDARDS.md` | 美军装备命名/术语核查依据（S12–S17） | 现行规则汇总 | 见文件内官方链接 | 官方 PDF 因网络限制未下载；含 JETDS/MDS/SECNAVINST/JP 1-02 规则 |

## SHA-256

```
216d1fe705d7837267458ae1b1d60f81b75638ec66342dc76e143df3af43eccf  CYT154-2017.pdf
c300b855fc6da45f95359ef5d216aa13f1900c2531c6eaff0a6457bc2cae03a1  GB3100-1993.pdf
52c11ad7b4553c76e716f2e17d1aed363c6a899288e381264ac9bb404cc6389b  GBT15834-2011.pdf
5458adc19c087ee280cb8a32d646b7d1426f4e278767dfb07bac8108038e871b  GBT15835-2011.html
c7278dea00823d4924d895da569a7a7083eab522bc72909f40c1cc6e8270a4b0  GBT7714-2025.pdf
```

## 使用方式

1. **先读速查**：`docs/paper-review-v2.2-standards.md` 已提炼各标准的可执行规则（含条款号）。
2. **再核原文**：涉及边界/争议条款时，打开本目录对应文件核对原文；美军装备命名见 `US-STANDARDS.md`。
3. **扫描版处理**：`GBT15834`、`CYT154`、`GBT7714-2025` 无文本层；需要逐条引用时，用 OCR（如 tesseract）或视觉阅读指定页。
4. **版本检查**：每个项目启动时核对这些标准是否仍现行；GB/T 7714 已于 2026-07-01 起使用 2025 版。

## 还原（换机/重建）

```bash
python fetch_standards.py check                 # 校验本地文件齐全且 SHA-256 一致
python fetch_standards.py from-dir <源目录>      # 从另一台机器的 standards 目录复制并校验
python fetch_standards.py download              # 按已知直链下载；无直链条目打印手动获取指引
```

## 版权说明

标准文本版权归各自发布机构所有，本目录文件仅作本机 paper-review 编辑依据，**不得随仓库公开分发**。
本仓库（公开）只包含本 README、SHA-256 清单与 `US-STANDARDS.md` 等自撰规则摘要；
需要引用条款时以官方入口在线核对。

## 维护

- 标准换版：获取新原文 → 更新本 README 的版本/哈希与 `fetch_standards.py` 清单
  → 更新 `docs/paper-review-v2.2-standards.md` → 在 CHANGELOG 记一笔。
- `.gitignore` 忽略本目录 `*.pdf`/`*.html` 原文（仅 `tests/**/fixtures/*.pdf` 例外）；原文不入库。