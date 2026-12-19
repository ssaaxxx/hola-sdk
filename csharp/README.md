# Hola C# SDK

适用于 .NET 8 及以上版本，无第三方依赖。范围为 API 契约中声明了 `personalToken` 的 HTTP 接口。客户端没有登录、管理令牌、Cookie 会话或 WebSocket 接口。

## 版本与升级

在源码包的 `Hola.Sdk.csproj` 查看 `Version`。版本号依次为主版本、次版本和修订号。同一主版本保留已发布的构造器、方法签名、命名参数、默认行为和异常语义。1.x 的程序集版本 `AssemblyVersion` 固定为 `1.0.0.0`，方便已编译的调用方加载更新。响应模型可增加可选属性。

`HolaClient.ApiVersion` 表示生成时的 API 契约日期。升级服务端后，已有调用可以继续使用原 SDK。使用新增方法前，请同时核对站点接口和本地 SDK 版本。例如 1.1.0 增加 `await client.Notifications.SetWalletThresholdAsync(threshold: 100)`，需要站点提供单笔提醒门槛接口和通知读写权限。仅保存接收范围仍可使用原有方法。

## 接入

从开发者中心下载源码包并解压。在应用目录添加项目引用，将路径替换为解压位置。

```sh
dotnet add MyApp.csproj reference ../Hola.Sdk/Hola.Sdk.csproj
```

在开发者中心创建个人 API 令牌，仅授予所用模块的权限。例如，查询余额需要 `fruit`，创建和查询收款订单需要 `collections`。将站点根地址和令牌原文通过环境变量或密钥服务提供给应用。避免将令牌放入分发给用户的客户端、源码或日志。

```csharp
using Hola.Sdk;

var baseUrl = Environment.GetEnvironmentVariable("HOLA_BASE_URL")
    ?? throw new InvalidOperationException("请配置 HOLA_BASE_URL");
var token = Environment.GetEnvironmentVariable("HOLA_API_TOKEN")
    ?? throw new InvalidOperationException("请配置 HOLA_API_TOKEN");

using var client = new HolaClient(baseUrl, token);
using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
try
{
    long balance = await client.Wallet.GetBalanceAsync(deadline.Token);
    Console.WriteLine(balance);
}
catch (HolaApiException ex)
{
    Console.Error.WriteLine($"{(int)ex.StatusCode} {ex.Code} {ex.ErrorField} {ex.RequestId}");
}
```

`baseUrl` 必填，支持反向代理路径前缀，请省略末尾的 `/api`。使用 HTTPS，本机回环调试允许 HTTP。`token` 省略 `Bearer ` 前缀。SDK 禁用 Cookie 和自动重定向。一个客户端可供同站点、同令牌的多个请求并发复用，用完后释放。单次请求默认超时 100 秒，长时间签到时可传入第三个构造参数 `timeout`。

## 按资源查找方法

从 `client.` 选择资源，再选择操作。方法按需接受命名参数、强类型请求和可选的 `CancellationToken`。每次调用只发送一个请求。`Wallet.GetBalanceAsync()` 省略近期流水并直接返回 `long`，需要完整钱包时调用 `Wallet.GetAsync()`。

`await client.Conversations.GetUnreadCountAsync()` 直接返回未读总数，含授权范围内未开启免打扰的通知，与收件箱一致。需要完整响应时调用 `client.Conversations.GetUnreadAsync()`。

| 场景 | 示例 |
| --- | --- |
| 个人主页、勋章、签到 | `client.Profile.GetAsync()`、`client.Badges.GetAsync()`、`client.CheckIn.GetCalendarAsync()` |
| 账单与收款 | `client.Wallet.GetStatementAsync(start, end)`、`client.Collections.GetOrderAsync(orderNo)` |
| 会话、消息、群聊 | `client.Conversations.GetInboxAsync()`、`client.Messages.GetAsync(conversationId, messageId)`、`client.Groups.CreateAsync(name, invited)` |
| 媒体、通知与装扮 | `client.Media.GetQuotaAsync()`、`client.Notifications.ListAsync(unreadOnly: true)`、`client.Skins.GetBubblesAsync()` |
| 农场、渔场、小馆 | `client.Farm.GetAsync()`、`client.Fishing.GetInventoryAsync()`、`client.Bistro.GetAsync()` |
| 你画我猜、果果乐、排行榜 | `client.Drawing.ListRoomsAsync()`、`client.Scratch.ListTicketsAsync()`、`client.Leaderboards.GetAsync()` |

### 发送和批量读取聊天消息

发送前先生成一次 `Guid.NewGuid().ToString("N")`，将操作编号与会话、正文和可选参数一起保存。下例使用调用方已经保存的参数。若要检查入群状态，传入确认发送时会话详情中的 `JoinedSequence`。

