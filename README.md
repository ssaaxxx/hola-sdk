# Hola 官方 SDK

两个客户端均使用个人 API 令牌。登录网站，从「开发者中心 → 个人 API 令牌」创建令牌，为应用授予所需的最少权限。完整令牌只显示一次。果果收款须另外申请开通，查询余额只需「果果账户」只读权限。

[下载最新稳定版 ZIP](https://github.com/ssaaxxx/hola-sdk/releases/latest/download/hola-sdk.zip) · [版本记录和安装包](https://github.com/ssaaxxx/hola-sdk/releases) · [查看变更](CHANGELOG.md)

从 GitHub Releases 下载所需版本的 Python wheel 或 NuGet 包，也可以解压稳定版 ZIP，在 `hola-sdk-release/` 下使用两种语言的源码。每个版本的 `SHA256SUMS.txt` 列出以上三个文件的校验值。

| 语言 | 运行环境 | 接入 | 目录 |
| --- | --- | --- | --- |
| Python | 3.11 及以上，标准库 | [安装和示例](python/README.md) | `python/` |
| C# | .NET 8 及以上，无第三方依赖 | [引用和示例](csharp/README.md) | `csharp/` |

需要固定版本时，请在发布记录中选择具体版本并保留对应文件。[主分支源码](https://github.com/ssaaxxx/hola-sdk/archive/refs/heads/main.zip)解压到 `hola-sdk-main/`，可能包含尚未正式发布的改动。使用新增方法前，请确认目标站点已支持对应接口。

在本说明所在目录运行 `python -m pip install ./python` 安装 Python 客户端。C# 应用可运行 `dotnet add ../MyApp/MyApp.csproj reference ./csharp/Hola.Sdk/Hola.Sdk.csproj`，请将示例中的应用项目路径换成实际值。

- 客户端构造时必须显式传入网站根地址和令牌原文。示例从 `HOLA_BASE_URL` 和 `HOLA_API_TOKEN` 读取。地址可含部署子路径，末尾省略 `/api`。使用 HTTPS，仅本机调试可用 HTTP。
- SDK 仅支持接受个人 API 令牌的 HTTP 接口。可调用的操作取决于账号资格及令牌的模块权限。网站会话、个人令牌管理和 WebSocket 请参照站内 `/docs/api`。
- 不自动跟随重定向或重试写入。遇到网络中断、超时或失败，请按站内 `/docs/api/reference` 的接口说明核实原业务结果和重发条件。响应中如有请求编号，可在「个人 API 令牌 → 调用日志」查询。

## 选择入口

从 1.3.0 开始，同一个包提供两个入口。应用代码用 `HolaApp` 操作会话、订单和地块。需要逐项控制请求参数时，可以取出它的 `HolaClient`。两层共享连接、账号、超时与重试配置。已有项目可以继续单独使用 `HolaClient`。

| 用法 | Python | C# |
| --- | --- | --- |
| 创建应用 | `with HolaApp(base_url, token) as app:` | `using var app = new HolaApp(baseUrl, token);` |
| 访问底层客户端 | `client = app.api` | `var client = app.Api;` |

Python 异步入口为 `async with AsyncHolaApp(base_url, token) as app:`，此时 `app.api` 是 `AsyncHolaClient`。退出作用域时由应用管理连接，底层客户端无需重复释放。

## 常用业务操作

| 任务 | Python | C# |
| --- | --- | --- |
| 精确查找账号 | `user = app.users.find("alice")` | `var user = await app.Users.FindAsync("alice");` |
| 读取会话列表 | `app.chats.list()` | `await app.Chats.ListAsync()` |
| 最新一条 | `chat.latest()` | `await chat.LatestAsync()` |
| 打开会话 | `chat = app.chats.open(chat_id)` | `var chat = await app.Chats.OpenAsync(chatId);` |
| 发送文字 | `receipt = chat.send("周末见")` | `var receipt = await chat.SendAsync("周末见");` |
| 查看最近消息 | `chat.history(limit=20)` | `chat.HistoryAsync(limit: 20)` |
| 回复一条消息 | `message.reply("收到")` | `await message.ReplyAsync("收到");` |
| 今日收入 | `app.wallet.today().income` | `(await app.Wallet.TodayAsync()).Income` |
| 按单号和预期金额批量查单 | `app.payments.get_many(expected)` | `await app.Payments.GetManyAsync(expected)` |
| 查询余额 | `app.wallet.balance()` | `await app.Wallet.BalanceAsync();` |
| 查最近七天账单 | `app.wallet.statement(days=7)` | `app.Wallet.StatementAsync(days: 7)` |
| 读取农场 | `farm = app.farm.load()` | `var farm = await app.Farm.LoadAsync();` |
| 按需读取库存 | `farm.inventory()` | `await farm.InventoryAsync();` |
| 读取未读通知 | `app.notifications.unread()` | `app.Notifications.UnreadAsync()` |

只在访问网络时等待。Python 异步调用使用 `await` 和 `async for`，C# 通过 `await foreach` 遍历。读取消息历史不会自动标记已读或下载附件。

高层文字、图片、文件发送和转发都返回 `SentMessage`，包含会话、操作编号、消息编号和序号。上传文件或图片时还会附带媒体回执。批量查单的 `expected` 是订单号到预期金额的映射，一次 1 至 20 项。结果不全或金额不符时停止交付，按原单号核对。

## 直接使用资源接口

下面的 `client` 可以来自应用，也可以单独构造。资源方法允许指定分页、操作编号和请求字段。消息、账单等业务对象通过 `raw` 或 `Raw` 提供原始响应数据。

| 操作 | Python | C# |
| --- | --- | --- |
| 查询余额 | `client.wallet.get_balance()` | `await client.Wallet.GetBalanceAsync()` |
| 读取钱包 | `client.wallet.get()` | `await client.Wallet.GetAsync()` |
| 按同一快照遍历账单 | `client.wallet.iter_statement(start=start, end=end)` | `client.Wallet.IterateStatementAsync(start, end)` |
| 生成待支付订单的付款链接 | `client.collections.get_payment_url(order)` | `client.Collections.GetPaymentUrl(order)` |
| 等待并核对订单 | `client.collections.wait_for_payment(order_no, expected_amount=amount)` | `await client.Collections.WaitForPaymentAsync(orderNo, amount)` |
| 核对收款单 | `client.collections.get_order(order_no)` | `await client.Collections.GetOrderAsync(orderNo)` |
| 查询未读数 | `client.conversations.get_unread_count()` | `await client.Conversations.GetUnreadCountAsync()` |
| 查看消息 | `client.messages.get(chat_id, message_id)` | `await client.Messages.GetAsync(chatId, messageId)` |
| 查询上传额度 | `client.media.get_quota()` | `await client.Media.GetQuotaAsync()` |
| 从本地发送文件 | `client.messages.send_file(chat_id, file=path, operation_id=op)` | `await client.Messages.SendFileAsync(chatId, path, op)` |
| 设置农场通知免打扰 | `client.notifications.set_muted("farm", muted=True)` | `await client.Notifications.SetMutedAsync("farm", muted: true)` |

写入需要对应模块的读写权限。Python 用命名参数表达操作，C# 对复杂命令使用强类型请求对象。

- 开收款单前，先在业务系统中保存订单号、金额和用途。开单超时后，先按该订单号查单。
- 每次省略操作编号发送都是一条新消息。需要可靠重试时，用 `chat.prepare_send(text)` 或 `chat.PrepareSend(text)` 先生成请求，按站点和账号保存导出的 JSON，确认保存成功再提交。重试复用原请求。
- 上传和发送分两步完成。用 `on_uploaded` 或 `onUploaded` 先保存回执。发送失败时，可用原回执和编号继续发送。群聊同时保留确认时的入群序号。
- Python 同步调用可用 `with HolaClient(...)` 复用连接，异步调用使用 `async with AsyncHolaClient(...)`。分页方法分别用 `for` 或 `async for` 遍历。C# 使用 `await foreach`。
- 只读重试默认关闭。需要时将 Python 的 `max_read_retries` 或 C# 的 `MaxReadRetries` 设为 1 至 3。写请求和流式传输始终由接入方决定如何恢复。

## 版本与兼容性

包版本在 Python 的 `pyproject.toml` 和 C# 的 `Hola.Sdk.csproj` 中，两种语言同步发布。API 契约日期由 `hola_sdk.API_VERSION` 和 `HolaClient.ApiVersion` 表示，标识生成时所用的接口说明。升级网站后，已有调用应继续运行。新增功能需要站点和本地 SDK 都已支持。

| 版本变化 | 适用范围 | 调用方如何处理 |
| --- | --- | --- |
| 修订号，如 1.0.0 → 1.0.1 | 兼容修复，保留公开调用方式 | 可直接更新，复验受影响的业务 |
| 次版本，如 1.0.0 → 1.1.0 | 新方法、可选参数或可选响应字段 | 旧代码继续使用，需要新功能时再接入 |
| 主版本，如 1.x → 2.0.0 | 移除或更改已发布的用法 | 按迁移说明切换，先验证再替换 |

例如 1.1.0 增加钱包单笔提醒门槛，原来的收支范围设置继续可用。只有主动调用 Python 的 `client.notifications.set_wallet_threshold(threshold=100)` 或 C# 的 `await client.Notifications.SetWalletThresholdAsync(threshold: 100)` 才会写入个人门槛。

已发布用法进入废弃期时，升级说明会列出受影响的接口、替代方法、迁移示例和预计停止支持的日期。迁移期内仍可使用原有调用。升级前请先核对未完成的写请求，沿用原操作编号或订单号。
