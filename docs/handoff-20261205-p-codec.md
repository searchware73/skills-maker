# p-codec 交接说明（2026-12-05）

来源：`d:/WS/sundry/tools/p_codec/`，已按 skills-maker 结构迁入
`skills/p-codec/`，并完成测试。

## 1. 技能定位

把 8 位标本编号扩展为 11 位编码：

```text
11 位 = 8 位编号 + 3 位大写字母
p 是 0–17575 的整数
```

算法：16 位 Feistel（10 轮，HMAC-SHA256）+ cycle-walking，在
`0..17575` 上构造带密钥的双射，再写成 3 位 26 进制字母。

`p` 与任何业务含义解耦；技能只处理整数 p。

## 2. 目录

```text
skills/p-codec/
├── SKILL.md
├── scripts/
│   ├── p_codec.py
│   ├── p_codec          # Git Bash 快捷入口
│   └── p_codec.cmd      # Windows 快捷入口
└── references/
    ├── usage.md
    ├── algorithm.md
    └── test-vectors.md

tests/test_p_codec/
└── test_p_codec.py
```

## 3. 五种模式

```bash
# 单条正向
python {SKILL_DIR}/scripts/p_codec.py --mode encode --id 07010148 --p 177 --master-gui

# 批量正向
python {SKILL_DIR}/scripts/p_codec.py --mode encode --input 新标本.xlsx --output 新标本_编码.xlsx --master-gui

# 单条反向
python {SKILL_DIR}/scripts/p_codec.py --mode decode --code 07010148YTO --master-gui

# 批量反向
python {SKILL_DIR}/scripts/p_codec.py --mode decode --input 台账.xlsx --output 台账_p.xlsx --master-gui

# 换密码
python {SKILL_DIR}/scripts/p_codec.py --mode rekey --input 台账.xlsx --output 台账_新密码.xlsx --code-col 编码 --master-gui
```

快捷模式：

```bash
{SKILL_DIR}/scripts/p_codec 07010148 177
{SKILL_DIR}/scripts/p_codec 07010148YTO
```

## 4. 关键约定

- 主密码只通过 `--master-gui` 输入；不询问、不记录、不回显。
- 主密码不设长度限制，可为空；为空时只用 8 位编号。
- 所有模式强制自校验；失败不生成最终文件。
- 批量使用临时文件 + 回读校验 + 原子替换；失败自动清理。
- 批量正向默认只认 `p` / `P` 列，不认其他列名；可用 `--p-col` 显式指定。
- 批量反向默认编码列 `编码`；多行编码单元格内所有 p 必须一致。
- 错误摘要不含编码、p 或密码。

## 5. 测试

```bash
python skills/p-codec/scripts/p_codec.py --selftest
python tests/test_p_codec/test_p_codec.py
```

本次结果：

- selftest：17,576 个值双射/可逆全部 PASS；
- 单元测试：9 项 PASS（核心向量、空密码、换密码、快捷模式、批量正反向、p/P 列默认、掩码计数）。

## 6. 安装

```bash
python install.py list
python install.py link p-codec      # 开发模式
python install.py install p-codec   # 正式安装
```

## 7. Git

建议提交信息：

```text
feat(p-codec): 新增 p 编码技能与 CLI（v1.0.0）
```

不要提交：

- `__pycache__/`
- `.tmp-*` / `_step*.json`
- 任何台账、统计表或测试输出
- 主密码

## 8. 版本

```text
技能版本：1.0.0
算法版本：1.1
ROUNDS：10
```

算法参数固定；变更会使旧编码失效。后续只允许改文档、CLI 便利性、错误提示，不得改：

- Feistel 分组长度；
- 轮数；
- 轮函数构造；
- 密钥拼接方式；
- 字母表顺序；
- cycle-walking 规则。