<!-- 修订提案：替换 standards/10-code-quality.md。原文全部保留，新增「门禁配置基线」「复杂度与规模」「make check 的契约」三节，并给出可直接粘贴的配置片段。 -->

# 代码质量

统一 `make check` 至少运行 `ruff check .`、`pyright`、`pytest`；它是代码级门禁。适用时另设 smoke/integration 命令，实际启动应用并从 HTTP 边界验证；CI 同时执行两类检查。不要依赖 IDE 私有配置。代码更改后检查 diff 与自动检查结果。

## 门禁配置基线

只有命令名、没有配置的门禁是假门禁。以下为默认基线，写入项目 `pyproject.toml`，项目可加严不得放松（放松须写 ADR，见[架构决策与例外](22-adr-exceptions.md)）。

```toml
[tool.ruff]
target-version = "py312"
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "S", "ASYNC", "RUF", "SIM"]
# 例外必须逐条给出理由，禁止整类关闭
ignore = ["S101"]  # 测试中使用 assert 是预期的

[tool.ruff.lint.per-file-ignores]
"tests/**" = ["S101"]

[tool.pyright]
include = ["app", "tests", "alembic"]
pythonVersion = "3.12"
typeCheckingMode = "standard"
venvPath = "."
venv = ".venv"
```

`typeCheckingMode` 默认 `standard`。核心域（金额、权限、签名校验、外部调用适配层）的文件另加 `# pyright: strict` 文件级指令。**`basic` 不再作为新项目默认值**：它放过 `Optional` 解引用与参数类型错误，而这正是线上 `AttributeError` 的主要来源。

Java 对应项：Gradle `check` 必须包含编译告警不再增长、`spotlessCheck`、`test`；禁止关闭编译告警（`-Xlint` 保持开启）。

前端对应项：`typecheck` 使用 `tsc --noEmit` 且 `strict: true`；禁止 `any` 逃逸（必要时 `unknown` + 收窄）；`eslint` 使用仓库共享配置。

## 复杂度与规模

- 单个函数不超过 50 行、圈复杂度不超过 10、参数不超过 5 个。超出时拆分为有业务名字的函数，而不是加注释分段。
- 单个文件不超过 400 行（测试文件放宽到 800）。超出提示职责过多。
- 嵌套层级不超过 4 层。用早返回替代深层 `if`。
- 同一段逻辑出现第三次时提取；出现第二次时不提前抽象。

这些是提示阈值而非硬性红线，超出需在代码评审中说明理由。禁止为了压指标把函数拆成无意义的转发函数。

## make check 的契约

`make check` 是全套规范的枢纽命令，必须满足：

1. **非破坏性**：不修改工作区文件、不自动格式化、不生成未被忽略的产物。
2. **可重复**：同一份代码执行多次结果一致，不依赖执行顺序与残留状态。
3. **可离线**：依赖已安装时不需要网络。
4. **失败即非零退出**：任一步失败，命令整体返回非零，且失败信息能直接粘贴进交付证据。
5. **覆盖静态与测试**：格式检查 + lint + 类型检查 + 单元 + 集成，顺序固定为先静态后测试。

格式检查与自动修复分开：`make check` 只检查（`ruff format --check .`），`make format` 才修改。混合会让开发者习惯"跑一下 check 顺便改一堆格式"，把格式改动混进逻辑提交，破坏 [Definition of Done](14-definition-of-done.md) 要求的"检查完整 diff"。

参考实现见 [`templates/Makefile`](../templates/Makefile)。

## 其他约定

禁止裸 `except:` 与捕获后静默吞掉（`except Exception: pass`）；捕获必须记录或转换。禁止用 `# type: ignore` 掩盖错误：确实无法修正时用 `# type: ignore[具体错误码]` 并注明原因。

注释解释"为什么"，不解释"是什么"。被注释掉的代码直接删除，由 Git 保存历史。

遗留问题用统一的 `TODO(owner, date):` 形式标记，无责任人无日期的 `TODO` 在评审中视为无效。

> 门禁的意义不在于它有多严格，而在于它每次都以同一套标准说同一句话。
