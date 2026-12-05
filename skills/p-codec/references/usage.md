# p_codec

`p_codec` 把 8 位标本编号扩展成 11 位编码：

```text
11 位编码 = 8 位编号 + 3 位大写字母
```

3 位字母编码的值 p 是 0–17575 的整数。3 位 26 进制字母共有 26³ = 17,576 个值，正好覆盖这个范围。

算法使用 16 位 Feistel（10 轮，HMAC-SHA256 轮函数）+ cycle-walking，构造一个带密钥的双射，因此：

- 同样的 p，在不同标本编号下会得到不同字母；
- 字母与 p 之间没有单调关系；
- 任意 11 位码都可以用同一主密码和编号还原出 p。

---

## 文件

```text
skills/p-codec/
├── SKILL.md
├── scripts/
│   ├── p_codec.py     # 主程序（CLI + 可导入 API）
│   ├── p_codec        # Git Bash 快捷入口
│   └── p_codec.cmd    # Windows 快捷入口
└── references/
    ├── usage.md       # 本文件
    ├── algorithm.md   # 算法说明
    └── test-vectors.md
```

---

## 环境

- Python 3.10+
- 批量处理 Excel 时需要 `openpyxl`
- 仅用 CSV 或单条模式时，只用标准库

---

## 快捷模式

在脚本目录 `{SKILL_DIR}/scripts` 下，或把该目录加入 `PATH` 后：

```bash
p_codec 07010148 177      # 等同于 --mode encode --id 07010148 --p 177
p_codec 07010148YTO       # 等同于 --mode decode --code 07010148YTO
```

- Git Bash：`./p_codec 07010148 177`
- Windows：`p_codec.cmd 07010148 177`
- 也可以继续用 `python {SKILL_DIR}/scripts/p_codec.py ...`

主密码仍按默认方式提示；加 `--master-gui` 使用对话框。

`python {SKILL_DIR}/scripts/p_codec.py --help` 会显示完整参数和示例。

---

## 完整模式（五种）

### 1. 单条正向

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode encode --id 07010148 --p 177
```

输出：

```text
07010148YTO
```

### 2. 批量正向

输入 Excel 或 CSV，至少包含两列：

| 编号 | p |
|---|---:|
| 07010148 | 177 |
| 07010149 | 42 |

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode encode --input 新标本.xlsx --output 新标本_编码.xlsx
```

输出文件在最后一列追加 `编码`：

| 编号 | p | 编码 |
|---|---:|---|
| 07010148 | 177 | 07010148YTO |
| 07010149 | 42 | 07010149QUQ |

列名可用 `--id-col`、`--p-col` 指定为列字母或表头名。默认列名是 `编号` 和 `p`，`p` 列也接受大写 `P`。

### 3. 单条反向

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode decode --code 07010148YTO
```

输出只有 p：

```text
177
```

### 4. 批量反向

输入 Excel，编码列默认是表头 `编码`（也可用 `--code-col B` 指定）：

| 编号 | 编码 | 名称 |
|---|---|---|
| 07010148 | 07010148YTO | …… |

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode decode --input 台账.xlsx --output 台账_p.xlsx
```

输出每个工作表最后一列追加 `p`：

| 编号 | 编码 | 名称 | p |
|---|---|---|---:|
| 07010148 | 07010148YTO | …… | 177 |

一行多件标本时，编码单元格可以是多行文本：

```text
06020004XZD
06020005PRH
```

默认要求同一单元格内所有编码解出的 p 相同；否则该行报错。

### 5. 换密码

```bash
python {SKILL_DIR}/scripts/p_codec.py --mode rekey --input 台账.xlsx --output 台账_新密码.xlsx --code-col 编码
```

运行时会依次提示：

1. 旧主密码（可留空）；
2. 新主密码（可留空）；
3. 再次输入新主密码。

新密码为空时会再确认一次。换码后，原编码列被替换成新密码下的 11 位编码，其他列不动。

---

## 密码输入

- 默认：终端逐字符隐藏输入，只显示“已输入 N 个字符”，不回显、不进 shell 历史；
- `--show-master`：输入时显示明文（有肩窥风险，按需使用）；
- `--master-gui`：密码对话框，显示已输入字符数，并带“显示密码”勾选框；
- 主密码可以为空，此时退化为只用 8 位编号；
- **不设长度限制**；
- 密码不会写入命令行参数、日志或临时文件。

程序集成时，直接调用 API：

```python
from p_codec import encode_code, decode_code

code = encode_code("07010148", 177, "主密码")
p = decode_code(code, "主密码")
```

---

## 自校验与清理

所有模式都执行强制自校验：

- 单条正向：生成的码立即回解；
- 单条反向：解出的 p 立即回编码；
- 批量：先在内存逐行校验，写入临时文件后再回读校验；
- 换密码：旧码解 p → 新码 → 新码解 p，三者必须一致。

失败时：

- 不生成最终输出；
- 删除临时文件；
- 终端只显示“工作表/行号 + 错误类型”，不显示编码、p 或密码。

退出码：

| 退出码 | 含义 |
|---:|---|
| 0 | 成功且自校验通过 |
| 1 | 参数或输入错误 |
| 2 | 批量中有行错误 |
| 3 | 自校验失败 |

---

## 安全说明

- 3 位字母只有 17,576 种可能，**这不是强加密**，只用于混淆；
- 如果使用空主密码，编号是公开的，知道算法的人可以枚举 p 并解码；
- 如果使用主密码，安全性取决于主密码的强度和保密性；
- 算法没有完整性校验：错误的主密码会解出一个“合法但错误”的 p；
- 丢失主密码后，编码无法还原（只能暴力枚举）。

---

## 自检

```bash
python {SKILL_DIR}/scripts/p_codec.py --selftest
```

自检会穷举 0–17575，验证双射、可逆、空密码退化和换密码。

---

## 版本

当前算法版本：`1.1`

算法参数固定，后续不再更改；否则旧编码会失效。