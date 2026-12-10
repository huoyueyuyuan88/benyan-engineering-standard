<!-- 修订提案：替换 standards/04-api.md。原文全部保留，新增「错误码目录」「幂等」「并发控制」「分页与排序」「超时、重试与限流」五节。 -->

# API

默认前缀 `/api/v1/`，资源使用复数名词。GET 查询、POST 创建或动作、PUT 完整替换、PATCH 局部更新、DELETE 删除。使用 200、201、204、400、401、403、404、409、422、500、503 等合理状态码。成功默认直接返回业务对象；分页返回 `items`、`page`、`page_size`、`total`。不要加入无意义的 `success/code/message/data` 包装。

版本号只出现在路径前缀，不在 header 或 query 里重复表达。同一资源的创建、查询、更新、删除保持路径一致，动作用子路径（`POST /api/v1/tasks/{id}/cancel`）。

## 错误码目录

`code` 使用 `SCREAMING_SNAKE_CASE`，结构为 `<领域>_<原因>`（`TASK_NOT_FOUND`、`INVOICE_ALREADY_PAID`）。code 一旦发布即为契约：**不得改变已有 code 的语义**，不得为同一原因新增同义 code。新增 code 必须登记在仓内 `docs/error-codes.md`，包含 code、HTTP 状态、含义、建议处理方式。

`details` 的形状按场景固定：

- 422 校验失败：`[{"field": "email", "reason": "invalid_format"}]`，`field` 用点号表示嵌套（`items[0].name`）。
- 409 冲突：`{"conflict_with": "version", "current": "..."}`。
- 429 限流：`{"retry_after_seconds": 30}`，同时返回 `Retry-After` header。

`message` 只供开发者阅读与日志留痕，不承载最终用户文案；用户展示文案由前端按 `code` 映射（见[可访问性与国际化](20-accessibility-i18n.md)）。

## 幂等

非幂等且会产生副作用的写接口（创建订单、支付、发消息、触发外部回调）**必须支持 `Idempotency-Key` header**。约定：

- 同 key + 同 body，在保留窗口内（默认 24 小时）返回首次处理结果与相同状态码，不重复执行。
- 同 key + 不同 body 返回 409，不得静默覆盖。
- key 由客户端生成（UUID），作用域为"单客户端 + 单端点"。
- 服务端持久化 key 与结果摘要，不得只存内存。

未被重试风险覆盖的纯 GET 与天然幂等的 PUT/DELETE 不需要该 header。

## 并发控制

可变资源在响应中返回 `updated_at` 或整数 `version`。更新时可带 `If-Match`（ETag 或 version），版本不匹配返回 **412**（或 409，项目内择一并固定），`details` 给出当前版本，由客户端决定重取或合并。

禁止只做"读—改—写"而不校验版本，这会造成丢失更新。删除采用软删或 `If-Match` 保护，不对外暴露"任意覆盖"的写路径。

## 分页与排序

`page_size` 默认 20，上限 100；超过上限返回 400，**不静默截断**。`page` 从 1 开始。`total` 在偏移分页中必须返回。

数据量可能很大的列表（流水、日志、消息、审计）必须提供游标分页：请求 `cursor` + `limit`，响应 `items` + `next_cursor`，`next_cursor` 为 null 表示结束；此模式下 `total` 可不返回。偏移分页与游标分页不得混用同一端点。

排序用 `sort` 参数，值为字段名，前缀 `-` 表示降序（`sort=-created_at`）；只允许白名单字段。过滤用同名 query 参数，多值用重复参数。分页、排序、过滤的参数名在所有资源上保持一致。

## 超时、重试与限流

服务端对外部依赖必须设显式超时（见[性能与容量](19-performance.md)）。客户端视角：接口应保证在合理时间内返回，长耗时任务改为"创建任务 → 返回 202 + 任务 id → 轮询或回调"，不要用长连接挂着。

认证接口、写接口与代价高的查询必须限流，超限返回 429 + `Retry-After`。限流维度（按用户、IP 或租户）需在项目规则中写明。

> 契约的价值在于调用方不需要读你的实现就能正确使用，也不需要在你升级后重写。