```csharp
static async Task<ChatReceipt> SendAsync(
    HolaClient client, string conversationId, string text, string operationId,
    long? joinedSequence, CancellationToken ct)
{
    return await client.Messages.SendAsync(conversationId, text, operationId,
        expectedJoinedSequence: joinedSequence, cancellationToken: ct);
}

static Task<MessageItem[]> ReadAsync(
    HolaClient client, string conversationId, IEnumerable<string> messageIds, CancellationToken ct)
    => client.Messages.GetManyAsync(conversationId, messageIds, ct);
```

发消息的 `operationId` 为非全零的 32 位小写十六进制，同一发送者跨会话、跨 HTTP 和 WebSocket 去重。响应丢失时先核对原操作，只能以相同编号和完全相同的参数重试。批量读取一次接受 1 到 40 个 ID，SDK 会自动拼接查询参数，每个 ID 均须非空且不含逗号或空白。

## 收款与重试

先在应用中保存订单号、金额和用途。以下方法接受已保存的订单号，返回创建回执，支付结果通过查询订单状态核对。

```csharp
static async Task<CollectionOrderView> CreateOrderAsync(
    HolaClient client, string orderNo, CancellationToken ct)
{
    var result = await client.Collections.CreateOrderAsync(
        orderNo, amount: 10, purpose: "活动报名", cancellationToken: ct);
    if (!result.Succeeded || result.Order is null)
        throw new InvalidOperationException(result.Message);
    return result.Order;
}

// 查询时沿用同一收款账号和订单号
// var order = await client.Collections.GetOrderAsync(orderNo, ct);
```

- `orderNo` 为 1～64 位大小写敏感的 ASCII 字母、数字、下划线或短横线，每个收款账号独立去重。同号重试须保持金额和去除首尾空白后的用途一致。其他要求 `operationId` 的接口可用 `Guid.NewGuid().ToString("N")` 生成一次，保存后按接口规则复用。
- HTTP 成功仍需检查业务回执。`HolaApiException` 提供 `StatusCode`、`Code`、`Message`、`RequestId`、`ErrorField` 和可空的 `RetryAfter`。`RequestId` 只标识一次 HTTP 请求。成功响应无法解析时，`Code` 为 `invalid_response`。
- HTTP 503 维护响应只有在 `Code` 为 `deployment_draining` 或 `deployment_maintenance` 且 `Submitted` 为 `false` 时，才能确认本次请求未提交。此前同号请求仍须单独核对。
- 传输失败可能抛出 `HttpRequestException`，取消或超时可能抛出 `OperationCanceledException`。SDK 不自动重试。写请求结果未知时保留原请求，先按接口说明查询，再决定是否可原样重试。`RetryAfter` 仅表示服务端建议的等待时间。

## 方法与类型

`Hola.Sdk/Operations.g.cs` 按资源列出方法、HTTP 路径和令牌权限，`Hola.Sdk/Models.g.cs` 提供字段说明。简单命令可以直接传值，例如 `await client.Notifications.SetMutedAsync("farm", muted: true)`。复杂命令接收强类型请求对象，例如签到的 `CheckInRequest`、发送卡片的 `SendCardRequest`。调用时可用 `new() { ... }` 填写字段，编辑器会提示必填属性和枚举。

- 可选查询参数和可选 DTO 属性为 `null` 时省略。标为 `required` 的可空属性会显式发送 `null`。JSON 序列化使用源生成的元数据。
- 无正文的命令返回 `Task`。`client.CheckIn.GetBindingAsync()` 在未绑定时将 HTTP 204 返回为 `null`。
- `client.Farm.ExecuteAsync` 和 `client.Fishing.ExecuteAsync` 必须明确指定 `Action`。农场的所有操作，以及渔场的 `Begin`、`UpgradeRod`，还需提供用户确认过的规则版本 `Version`。SDK 在发送前检查，操作无效或缺少所需版本时抛出 `ArgumentException`。
- 上传文件和图片使用 `ReadOnlyMemory<byte>`。图片需显式传 `image/jpeg`、`image/png`、`image/webp` 或 `image/gif`。文件内容按需调用 `client.Media.DownloadFileAsync(mediaId, messageId)` 下载，返回 `byte[]`。客户端单次响应缓冲上限 32 MiB，服务端业务配额另计。

## 仓库维护

下载包仅包含库项目与说明。生成器和离线测试位于源码仓库的 `Sdk/csharp/`。在仓库根目录执行以下命令。生成器需要 Python 3.10 及以上版本，测试仅访问本机回环地址并使用虚构令牌。

```sh
python Sdk/csharp/generate.py
python Sdk/csharp/generate.py --check
dotnet run --project Sdk/csharp/tests/Hola.Sdk.Tests.csproj
```

`--check` 按 `docs/openapi.json` 与两种语言共用的 `Sdk/operations.json` 核对生成结果，不写入文件。
