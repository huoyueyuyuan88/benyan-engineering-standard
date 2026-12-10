# Changelog

## v2.2.0

### 新增

- 新增 `standards/16-security.md`：认证与授权分离、逐次对象级权限校验、输入输出处理、CORS/CSRF 与安全响应头、上传与 SSRF、密码与密钥生命周期、最小权限。安全此前只以"日志不得记录 Token"的形式出现两次，属 L0 空缺。含可直接执行的默认配置基线表（令牌 TTL、JWT 算法白名单、Cookie 标记、CORS、请求体上限、上传上限、限流额度、HSTS/CSP）。
- 新增 `standards/17-dependencies-supply-chain.md`：锁文件必须入库、CI 用锁文件安装、新增依赖四项准入、镜像源固定、SBOM、按 CVSS 分档的 CVE 修复时限。明确"版本区间只表达兼容意图，真实版本由锁文件决定"。
- 新增 `standards/18-cicd-release.md`：流水线五阶段与门禁映射、不可变制品、语义化版本与不可变 tag、发布与回滚、数据库迁移 expand/contract 三次发布法、Feature Flag 生命周期与清理期限。
- 新增 `standards/19-performance.md`：默认延迟预算（单条读 p95 ≤ 200 ms、列表 ≤ 300 ms、写 ≤ 500 ms、LCP ≤ 2.5 s）、分页与查询纪律、N+1 与索引、外部调用超时与有限重试、缓存四要素、容量基线。
- 新增 `standards/20-accessibility-i18n.md`：WCAG 2.2 AA 基线（键盘可达、焦点可见、对比度 4.5:1、reduced motion、表单标签）、文案走 i18n 资源、`error.message` 不承载用户文案而由前端按 code 映射、UTC + ISO 8601 与 locale 格式化分工、CJK 排版。与 `13-ui-design-system.md` 互补而不重叠。
- 新增 `standards/21-data-governance.md`：数据四级分类（L1 公开 / L2 内部 / L3 敏感 PII / L4 受限）、PII 清单与 `docs/data-inventory.md`、留存与删除的派生存储处理、日志与错误体脱敏对照、加密备份与季度恢复演练、导出与三方共享。
- 新增 `standards/22-adr-exceptions.md`：ADR 触发条件、`docs/adr/NNNN-slug.md` 命名与四种状态、与 `AGENTS.md` 的分工、规范例外登记表与季度复核。回应此前 5 处"例外须写明理由"但无载体的问题。
- 新增 `templates/security/{fastapi,spring,edge}/`：两套参考实现与边缘配置，落实 `16` 的默认基线——Request ID 中间件、安全响应头、CSP、CORS 校验、JWT 固定算法与必需声明、对象级权限、限流 429 契约、上传内容嗅探、SSRF 出站校验、统一错误契约。
- 新增 `templates/ci/github-actions.yml`：与 `18` 五阶段对应的流水线，含锁文件校验、迁移可执行性、真实启动后 `/ready` 探活、smoke、Playwright、依赖漏洞扫描与 SBOM。
- 新增 `checklists/security-review.md`（26 项）、`checklists/production-readiness.md`（24 项）。
- 新增 `templates/adr.md`、`templates/Makefile`（`make check` 参考实现）。

### 修订

- 修订 `standards/04-api.md`：新增错误码目录（`<领域>_<原因>`，语义不得变更，登记于 `docs/error-codes.md`）、422 与 409 的 `details` 固定形状、`Idempotency-Key` 幂等约定、`If-Match` 并发控制与 412、`page_size` 默认 20 上限 100（超限返回 400，不静默截断）、游标分页、`sort` 与过滤约定、429 + `Retry-After`。
- 修订 `standards/06-logging-observability.md`：日志级别语义（`INFO` 不得含请求体与响应体）、生产默认 `INFO`、错误日志不采样、留存至少 30 天（审计类 180 天）、RED 指标与标签基数限制、W3C Trace Context、`/health`（存活，不查依赖）与 `/ready`（可用，查依赖）语义分离。`15-web-frontend.md` 的 `/api/v1/health` 与 Compose healthcheck 因此有了明确语义。
- 修订 `standards/09-testing-verification.md`：单元/集成/端到端三层与各层 mock 边界、测试数据独立且可注入、flaky 24 小时隔离一周修复且**禁止重跑掩盖**、按风险设覆盖率口径（金额/权限/状态机/外部适配 ≥ 80%，不设全局数字）、`check`/`smoke`/`e2e` 命令矩阵。
- 修订 `standards/10-code-quality.md`：`pyright` 默认由 `basic` 提升为 `standard`，核心域加文件级 `strict`；`ruff` 规则集在 `E,F,I,UP,B` 基础上增加 `S,ASYNC,RUF,SIM` 并要求逐条理由豁免；`make check` 增加 `ruff format --check`；给出门禁五条契约（非破坏性、可重复、可离线、失败非零、先静态后测试）；补复杂度与文件规模阈值。
- 修订 `templates/AGENTS.md`：补占位符结构与「规范例外」登记表。
- 修订 `checklists/release.md`：5 项 → 20 项，分代码与门禁、变更与版本、数据库与配置、验证证据、回滚与观察五组。

