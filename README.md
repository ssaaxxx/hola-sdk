# Hola 官方 SDK

两个客户端均使用个人 API 令牌。登录网站，从「开发者中心 → 个人 API 令牌」创建令牌，为应用授予所需的最少权限。完整令牌只显示一次。果果收款须另外申请开通，查询余额只需「果果账户」只读权限。

| 语言 | 运行环境 | 接入 | 服务端提供的源码包 |
| --- | --- | --- | --- |
| Python | 3.11 及以上，标准库 | [安装和示例](python/README.md) | `/developer/sdk/python.zip` |
| C# | .NET 8 及以上，无第三方依赖 | [引用和示例](csharp/README.md) | `/developer/sdk/csharp.zip` |

在「开发者中心 → SDK」下载与当前网站契约匹配的源码包。下载需要网站会话，压缩包中不含站点地址、令牌或用户数据。

也可以从本说明所在的目录直接安装。Python 运行 `python -m pip install ./python`。C# 运行 `dotnet add <你的项目.csproj> reference ./csharp/Hola.Sdk/Hola.Sdk.csproj`，将项目路径换成实际值。

- 客户端构造时必须显式传入网站根地址和令牌原文。示例从 `HOLA_BASE_URL` 和 `HOLA_API_TOKEN` 读取。地址可含部署子路径，末尾省略 `/api`。使用 HTTPS，仅本机调试可用 HTTP。
- OpenAPI 每个操作的 `security` 决定是否生成方法，只有声明 `personalToken` 的 HTTP 接口纳入 SDK。可调用的操作还取决于账号资格及令牌的模块权限。网站会话、个人令牌管理和 WebSocket 请参照站内 `/docs/api`。
- 不自动跟随重定向或重试写入。遇到网络中断、超时或失败，请按站内 `/docs/api/reference` 的接口说明核实原业务结果和重发条件。响应中如有请求编号，可在「个人 API 令牌 → 调用日志」查询。

## 从业务操作开始

两个 SDK 使用同一套资源和操作名。以下假定已按各语言的接入说明创建 `client`。只查余额和未读数时可直接拿整数，需要其他字段时使用返回完整对象的方法。

| 操作 | Python | C# |
| --- | --- | --- |
| 查询余额 | `client.wallet.get_balance()` | `await client.Wallet.GetBalanceAsync()` |
| 读取钱包 | `client.wallet.get()` | `await client.Wallet.GetAsync()` |
| 核对收款单 | `client.collections.get_order(order_no)` | `await client.Collections.GetOrderAsync(orderNo)` |
| 查询未读数 | `client.conversations.get_unread_count()` | `await client.Conversations.GetUnreadCountAsync()` |
| 查看消息 | `client.messages.get(chat_id, message_id)` | `await client.Messages.GetAsync(chatId, messageId)` |
| 查询上传额度 | `client.media.get_quota()` | `await client.Media.GetQuotaAsync()` |
| 设置农场通知免打扰 | `client.notifications.set_muted("farm", muted=True)` | `await client.Notifications.SetMutedAsync("farm", muted: true)` |

写入需要对应模块的读写权限。Python 用命名参数表达操作，C# 对复杂命令使用强类型请求对象。

- 开收款单前，先在业务系统中保存订单号、金额和用途。开单超时后，先按该订单号查单。
- 每条新消息生成一次操作编号，和发送内容一起保存。重试时复用相同的操作编号及参数。

## 版本与兼容性

包版本在 Python 的 `pyproject.toml` 和 C# 的 `Hola.Sdk.csproj` 中，两种语言同步发布。API 契约日期由 `hola_sdk.API_VERSION` 和 `HolaClient.ApiVersion` 表示，标识生成时所用的接口说明。升级网站后，已有调用应继续运行。新增功能需要站点和本地 SDK 都已支持。

| 版本变化 | 适用范围 | 调用方如何处理 |
| --- | --- | --- |
| 修订号，如 1.0.0 → 1.0.1 | 兼容修复，保留公开调用方式 | 可直接更新，复验受影响的业务 |
| 次版本，如 1.0.0 → 1.1.0 | 新方法、可选参数或可选响应字段 | 旧代码继续使用，需要新功能时再接入 |
| 主版本，如 1.x → 2.0.0 | 移除或更改已发布的用法 | 按迁移说明切换，先验证再替换 |

例如 1.1.0 增加钱包单笔提醒门槛，原来的收支范围设置继续可用。只有主动调用 Python 的 `client.notifications.set_wallet_threshold(threshold=100)` 或 C# 的 `await client.Notifications.SetWalletThresholdAsync(threshold: 100)` 才会写入个人门槛。

已发布用法进入废弃期时，说明受影响的接口、建议替代方法、迁移示例和预计停止支持的日期。迁移期内保留旧调用和测试。升级前请先核对未完成的写请求，沿用原操作编号或订单号。
