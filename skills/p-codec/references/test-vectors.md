# p_codec 测试向量

以下向量仅用于回归测试，**测试主密码不是真实主密码**。

```text
TEST_ID     = 07010148
TEST_MASTER = TEST_ONLY_DO_NOT_USE
```

## 1. 正向编码

| 编号 | p | 11 位编码 |
|---|---:|---|
| 07010148 | 0 | 07010148LXA |
| 07010148 | 1 | 07010148SOP |
| 07010148 | 2 | 07010148YCS |
| 07010148 | 10 | 07010148KRB |
| 07010148 | 50 | 07010148NIV |
| 07010148 | 177 | 07010148YTO |
| 07010148 | 800 | 07010148KKH |
| 07010148 | 1400 | 07010148BTN |
| 07010148 | 17575 | 07010148LNZ |

## 2. 反向解码

| 11 位编码 | p |
|---|---:|
| 07010148LXA | 0 |
| 07010148SOP | 1 |
| 07010148YCS | 2 |
| 07010148KRB | 10 |
| 07010148NIV | 50 |
| 07010148YTO | 177 |
| 07010148KKH | 800 |
| 07010148BTN | 1400 |
| 07010148LNZ | 17575 |

## 3. 空主密码（只用编号）

```text
id = 07010148
p  = 177
master = (空)
code = 07010148KYE
```

## 4. 多编号、同一 p

```text
master = TEST_ONLY_DO_NOT_USE
p      = 177

06020004 -> 06020004XZD
06020005 -> 06020005PRH
```

两者解出的 p 都必须为 177。

## 5. 换密码

```text
id = 07010148
old_master = OLD_TEST
new_master = NEW_TEST
```

| p | 旧编码 | 新编码 |
|---:|---|---|
| 0 | 07010148PLH | 07010148PVG |
| 42 | 07010148GHC | 07010148MPA |
| 177 | 07010148DPC | 07010148WSR |
| 1400 | 07010148XUH | 07010148PSQ |

用 `NEW_TEST` 解码新编码，必须分别得到 0、42、177、1400。

## 6. 自检

```bash
python {SKILL_DIR}/scripts/p_codec.py --selftest
```

自检必须输出：

```text
PASS block roundtrip 0..65535
PASS domain bijection / roundtrip 0..17575
PASS code roundtrip samples
PASS empty master / rekey
selftest PASS
```