### 配套动作

- 三个 Starter 按新的 `10-code-quality.md` 基线更新 `pyproject.toml` / `build.gradle`，并增加 `.github/workflows/ci.yml` 与 `Makefile`。
- `benyan-fastapi-starter` 补 `uv.lock`，CI 改用锁文件安装。
- `pyright` 由 `basic` 提到 `standard` 会暴露既有类型问题，按模块分批推进；降级须写 ADR，不得整体关闭类型检查。

## v2.0.0

- 将 AI 研发协作制度从 Engineering Standard 中彻底拆出；删除 `standards/12-ai-collaboration.md`，本仓库不再定义 Orchestrator / Worker / Independent Verifier、Task Board、RC、handoff、PASS 权限或 Agent failover。
- README、Git 交付、Definition of Done、新项目 SOP、AGENTS 模板和检查清单回归纯软件工程职责，不再复制 AI 工作流。
- 保留独立复核作为通用工程质量手段，但不规定具体角色、Harness、模型或调度机制。
- 这是职责边界调整：AI 协作流程由独立制度或工具维护，具体项目按需要接入。

## v1.3.5

- 明确 Git 交付边界：Independent Verifier PASS 前不创建正式 implementation commit；Developer 实现、自检与 RC 修复保持在同一稳定 Workspace 中，由 Verifier 验收完整 diff。
- 明确 Task 是交付边界、RC 不是版本边界；PASS 后再一次性形成最终 implementation commit，并由 Orchestrator 记录 accepted commit/baseline。
- 仅在真实跨会话、跨机器或长时间中断恢复风险下允许 checkpoint commit，且不得替代最终通过验收的正式交付。

## v1.3.4

- 将执行平台与研发协议解耦：Orca、Paseo 等 harness 仅属于运行时上下文，不进入 Task / Board / Gate 等协议状态。
- Orchestrator 只使用当前 Run 明确指定的 execution backend；未指定时停止在调度准备状态，不根据历史示例或仓库记录自行推断平台。
- 明确平台、模型、effort 与运行模式均为可替换资源，角色合法性来自职责边界与独立性。

## v1.3.3

- 统一 PostgreSQL 主版本基线为 16，并要求开发、测试、CI、Compose 与交付环境保持主版本一致。
- Fast Track 与 Java Track 显式采用 PostgreSQL 16；禁止使用 `postgres:latest`。
- 项目若因既有验证或兼容约束使用 PostgreSQL 17，须在项目规则中明确说明并保持全链路版本一致。

## v1.3.2

- 收敛 Task Board 粒度：Board 只持久化跨会话仍有调度价值的阶段状态、依赖、推进策略、阻塞/决策点和最终验收结果；RC、Verifier 轮次、当前 Agent 身份等短期执行态默认由 Orchestrator 会话维护。
- 推荐 Board 使用 `READY / IN PROGRESS / BLOCKED / DONE`，需要人工裁决 Gate 时增加 `DECISION REQUIRED`；正式验收与 RC 修复通常属于 `IN PROGRESS` 内部过程。
- 明确 Harness 设计原则：优先约束权力边界、不可逆风险和验收结果，不因假设模型会犯错而预先堆叠细粒度状态与操作规则；实践中反复出现的错误再补具体约束。

## v1.3.1

- 补齐 Agent failover 的真实边界：实践暴露 transport/connection 故障、超时或会话异常不代表旧执行端停止；移交写入权前须先确保前任停止或失去当前 Workspace 写入能力，并始终维持单一有效 Developer。
- 增加异常文件变化时暂停写入、查明并收回多余写入资格、确认 Workspace 稳定后再继续的要求；正式验收前确认 Developer 自检、无其他可能写入者和交付稳定，验收期间保持内容不变。

## v1.3.0

- 收敛 AI 协作记录职责：Task 定义工作、Board 管状态、Workspace/Git 留成果、Agent activity 留过程、Verifier 提供完成证据。
- 明确 Orchestrator、Developer、Independent Verifier 的职责，以及 PASS/RC/BLOCKED 和中断接续规则；正常流程移除 `PROGRESS.md` 与最终任务 commit 依赖。
- 补充独立验收证据闭环与任务粒度要求。
- 已有 `PROGRESS.md` 可保留作历史记录；新任务按本版规则执行，无需继续更新；以下 v1.2.0 及更早条目仅为历史记录。

## v1.2.0

- 明确 Developer 与 Independent Verifier 职责：Developer 不得宣布或代写 PASS，内部 reviewer 不构成独立验收。
- PASS 由 Verifier 本人写入 `PROGRESS.md` 并创建最终任务 commit；Verifier 只读交付内容，push / merge 默认人工授权。
- 新增 `templates/PROGRESS.md`，同步 Git 交付、Definition of Done、独立验收清单、AGENTS 模板与新项目 SOP。

## v1.1.0

- 增加唯一共享 Web 前端规范、Fast Track 与 Java Track Profile。
- 明确纯 API、快速 Web、企业 Java Web 的项目入口和新项目 SOP。

## v1.0.0

- 建立工程规范、模板、验收清单并纳入官方 UI Design System 快照。
