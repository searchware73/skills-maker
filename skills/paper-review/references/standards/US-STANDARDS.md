# 美军装备命名与术语核查依据（US standards）

> 本文件是 `standards/` 的补充：美军装备命名与术语核查的官方依据与关键规则。
> 当前网络环境下 `esd.whs.mil`、`secnav.navy.mil`、`jcs.mil` 等站点下载受限，故未存 PDF，仅存官方链接与规则；可离线查阅本文件。

## 依据

| 编号 | 文件 | 用途 | 官方入口 |
|---|---|---|---|
| S12 | **MIL-STD-196G**（2018-05-30）Joint Electronics Type Designation System (JETDS) | `AN/` 电子设备命名 | [DLA ASSIST](https://quicksearch.dla.mil/qsDocDetails.aspx?ident_number=35607) |
| S13 | **DoD 4120.15-L** Model Designation of Military Aerospace Vehicles；**DoD Instruction 4120.15**（2023-11） | 航空器 MDS 命名 | [DoD 4120.15-L PDF](https://www.esd.whs.mil/Portals/54/Documents/DD/issuances/dodm/412015l.pdf) |
| S14 | **SECNAVINST 5030.8D**（2022-06-28）Ship Naming and Hull Classification | 舰名、舷号、分类符号 | [SECNAV PDF](https://www.secnav.navy.mil/doni/Directives/05000%20General%20Management%20Security%20and%20Safety%20Services/05-00%20General%20Admin%20and%20Management%20Support/5030.8D.pdf) |
| S15 | **1963 Tri-Service Rocket and Guided Missile Designation System** | 导弹/火箭命名（AIM/AGM/RIM/BGM/LGM） | 见 DoD 4120.15-L；[说明](https://en.wikipedia.org/wiki/1963_United_States_Tri-Service_rocket_and_guided_missile_designation_system) |
| S16 | **JP 1-02** DoD Dictionary of Military and Associated Terms；DoD Terminology Program | 美军术语定义 | [jcs.mil/doctrine](https://www.jcs.mil/doctrine/) |
| S17 | **data.af.mil** | 2026 起 MDS 官方数据库（替代 4120.15-L 文档） | https://data.af.mil |

## 关键规则

### 1. 电子设备（JETDS / MIL-STD-196G）

- 形式：`AN/` + 三个字母 + 连字符 + 编号，如 `AN/SPY-1`、`AN/APG-81`。
- 三个字母依次表示：安装位置（如 S=水面舰）、设备类型（如 P=雷达）、功能用途（如 Y=监视/火控）。
- 引用时保留 `AN/` 前缀与连字符；不写成 `AN-SPY-1`、`AN/SPY1`。

### 2. 航空器（MDS / DoD 4120.15-L）

- 形式：Mission Design Series，如 `F-35C`、`MH-60R`、`MQ-25A`、`E-2D`。
- 字母表示基本任务/修改/系列；不得自行创造型号。
- 2026 起以 `data.af.mil` 为现行数据源；DoD 4120.15-L 文档不再维护。

### 3. 舰艇（SECNAVINST 5030.8D）

- 舰名 + 舷号 + 分类符号，如 `CVN-78`、`DDG-51`、`LCS-1`。
- 分类符号末位 `N` 表示核动力（如 CVN、SSN）。
- 舰名翻译按新华社/中国军网惯用；首次出现可给英文原名。

### 4. 导弹/火箭（1963 Tri-Service 体系）

- 三位字母：发射平台 + 目标/任务 + 导弹类型，如 `AIM`（空中发射/拦截空中目标/导弹）、`AGM`（空中发射/攻击地面目标/导弹）、`RIM`（舰面发射/拦截空中目标/导弹）、`BGM`、`LGM`。
- 编号按系列；不改写字母顺序。

### 5. 术语定义（JP 1-02）

- 美军术语定义优先查 JP 1-02 / DoD Terminology Program 现行版。
- 中文译名再按《中国人民解放军军语》、术语在线、新华社译名。
- 无官方中文译名时，首次出现给英文原文并说明，后文统一。

## 核查方法

1. 每个术语/型号至少两个独立来源：一个中文权威 + 一个英文官方/厂商。
2. 冲突时以官方英文定义为准；中文优先《军语》/术语在线/新华社译名。
3. 装备型号额外核对命名规则与现行数据库（JETDS/MDS/SECNAVINST/data.af.mil）。
4. 记录到 `term-verification.csv`：术语、英文全称、缩写/型号、类别、中文来源、英文来源、结论、依据、首次出现、备注。
5. 存疑项入事实台账，不静默采用。

## 原文不可得时的处理

- **A 原文**：标准/指令官方 PDF/HTML —— 最高依据。
- **B 官方二手**：DoD Instruction、军种指令/事实页、DLA ASSIST 元数据、data.af.mil、CRS/GAO/DOT&E、厂商 datasheet —— 可作主要依据。
- **C 可靠参考**：designation-systems.net、维基百科、权威防务媒体 —— 只作线索/佐证，不能单独改稿。
- **D 不可用**：论坛、社交媒体、AI 摘要、匿名转载 —— 不作为依据。

规则：
1. 只改能由 A/B 级确认的错误；C 级只提示"可能有问题"。
2. 高风险项至少 A/B + 一个独立来源；只有 C 级时标 `暂定/待核`，正文不改。
3. 具体型号优先用官方事实页/厂商页/data.af.mil 核对；标准原文只确认命名规则。
4. 无法取得 A/B 的高风险项：保持原样或弱化措辞；台账记"待作者确认"。
5. 记录 `source_tier` / `source_status` / `confidence`；可访问来源缓存并记 URL/日期/哈希。

## 备注

- 本文件仅作 paper-review 内部编辑依据；标准文本版权归各自发布机构。
- 如后续网络可访问，可将 S12–S16 官方 PDF 补入本目录，并更新 `README.md` 与哈希。