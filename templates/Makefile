# BenYan Starter 门禁参考实现
#
# 契约（见 standards/10-code-quality.md「make check 的契约」）：
#   1. 非破坏性：check 不改工作区、不自动格式化
#   2. 可重复：同输入同结果，不依赖执行顺序
#   3. 可离线：依赖已安装时无需网络
#   4. 失败即非零退出
#   5. 先静态后测试
#
# 用法：复制到项目根，按项目实际脚本调整 RUN_SMOKE / RUN_E2E。

SHELL := /bin/bash
VENV    := .venv
BIN     := $(VENV)/bin
PY      := $(BIN)/python3
PYTEST  := $(BIN)/pytest
RUFF    := $(BIN)/ruff
PYRIGHT := $(BIN)/pyright

.DEFAULT_GOAL := help
.PHONY: help install format lint type test check smoke e2e clean

help:
	@echo "make install  安装依赖（含 dev）"
	@echo "make format   自动格式化（仅此命令会修改文件）"
	@echo "make check    门禁：格式检查 + lint + 类型 + 单元 + 集成"
	@echo "make smoke    启动应用并从 HTTP 边界验证"
	@echo "make e2e      Playwright 端到端（Web 项目）"

install:
	uv sync --frozen --extra dev

## 唯一允许修改源文件的命令
format:
	$(RUFF) format .

## 以下三条为只读检查，可单独调用便于定位
lint:
	$(RUFF) check .

type:
	$(PYRIGHT)

test:
	$(PYTEST) -q

## 门禁：顺序固定，任一步失败即退出（make 默认行为）
check:
	@echo "== format check =="
	$(RUFF) format --check .
	@echo "== lint =="
	$(RUFF) check .
	@echo "== typecheck =="
	$(PYRIGHT)
	@echo "== tests =="
	$(PYTEST) -q

## 需要真实启动应用；由 scripts/smoke_test.sh 负责起停与断言
smoke:
	./scripts/smoke_test.sh

e2e:
	cd web && npm run e2e

clean:
	rm -rf .pytest_cache .ruff_cache
