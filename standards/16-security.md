# 安全

安全是默认要求，不是"后续加固"。以下条目适用于所有 Profile；Demo 可以不实现完整认证，但不得关闭已声明的安全约束。

## 认证与授权

认证回答"你是谁"，授权回答"你能做什么"，两者必须分离，且都在服务端判定。前端隐藏按钮不是授权。默认采用短期访问令牌（Bearer JWT，建议 ≤ 15 分钟）加可撤销的刷新令牌；会话 Cookie 场景必须 `HttpOnly`、`Secure`、`SameSite=Lax` 或更严。

每条受保护接口显式声明所需权限，缺省即拒绝。**对象级权限必须逐次校验**：不能只判断"已登录"，必须判断"该用户对这个资源有权限"。禁止把鉴权建立在客户端传入的 `user_id`、`tenant_id` 或角色字段上。

## 输入与输出

所有外部输入视为不可信，包括 query、body、header、cookie、文件名、路径参数、上游回调与 LLM 输出。用 Pydantic 模型或等价机制在边界完成类型与范围校验，禁止在校验前进入业务层。

- 数据库访问一律参数化；禁止字符串拼接 SQL，包括 `ORDER BY`、`LIMIT` 与表名。
- 输出到 HTML 时由框架自动转义；需要富文本时使用白名单过滤，禁止自研正则过滤。
- 不得把用户输入拼进 shell、模板表达式、`eval`、反序列化入口或任何动态执行路径。
- 文件路径必须规范化后校验前缀，禁止直接拼接用户提供的文件名。

## 浏览器侧

- CORS 只允许明确列出的源；不得使用 `Access-Control-Allow-Origin: *` 配合 `Allow-Credentials`。
- 使用 Cookie 认证时，写操作必须启用 CSRF 防护（双提交 Cookie 或同源头校验），`SameSite=None` 需有明确理由。
- 设置 `X-Content-Type-Options: nosniff`、`Referrer-Policy: strict-origin-when-cross-origin`；生产环境配置 CSP，至少禁止 `unsafe-eval`。`X-Frame-Options` 或 CSP `frame-ancestors` 按是否需要被嵌入决定。
- 令牌不得写入 `localStorage` 中长期保存；优先内存加刷新令牌，或 `HttpOnly` Cookie。

## 常见攻击面

上传：限制类型（按内容嗅探，不只看扩展名）、大小、数量；重命名存储，禁止可执行权限，禁止落在 Web 根目录下直接访问。SSRF：外部 URL 必须走白名单或域名解析后拒绝内网地址段。越权：见上文对象级权限。注入：见上文参数化。日志与错误：不得回显或记录敏感数据（见[日志与可观测性](06-logging-observability.md)）。限流：认证接口与代价高的接口必须限流，超限返回 429 并带 `Retry-After`。

## 密码与密钥

密码使用 Argon2id 或 bcrypt（cost ≥ 12）哈希，禁止自研、禁止 MD5/SHA1、禁止明文与可逆加密。密钥、私钥、Token 一律不入 Git、不进镜像、不写日志；生产密钥由密钥管理服务或环境变量注入，遵循[配置与 Secret](07-configuration-secrets.md)。密钥必须有轮换方案与责任人；发现泄露按"先吊销后排查"处理，不做静默替换。

## 依赖与漏洞

新增依赖须遵守[依赖与供应链](17-dependencies-supply-chain.md)。已知高危漏洞不得随发布上线；安全公告的处理时限见该规范的 CVE 响应约定。

## 最小权限

数据库账号按用途分离（读写/只读/迁移），应用账号不得拥有 DDL 权限。云资源与第三方 API 按功能授予最小范围，禁止共用一把全权限密钥。容器不以 root 运行，基础镜像固定版本。

## 默认配置基线

以下是可执行的默认值。项目可加严；放松须写 ADR（见[架构决策与例外](22-adr-exceptions.md)），并给出替代验证方式。

| 项 | 默认值 | 说明 |
|---|---|---|
| 访问令牌 TTL | 15 分钟 | 超过 60 分钟须有理由 |
| 刷新令牌 TTL | 14 天 | 必须可撤销；按用户与设备记录 |
| JWT 算法 | `RS256`（或 `ES256`） | 校验时**固定** algorithms 白名单，禁止 `none`，禁止接受 `HS*` 与 `RS*` 混用 |
| JWT 必需声明 | `exp`、`iat`、`iss`、`aud`、`sub` | 缺一即拒绝；`aud` 与 `iss` 必须比对 |
| 时钟偏差容忍 | 60 秒 | 不得为省事放宽到分钟级 |
| 密码哈希 | Argon2id（m=19456, t=2, p=1）或 bcrypt cost 12 | 参数写入配置并记录在 ADR |
| 会话 Cookie | `HttpOnly; Secure; SameSite=Lax; Path=/` | `SameSite=None` 必须配 CSRF 防护 |
| CORS 允许源 | 显式列表，从配置读取 | 禁止 `*`；带凭证时更严禁 `*` |
| 请求体上限 | 1 MB（普通接口）；上传接口另设 | 超限返回 413，不读入内存后再丢弃 |
| 上传单文件上限 | 10 MB；单请求 ≤ 5 个 | 按业务调整，须写入项目规则 |
| 上传类型 | 白名单 + 内容嗅探（magic bytes） | 扩展名不作为唯一依据 |
| 登录限流 | 每 IP 10 次/分钟，每账号 5 次/分钟 | 超限 429 + `Retry-After` |
| 写接口限流 | 每用户 60 次/分钟（默认） | 按业务调整 |
| 外部调用超时 | 连接 3 秒 / 读取 5 秒 | 必须显式设置，不用库默认 |
| HSTS | `max-age=31536000; includeSubDomains` | 仅 HTTPS 站点；前置 CDN 时同样配置 |
| CSP | `default-src 'self'; script-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'self'` | 需要内联脚本时用 nonce，不加 `unsafe-inline` |
| 安全响应头 | `nosniff`、`Referrer-Policy: strict-origin-when-cross-origin`、`X-Frame-Options: DENY`、`Permissions-Policy` 收敛 | 由中间件统一注入，不逐处手写 |
| 日志脱敏范围 | 见[数据治理](21-data-governance.md)脱敏表 | 在序列化层统一处理 |

## 参考实现

`templates/security/` 提供两套可直接取用的实现，落实上表：

- `fastapi/`：`middleware.py`（Request ID + 安全响应头 + CORS）、`auth.py`（JWT 校验与对象级权限）、`ratelimit.py`、`uploads.py`（内容嗅探）、`ssrf.py`（出站 URL 校验）。
- `spring/`：`SecurityConfig.java`（过滤器链与响应头）、`RequestIdFilter.java`（MDC 传递）、`RestExceptionHandler.java`（统一错误契约）、`ObjectAccessGuard.java`（对象级权限）。
- `edge/nginx-security-headers.conf`：由反向代理统一注入响应头与请求体上限。

参考实现是默认值而非唯一写法；替换实现须满足同一组断言，并保留对应的检查清单条目。

> 安全不是一道可跳过的关卡，而是一条贯穿每次提交的约束。判断标准始终是：攻击者能否用别人给的参数，读到或改到不属于他的东西。
