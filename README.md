# Hola 官方 SDK

SDK 2.5.5 同步 2027-01-01 接口契约日期。支持新版应用中心的玩家可查看成就解锁率、恢复云存档，并在内测时调试 SDK 和模拟内购。现有调用和权限保持不变。

开发者可在网站设置公开简介、捆绑包和正式更新的灰度比例。玩家通过应用中心查看专题、关注开发者、参与社区和赠送应用或 DLC。应用不会因此获得玩家关注列表、礼物盒或年度报告。请继续按当前账号的实际权益判断 DLC 是否可用。灰度期间请保证新旧版均能安全读取已有存档。

SDK 2.5.2 补充连连看榜单的用时说明。该榜按分数降序，同分时用时更短的在前。旧站点可能不返回用时。

SDK 2.5.1 补充果园方块和果园连连看的榜单说明。使用有排行榜读取权限的个人令牌，在已开放相应游戏的站点传入 `board=blocks` 或 `board=pairs` 即可查询。

SDK 自 2.5.0 起支持 0.01 果果。金额单位仍为果果，原整数订单不必转换。站点开放前继续使用整数。发货前用原单号、原金额和用途核对，遇到无法识别的金额保留待核对记录。

Python 与 C# 均支持个人令牌和桌面应用授权。为其他用户开发的应用须先在「开发者中心 → 我的应用」登记并通过审核。

- Windows 上接入应用中心，用 `HolaPlatform` 通过正在运行的 Hola Chat 登录，管理动态和游玩时长、云存档、成就、排行榜，也可请用户分享应用、邀请和战绩或逐笔确认内购。
- 个人脚本可从「开发者中心 → 个人 API 令牌」创建令牌，按模块授予所需权限。完整令牌只显示一次。果果收款须另外申请开通。

