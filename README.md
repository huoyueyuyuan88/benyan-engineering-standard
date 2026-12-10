# BenYan Engineering Standard

版本：v2.0.0。本仓库是 BenYan Demo、原型与初始产品的通用**软件工程规范**权威来源。按需求使用，不要求每个项目拥有所有层。

```text
                   BenYan Engineering Standard
                            │
                Shared Web Frontend Standard
                            │
               ┌────────────┴────────────┐
               │                         │
          Fast Track                Java Track
               │                         │
      FastAPI / Uvicorn          Spring Boot
               │                         │
benyan-webapp-starter     benyan-java-webapp-starter
```

纯 API / Agent / Backend 项目使用 `benyan-fastapi-starter`。快速 Web 产品使用 `benyan-webapp-starter`；已有 Java 体系或明确要求 Java 的 Web 项目使用 `benyan-java-webapp-starter`。两条 Web 路线共享一套前端规范与 API 契约，差别是工程选择，不是质量等级；FastAPI 同样可以用于生产。

通用规范提供默认值。Starter 继承通用规范，具体项目再继承 Starter；项目 `AGENTS.md` 可以显式覆盖通用默认值，冲突时以明确的项目规则为准，偏离须记录工程理由。

从 [原则](standards/00-principles.md)、[共享 Web 前端规范](standards/15-web-frontend.md) 和 [Fast Track](profiles/fast-track.md) / [Java Track](profiles/java-track.md) 开始；新项目参见 [操作 SOP](docs/new-project.md)。UI 唯一权威来源是本仓库 `design-system/` 内的 BenYan AI Design System。

## 规范索引

| 编号 | 规范 | 一句话 |
|---|---|---|
| 00 | 原则 | 可读、可改、可验证、可追踪、可交接 |
| 01 | 技术基线 | 先选路线，再谈实现 |
| 02 | 项目结构 | 层次由复杂度决定，不由模板决定 |
| 03 | 命名 | 名称表达业务含义 |
| 04 | API | `/api/v1`、REST、统一错误、稳定契约 |
| 05 | 错误 | 状态码表类别，code 供程序判断 |
| 06 | 日志与可观测性 | 结构化、带 request_id、不落敏感信息 |
| 07 | 配置与 Secret | 环境分离，生产 fail fast |
| 08 | 数据库与迁移 | UTC、ISO 8601、变更必有迁移 |
| 09 | 测试与验证 | 分层、真实边界、可复查证据 |
| 10 | 代码质量 | `make check` 是代码级门禁 |
| 11 | Git 与交付 | 小而完整、可追溯 |
| 13 | UI Design System | 唯一权威源是本仓库 `design-system/` |
| 14 | Definition of Done | 完成意味着可验证 |
| 15 | 共享 Web 前端 | 两条路线共用的前端契约与 Compose 基线 |
| 16 | 安全 | 认证授权分离、对象级权限、默认配置基线 |
| 17 | 依赖与供应链 | 锁文件、SBOM、CVE 响应时限 |
| 18 | CI/CD 与发布 | 五阶段门禁、不可变制品、可回滚 |
| 19 | 性能与容量 | 延迟预算、查询纪律、缓存失效 |
| 20 | 可访问性与国际化 | WCAG 2.2 AA、文案走资源、locale 格式化 |
| 21 | 数据治理与隐私 | 数据分级、留存删除、脱敏与备份演练 |
| 22 | 架构决策与例外 | ADR 记"为什么"，AGENTS.md 记"现在是什么" |

> **编号 12 有意空缺。** v2.0.0 已将 AI 研发协作制度（角色、Task Board、RC、handoff、PASS 权限）从本仓库拆出，由独立制度或工具维护。此处不复用该编号，也不在本仓库重新定义该流程。

本仓库只定义软件工程基线、代码质量、测试、Git、交付和 Definition of Done，不定义 Agent / Orchestrator / Worker / Verifier、Task Board、RC、handoff 或其他 AI 研发协作流程。此类流程由独立的协作制度或工具维护，具体项目按需要接入，不在 Engineering Standard 中复制。
