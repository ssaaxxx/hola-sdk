# Hola 官方 SDK

Python 与 C# 均支持个人令牌和桌面应用授权。为其他用户开发的应用须先在「开发者中心 → 我的应用」登记并通过审核。

- Windows 上接入应用中心，用 `HolaPlatform` 通过正在运行的 Hola Chat 登录，管理动态和游玩时长、云存档、成就、排行榜，也可请用户分享应用、邀请和战绩或逐笔确认内购。
- 独立桌面应用可用 `HolaOAuth` 打开系统浏览器。两种授权入口默认都只读取本人 ID 和名称，另可申请查询果果余额。
- 个人脚本可从「开发者中心 → 个人 API 令牌」创建令牌，按模块授予所需权限。完整令牌只显示一次。果果收款须另外申请开通。

[下载最新稳定版 ZIP](https://github.com/ssaaxxx/hola-sdk/releases/latest/download/hola-sdk.zip) · [版本记录和安装包](https://github.com/ssaaxxx/hola-sdk/releases) · [查看变更](CHANGELOG.md)

从 GitHub Releases 下载所需版本的 Python wheel 或 NuGet 包，也可以解压稳定版 ZIP，在 `hola-sdk-release/` 下使用两种语言的源码。每个版本的 `SHA256SUMS.txt` 列出以上三个文件的校验值。

| 语言 | 运行环境 | 接入 | 目录 |
| --- | --- | --- | --- |
| Python | 3.11 及以上，标准库 | [安装和示例](python/README.md) | `python/` |
| C# | .NET 8 及以上，无第三方依赖 | [引用和示例](csharp/README.md) | `csharp/` |

需要固定版本时，请在发布记录中选择具体版本并保留对应文件。[主分支源码](https://github.com/ssaaxxx/hola-sdk/archive/refs/heads/main.zip)解压到 `hola-sdk-main/`，可能包含尚未正式发布的改动。使用新增方法前，请确认目标站点已支持对应接口。

在本说明所在目录运行 `python -m pip install ./python` 安装 Python 客户端。C# 应用可运行 `dotnet add ../MyApp/MyApp.csproj reference ./csharp/Hola.Sdk/Hola.Sdk.csproj`，请将示例中的应用项目路径换成实际值。

- 显式传入网站根地址，末尾省略 `/api`。使用 HTTPS，仅本机调试可用 HTTP。应用中心需要和 Hola Chat 一致的站点源地址，其他入口可含部署子路径。个人脚本示例从 `HOLA_BASE_URL` 和 `HOLA_API_TOKEN` 读取地址和令牌。
- 可调用的操作取决于账号资格和用户授予的权限。网站会话、个人令牌管理和 WebSocket 请参照站内 `/docs/api`。
- 不自动跟随重定向或重试写入。遇到网络中断、超时或失败，请按站内 `/docs/api/reference` 的接口说明核实原业务结果和重发条件。响应中如有请求编号，可在「个人 API 令牌 → 调用日志」查询。

## Windows 应用中心

从 1.4.0 起，用户点击登录时可用公开的 Client ID 连接当前 Windows 会话中的 Hola Chat。请在应用运行期间保留连接。使用 Python 的 `with`、`async with` 或 C# 的 `using` 释放它。

| 操作 | Python | C# |
| --- | --- | --- |
| 请求桌面授权 | `platform = HolaPlatform.connect(base_url, client_id)` | `using var platform = await HolaPlatform.ConnectAsync(baseUrl, clientId);` |
| 读取本人资料 | `platform.user.get()` | `await platform.User.GetAsync()` |
| 设置动态 | `platform.activity.set("旅行中")` | `await platform.Activity.SetAsync("旅行中")` |
| 暂停和恢复 | `platform.activity.pause()`、`platform.activity.resume()` | `await platform.Activity.PauseAsync()`、`await platform.Activity.ResumeAsync()` |
| 读取时长 | `platform.stats.get()` | `await platform.Stats.GetAsync()` |
| 读取存档 | `platform.cloud.load("main")` | `await platform.Cloud.LoadAsync("main")` |
| 更新成就 | `platform.achievements.report("travel", 3, 5)` | `await platform.Achievements.ReportAsync("travel", 3, 5)` |
| 查看好友榜 | `platform.leaderboards.get("distance", audience="friends")` | `await platform.Leaderboards.GetAsync("distance", audience: "friends")` |
| 邀请好友 | `platform.share.invite("一起旅行吧")` | `await platform.Share.InviteAsync("一起旅行吧")` |
| 获取内购商品 | `product = platform.store.get("star_train")` | `var product = await platform.Store.GetAsync("star_train");` |
| 请求用户确认购买 | `platform.store.purchase(product, operation_id=op)` | `await platform.Store.PurchaseAsync(product, operationId: op)` |
| 按原购买编号查单 | `platform.store.get_order(op)` | `await platform.Store.GetOrderAsync(op)` |
| 恢复永久商品与未消耗订单 | `platform.store.owned()` | `platform.Store.OwnedAsync()` |
| 确认消耗 | `platform.store.consume(receipt, operation_id=consume_op)` | `await platform.Store.ConsumeAsync(receipt, operationId: consumeOp)` |
| 撤销授权 | `platform.revoke()` | `await platform.RevokeAsync()` |

默认只申请 `profile`。表中的云存档、成就、排行榜分别需要 `cloud.save`、`achievements`、`leaderboards`，先在开发者中心申请审核，再将所需权限和 `profile` 一起传入 `scopes`。每次分享都由用户选择会话并确认，不提供后台发消息权限。

通过 `platform.app` 或 `platform.App` 复用同一份授权。接入者不能指定账号、回填时长或获取聊天登录凭据。需要支持应用中心接入的站点和新版 Hola Chat。未连接时不会自动改用浏览器。Python 也提供 `AsyncHolaPlatform`。

内购仅供应用中心安装、由当前 Hola Chat 账号启动的已上架第三方应用主进程使用。需先开通开发者收款并上架商品，无需向用户申请余额权限。每次购买由用户在 Hola Chat 确认，保存独立的购买和消耗操作编号，结果不明时按购买编号查单。恢复与去重交付见 [Python 内购](python/README.md#应用内购买) 和 [C# 内购](csharp/README.md#应用内购买)。

## 浏览器授权

从 1.4.0 起，在支持第三方应用授权的网站上，可以传入站点地址和公开的 Client ID。用户点击登录后，SDK 在本机临时监听浏览器回调并自动兑换授权码。请在发起登录的电脑上完成确认。默认只申请 `profile`。

| 操作 | Python | C# |
| --- | --- | --- |
| 创建登录入口 | `auth = HolaOAuth(base_url, client_id)` | `var auth = new HolaOAuth(baseUrl, clientId);` |
| 获取应用实例 | `app = auth.login()` | `using var app = await auth.LoginAsync();` |
| 读取本人资料 | `me = app.me()` | `var me = await app.MeAsync();` |
| 撤销授权 | `app.revoke()` | `await app.RevokeAsync();` |

仅需余额时再加 `wallet.read`。请参阅 [Python 同步和异步接入](python/README.md) 与 [C# 接入](csharp/README.md) 的完整示例。每次新授权替换该账号对同一应用的旧授权。关闭应用释放本地连接，撤销则同时结束站点授权。请勿把其他用户的个人令牌放进客户端。

## 个人令牌入口

从 1.3.0 开始，同一个包提供两个入口。应用代码用 `HolaApp` 操作会话、订单和地块。需要逐项控制请求参数时，可以取出它的 `HolaClient`。两层共享连接、账号、超时与重试配置。已有项目可以继续单独使用 `HolaClient`。

| 用法 | Python | C# |
| --- | --- | --- |
| 创建应用 | `with HolaApp(base_url, token) as app:` | `using var app = new HolaApp(baseUrl, token);` |
| 访问底层客户端 | `client = app.api` | `var client = app.Api;` |

Python 异步入口为 `async with AsyncHolaApp(base_url, token) as app:`，此时 `app.api` 是 `AsyncHolaClient`。退出作用域时由应用管理连接，底层客户端无需重复释放。

## 个人令牌常用业务操作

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