[下载最新稳定版 ZIP](https://github.com/ssaaxxx/hola-sdk/releases/latest/download/hola-sdk.zip) · [版本记录和安装包](https://github.com/ssaaxxx/hola-sdk/releases) · [查看变更](CHANGELOG.md)

从 GitHub Releases 下载所需版本的 Python wheel 或 NuGet 包，也可以解压稳定版 ZIP，在 `hola-sdk-release/` 下使用两种语言的源码。每个版本的 `SHA256SUMS.txt` 列出以上三个文件的校验值。

| 语言 | 运行环境 | 接入 | 目录 |
| --- | --- | --- | --- |
| Python | 3.11 及以上，标准库 | [安装和示例](python/README.md) | `python/` |
| C# | .NET 8 及以上，无第三方依赖 | [引用和示例](csharp/README.md) | `csharp/` |

需要固定版本时，请在发布记录中选择具体版本并保留对应文件。[主分支源码](https://github.com/ssaaxxx/hola-sdk/archive/refs/heads/main.zip)解压到 `hola-sdk-main/`，可能包含尚未正式发布的改动。使用新增方法前，请确认目标站点已支持对应接口。

在本说明所在目录运行 `python -m pip install ./python` 安装 Python 客户端。C# 应用可运行 `dotnet add ../MyApp/MyApp.csproj reference ./csharp/Hola.Sdk/Hola.Sdk.csproj`，请将示例中的应用项目路径换成实际值。

- 个人脚本显式传入网站根地址，末尾省略 `/api`。使用 HTTPS，仅本机调试可用 HTTP。个人令牌入口可含部署子路径。个人脚本示例从 `HOLA_BASE_URL` 和 `HOLA_API_TOKEN` 读取地址和令牌。
- 可调用的操作取决于账号资格和用户授予的权限。网站会话、个人令牌管理和 WebSocket 请参照站内 `/docs/api`。
- 不自动跟随重定向或重试写入。遇到网络中断、超时或失败，请按站内 `/docs/api/reference` 的接口说明核实原业务结果和重发条件。响应中如有请求编号，可在「个人 API 令牌 → 调用日志」查询。

## Windows 应用中心

在「开发者中心 → 我的应用」登记应用，提交 Windows 版本供审核。站点须支持应用中心会话。用户登录 Hola Chat 0.4.30 或更高版本后，从应用中心启动应用。请在入口 EXE 进程内连接，子进程无法代为登录。客户端提供 `HOLA_BASE_URL` 和 `HOLA_CLIENT_ID`，SDK 自动核对站点与应用编号。手动设置这两个变量无法替代应用中心启动。

基础登录自动完成，若用户曾撤销授权，再次启动需重新确认。基础资料 `profile` 只有账号标识和名称，不能查询钱包余额。应用可分别声明支持云存档 `cloud.save`、成就 `achievements` 和排行榜 `leaderboards`，无需用户逐项开启。好友互动 `friends` 需在开发者中心声明，首次授权由玩家确认。新版应用中心默认向好友展示动态和游玩记录，玩家可自行关闭。聊天分享和购买逐次确认。进度也可由应用自行保存在本机或自己的服务器上。

正式版的排行榜成绩和已解锁成就可公开展示。如果成就设为「解锁前隐藏」，即使好友已经解锁，查看者也要自己解锁后才能看到详情。内测版与正式版的成就和榜单相互独立。

在支持成就展示的站点，打开「开发者中心 → 我的应用」，提交版本时在「成就」页填写与 SDK 上报一致的编号，按需开启「解锁前隐藏」。隐藏项也计入成就总数。应用仍按原方式上报进度。

从 SDK 2.4.0 起，可以在支持 DLC 的站点和 Windows 版 Hola Chat 0.4.40 或更高版本中，查询当前应用的 DLC 权益、可用状态与资源目录。玩家在应用中心领取或购买并管理安装。载入内容前请检查可用状态，已拥有的 DLC 仍可能需要下载或升级本体。查看 [Python 示例](python/README.md#应用扩展内容-dlc)和 [C# 示例](csharp/README.md#应用扩展内容-dlc)。

从 SDK 2.3.0 起，共享空间支持私密、同玩好友和本应用公开三种可见范围。需要支持共享空间的站点和 Windows 版 Hola Chat。应用声明 `shared` 并由玩家确认，好友互动另需 `friends`，公开分享另需 `shared.public`。可通过 [Python](python/README.md#共享空间) 和 [C#](csharp/README.md#共享空间) 的场景查询、条目、抽样和反馈接口实现异步互动。

请按站点、应用编号和账号标识区分本机数据，名称只用于展示。会话凭据仅在 SDK 内存中使用，不可转交应用服务器。请勿记录凭据或登录票据。

请在应用运行期间保留连接，用 Python 的 `with`、`async with` 或 C# 的 `using` 释放它。

| 操作 | Python | C# |
| --- | --- | --- |
| 连接应用中心 | `platform = HolaPlatform.connect()` | `using var platform = await HolaPlatform.ConnectAsync();` |
| 读取站点和应用编号 | `platform.base_url`、`platform.client_id` | `platform.BaseUrl`、`platform.ClientId` |
| 读取登录时的用户 | `platform.user.id`、`platform.user.name` | `platform.User.Id`、`platform.User.Name` |
| 从站点刷新资料 | `platform.user.get()` | `await platform.User.GetAsync()` |
| 取得登录自建服务器的票据 | `platform.user.get_server_ticket(challenge)` | `await platform.User.GetServerTicketAsync(challenge)` |
| 设置动态 | `platform.activity.set("旅行中")` | `await platform.Activity.SetAsync("旅行中")` |
| 暂停和恢复 | `platform.activity.pause()`、`platform.activity.resume()` | `await platform.Activity.PauseAsync()`、`await platform.Activity.ResumeAsync()` |
| 读取时长 | `platform.stats.get()` | `await platform.Stats.GetAsync()` |
| 读取存档 | `platform.cloud.load("main")` | `await platform.Cloud.LoadAsync("main")` |
| 更新成就 | `platform.achievements.report("travel", 3, 5)` | `await platform.Achievements.ReportAsync("travel", 3, 5)` |
| 读取同玩好友 | `page = platform.friends.list()` | `var page = await platform.Friends.ListAsync();` |
| 查询好友资料 | `platform.friends.get(user_id)` | `await platform.Friends.GetAsync(userId)` |
| 检查好友关系 | `platform.friends.is_friend(user_id)` | `await platform.Friends.IsFriendAsync(userId)` |
| 打开好友主页 | `platform.friends.open_profile(user_id)` | `await platform.Friends.OpenProfileAsync(userId)` |
| 查看好友榜 | `platform.leaderboards.get("distance", audience="friends")` | `await platform.Leaderboards.GetAsync("distance", audience: "friends")` |
| 邀请好友 | `platform.share.invite("一起旅行吧")` | `await platform.Share.InviteAsync("一起旅行吧")` |
| 列出 DLC | `platform.dlc.list()` | `await platform.Dlc.ListAsync()` |
| 检查是否拥有 | `platform.dlc.is_owned("island")` | `await platform.Dlc.IsOwnedAsync("island")` |
| 检查能否使用 | `platform.dlc.is_installed("island")` | `await platform.Dlc.IsInstalledAsync("island")` |
| 获取资源包目录 | `platform.dlc.get_install_path("island")` | `await platform.Dlc.GetInstallPathAsync("island")` |
| 获取内购商品 | `product = platform.store.get("star_train")` | `var product = await platform.Store.GetAsync("star_train");` |
| 请求用户确认购买 | `platform.store.purchase(product, operation_id=op)` | `await platform.Store.PurchaseAsync(product, operationId: op)` |
| 按原购买编号查单 | `platform.store.get_order(op)` | `await platform.Store.GetOrderAsync(op)` |
| 恢复永久商品与未消耗订单 | `platform.store.owned()` | `platform.Store.OwnedAsync()` |
| 确认消耗 | `platform.store.consume(receipt, operation_id=consume_op)` | `await platform.Store.ConsumeAsync(receipt, operationId: consumeOp)` |

好友服务需支持该功能的站点和 Windows 版 Hola Chat 0.4.35 及以上。只显示互相私聊过、均授权好友互动且已使用本应用的好友。拉黑、单独隐藏或撤销授权后不再可见。每页最多 40 人，单人查询不可见时返回空值。好友榜和邀请仍可独立使用。只有玩家主动点击时才打开主页或邀请。

自建服务器可在一次性登录核验请求中增加 `friendId`，将挑战绑定到本次互动及双方账号。仅在返回的 `clientId`、`userId` 和 `friendId` 均与预期一致时接受。有效票据核验好友失败也会被消耗。奖励还须自行检查业务条件和去重，不能相信客户端传入的关系或用登录凭证直接发货。

Python 也提供 `AsyncHolaPlatform`。会话凭据仅在内存中保留，最长有效 5 分钟，SDK 在请求前按需通过原连接续期。账号、授权版本或范围变化时续期失败，请从应用中心重新启动。分享需本人选择会话并确认。

第三方应用须通过应用中心安装，并由当前 Hola Chat 账号启动。只有当前在架正式版的主进程可请求真实付款。需先开通开发者收款并上架商品，无需向用户申请余额权限。每次购买由用户在 Hola Chat 确认，保存独立的购买和消耗操作编号，结果不明时按购买编号查单。恢复与去重交付见 [Python 内购](python/README.md#应用内购买) 和 [C# 内购](csharp/README.md#应用内购买)。

在新版 Windows 应用中心打开「我的库 → 内测应用 → … → SDK 调试」，再操作内测应用。可查看当前账号近期调用的接口、状态和耗时。网站记录仅包含通过应用身份验证的请求，登录前的失败可能不会显示。

**内测可用内购沙箱。** 从支持沙箱的 Windows 应用中心启动当前内测版，使用 `sandbox_permanent` 或 `sandbox_consumable` 模拟购买、查单、恢复和核销，无需开通收款。测试订单仅保存在本机，不扣果果。请按内测应用编号隔离交付，切勿向正式账号发货。

**开发者自购会实际扣款。** 在支持自购的站点，开发者确认购买自己应用的内购商品后，果果从个人钱包转入本人的收款账户，提现照常收费。请按正常订单核对回执并发货。消耗品交付后照常核销。自购保留订单和收付款流水，不计入商品销量、销售额、销售明细或经营统计。

每账号在每个应用可用 4 个云存档槽，每槽最多 1 MiB。自建服务器可以通过一次性挑战和短时登录票据核验当前账号。票据仅用于登录，不能用于发货。完整流程见 [Python](python/README.md#登录自建应用服务器) 和 [C#](csharp/README.md#登录自建应用服务器)。

支持历史恢复的站点会在保存内容变化后，为每个槽另存最多 3 份旧版。玩家在所有设备退出应用后，可从「我的库 → … → 云存档历史」恢复。恢复会生成新版本号。若遇到版本冲突，请先重新读取当前存档，由玩家决定如何处理本机进度。

## 从 1.x 迁移

个人令牌的资源和业务方法沿用原调用方式。C# 程序集升至 `2.0.0.0`，请更新引用并重新编译。

使用 1.4 的桌面应用请在升级前完成以下调整。

| 原用法 | 2.0 起的接入方式 |
| --- | --- |
| `HolaOAuth`、`AsyncHolaOAuth` 浏览器登录，或向 `HolaPlatform` 传入站点、应用编号和权限 | 从应用中心启动并按上表连接。Python 异步入口用 `await AsyncHolaPlatform.connect()`。应用在开发者中心声明所需功能 |
| 捕获 `HolaOAuthError` 或 `HolaOAuthException` | 应用连接和桌面操作改为捕获 `HolaPlatformError` 或 `HolaPlatformException`。站点 HTTP 错误仍按各语言说明处理 |
| 调用 `revoke()` 或 `RevokeAsync()` | 退出应用时释放连接。用户在 Hola Chat 管理和撤销授权 |
| 申请 `wallet.read` 读取余额 | 应用无法读取余额。内购通过 `platform.store` 或 `platform.Store` 请求用户确认 |

保留未确认的操作编号、原参数和报价。重连后先核对站点、应用编号和账号标识，再按原购买编号查单。旧应用凭据已失效，单独回退到 1.4 无法在新版站点恢复浏览器登录。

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

包版本在 Python 的 `pyproject.toml` 和 C# 的 `Hola.Sdk.csproj` 中，两种语言同步发布。API 契约日期由 `hola_sdk.API_VERSION` 和 `HolaClient.ApiVersion` 表示，标识生成时所用的接口说明。同一主版本内保留原有用法。新增功能需要站点和本地 SDK 都已支持。

| 版本变化 | 适用范围 | 调用方如何处理 |
| --- | --- | --- |
| 修订号，如 1.0.0 → 1.0.1 | 兼容修复，保留公开调用方式 | 可直接更新，复验受影响的业务 |
| 次版本，如 1.0.0 → 1.1.0 | 新方法、可选参数或可选响应字段 | 旧代码继续使用，需要新功能时再接入 |
| 主版本，如 1.x → 2.0.0 | 移除或更改已发布的用法 | 按迁移说明切换，先验证再替换 |

例如 1.1.0 增加钱包单笔提醒门槛，原来的收支范围设置继续可用。只有主动调用 Python 的 `client.notifications.set_wallet_threshold(threshold=100)` 或 C# 的 `await client.Notifications.SetWalletThresholdAsync(threshold: 100)` 才会写入个人门槛。

已发布用法进入废弃期时，升级说明会列出受影响的接口、替代方法、迁移示例和预计停止支持的日期。迁移期内仍可使用原有调用。升级前请先核对未完成的写请求，沿用原操作编号或订单号。
