---
name: p-codec
version: 1.0.0
description: |
  8 位编号 + 3 位字母的 p 编码技能。p 是 0–17575 的整数。
  支持单条/批量正向编码、单条/批量反向解码、换密码。
  触发条件：用户说“编码标本”、“生成11位编码”、“解码11位编码”、“批量编码”、
  “批量解码”、“换密码”、“p_codec”等。
  主密码必须通过 GUI 密码框由用户输入，禁止在对话中询问或回显。
allowed-tools:
  - Read
  - Write
  - Edit
  - Bash
  - AskUserQuestion
---

# p-codec — 11 位编码技能

把 8 位标本编号扩展成 11 位编码：

```text
11 位 = 8 位编号 + 3 位大写字母
p 是 0–17575 的整数
```

## 约定

- `{SKILL_DIR}`：本技能安装目录（本 SKILL.md 所在目录）。
- 脚本一律用绝对路径调用：
  `python {SKILL_DIR}/scripts/p_codec.py ...`
- 主密码只通过 `--master-gui` 弹框输入；**绝不在对话中询问、记录或回显**。
- 输入文件只读，输出新文件；不覆盖用户输入。
- 所有模式执行强制自校验；失败不生成最终文件。
- 运行后确认没有 `.tmp-*` 临时文件残留。

## 模式一：单条正向

用户提供 8 位编号和 p。

执行：

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode encode --id <8位编号> --p <整数> --master-gui
```

输出一行 11 位编码。
验证：退出码 0，输出符合 `\d{8}[A-Z]{3}`。

## 模式二：批量正向

用户提供 Excel/CSV，必需列：`编号`、`p`（也接受 `P`）。

执行：

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode encode \
  --input <输入文件> --output <输出文件> --master-gui
```

输出文件最后一列追加 `编码`。
可选参数：`--id-col`、`--p-col`、`--sheet`。
验证：退出码 0；终端显示“自校验通过：N 行”。

## 模式三：单条反向

用户提供 11 位编码。

执行：

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode decode --code <11位编码> --master-gui
```

输出只有 p（整数）。
验证：退出码 0；p 在 0–17575。

## 模式四：批量反向

用户提供 Excel，编码列默认 `编码`（或 `--code-col B`）。

执行：

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode decode \
  --input <输入文件> --output <输出文件> --master-gui
```

每个工作表最后一列追加 `p`。
一行多编码时，编码单元格可以有多行；同一单元格内所有编码必须解出同一个 p。
验证：退出码 0；终端显示“自校验通过：N 行”。

## 模式五：换密码

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode rekey \
  --input <输入文件> --output <输出文件> --code-col 编码 --master-gui
```

依次弹出：
1. 旧主密码（可留空）；
2. 新主密码（可留空）；
3. 确认新主密码。

新密码为空时会再确认一次。
输出文件在原编码列位置替换为新编码，其他列不动。
验证：退出码 0；终端显示“换密码自校验通过：N 行”。

## 密码

- 主密码不设长度限制，可为空；为空时只用 8 位编号。
- 默认终端输入显示“已输入 N 个字符”。
- GUI 对话框显示字符数，并提供“显示密码”勾选。
- 不把主密码写入任何文件、日志或对话。

## 失败处理

| 退出码 | 含义 | 处理 |
|---:|---|---|
| 0 | 成功且自校验通过 | 报告输出文件 |
| 1 | 参数或输入错误 | 转述终端错误，不猜测数据 |
| 2 | 批量中有行错误 | 报告“工作表/行号 + 错误类型”，不生成文件 |
| 3 | 自校验失败 | 报告失败，不生成文件 |

错误摘要不含编码、p 或密码；不要自行编造缺失数据。

## 参考

- `{SKILL_DIR}/references/usage.md`
- `{SKILL_DIR}/references/algorithm.md`
- `{SKILL_DIR}/references/test-vectors.md`

## 不要做的事

- 不要重新实现编码算法；
- 不要绕过 `--master-gui`；
- 不要在回复中展示主密码、完整编码列表或 p 列表，除非用户明确要求；
- 不要删除或覆盖用户输入文件。