# Hola C# SDK

SDK 2.5.5 同步 2027-01-01 接口契约日期。支持新版应用中心的玩家可查看成就解锁率、恢复云存档，并在内测时调试 SDK 和模拟内购。现有调用和权限保持不变。

SDK 2.5.2 补充连连看同分排序说明。可从 `LeaderboardEntry.ElapsedMilliseconds` 读取用时，旧站点可能返回 `null`。月榜用服务器计时，周榜和总榜用游戏内计时。

SDK 2.5.1 补充果园方块和果园连连看的榜单说明。站点支持相应游戏时，使用有 `rank` 读取权限的个人令牌客户端调用 `await client.Leaderboards.GetAsync(board: "blocks", period: "month")` 查询果园方块月榜。传入 `board: "pairs"` 可查果园连连看。

SDK 自 2.5.0 起支持 0.01 果果。金额单位仍为果果，原整数订单不必转换。小数用 `decimal`。可用 `await app.Payments.CreateExactAsync(orderNo, 0.01m, "活动报名")` 开单，随后使用 `GetExactAsync` 或 `GetManyExactAsync` 核对。流水读取 ExactAmount、ExactBalanceAfter，报价读取 ExactPrice。整数入口读取小数会抛出 InvalidDataException。站点开放前继续使用整数。发货前用原单号、原金额和用途核对，遇到无法识别的金额保留待核对记录。

适用于 .NET 8 及以上版本，无第三方依赖。个人 API 令牌可访问获准的 `personalToken` 接口。桌面应用可用 `HolaPlatform` 连接 Windows 上的 Hola Chat。SDK 不接收账号密码或网站 Cookie。

## 选择入口

Windows 桌面应用使用 `HolaPlatform` 登录、存档、分享和请求内购。个人令牌项目可以从 `HolaApp` 开始。需要控制请求字段时，通过 `app.Api` 使用同一个 `HolaClient`。两层共享站点、令牌、连接池、超时和重试设置，释放 `app` 即可。已有项目可继续直接创建 `HolaClient`。

| 任务 | 业务对象 | 资源方法 |
| --- | --- | --- |
| 打开会话 | `await app.Chats.OpenAsync(chatId)` | `await app.Api.Conversations.GetSummaryAsync(chatId)` |
| 核对收款 | `await app.Payments.GetAsync(orderNo, expectedAmount: 10)` | `await app.Api.Collections.GetOrderAsync(orderNo)` |
| 今天的收支 | `await app.Wallet.TodayExactAsync()` | `await app.Api.Wallet.GetStatementPageAsync(day, day, take: 1)` |

## 版本与升级

个人令牌调用方式不变。从 1.4 迁移桌面应用时，请确认站点支持应用中心会话。旧应用凭据已失效，回退 SDK 无法在新版站点恢复浏览器登录。

- 用 `await HolaPlatform.ConnectAsync()` 替换 `HolaOAuth.LoginAsync`。原来使用应用中心的代码也要移除 `baseUrl`、`clientId` 和 `scopes` 参数。
- 连接和桌面操作的异常由 `HolaOAuthException` 改为 `HolaPlatformException`。站点 HTTP 错误仍用 `HolaApiException` 处理。
- 移除 `RevokeAsync()` 调用，由用户在 Hola Chat 撤销授权。应用不再支持 `wallet.read`，内购由用户逐笔确认。

在源码包的 `Hola.Sdk.csproj` 查看 `Version`。版本号依次为主版本、次版本和修订号。同一主版本保留已发布的构造器、方法签名、命名参数、默认行为和异常语义。2.x 的程序集版本为 `2.0.0.0`，请更新引用并重新编译。响应模型可增加可选属性。

`HolaClient.ApiVersion` 表示生成时的 API 契约日期。使用新增方法前，请同时核对站点接口和本地 SDK 版本。例如 1.1.0 增加 `await client.Notifications.SetWalletThresholdAsync(threshold: 100)`，需要站点提供单笔提醒门槛接口和通知读写权限。仅保存接收范围仍可使用原有方法。

## 接入

从 [GitHub Releases](https://github.com/ssaaxxx/hola-sdk/releases) 下载对应版本的 NuGet 包，保存到应用项目旁的 `packages/` 目录。在应用项目目录中运行以下命令，项目名和版本号请换成实际值。

```sh
dotnet add MyApp.csproj package Hola.Sdk --version 2.5.5 --source ../packages
```

也可改用[稳定版源码包](https://github.com/ssaaxxx/hola-sdk/releases/latest/download/hola-sdk.zip)，解压后将 `hola-sdk-release/` 与应用项目目录并列，添加项目引用。

```sh
dotnet add MyApp.csproj reference ../hola-sdk-release/csharp/Hola.Sdk/Hola.Sdk.csproj
```

使用 GitHub 主分支源码包时将目录名换为 `hola-sdk-main/`。使用站点提供的单语言包时，项目位于解压目录下的 `Hola.Sdk/Hola.Sdk.csproj`。

### Windows 应用中心

在「开发者中心 → 我的应用」登记应用，提交 Windows 版本供审核。用户登录 Hola Chat 0.4.30 或更高版本后，从应用中心启动应用。请将发布生成的 Windows EXE 作为入口，在其进程内连接。直接运行 `dotnet app.dll` 或在子进程内调用 SDK 都无法连接应用中心。

客户端提供 `HOLA_BASE_URL` 和 `HOLA_CLIENT_ID`，SDK 自动核对站点与应用编号。手动设置这两个变量无法替代应用中心启动。

基础登录自动完成，若用户曾撤销授权，再次启动需重新确认。基础资料 `profile` 只有账号标识和名称，不能查询钱包余额。应用可分别声明支持云存档 `cloud.save`、成就 `achievements` 和排行榜 `leaderboards`，无需用户逐项开启。新版应用中心默认向好友展示动态和游玩记录，玩家可自行关闭。聊天分享和购买逐次确认。进度也可由应用自行保存在本机或自己的服务器上。

正式版的排行榜成绩和已解锁成就可公开展示。如果成就设为「解锁前隐藏」，即使好友已经解锁，查看者也要自己解锁后才能看到详情。内测版与正式版的成就和榜单相互独立。

请用 `platform.BaseUrl`、`platform.ClientId` 和 `platform.User.Id` 区分本机数据。重连后核对三者再恢复未完成的操作，名称只用于展示。会话凭据仅在 SDK 内存中使用，不可转交应用服务器。请勿记录凭据或登录票据。

```cs
using Hola.Sdk;

using var platform = await HolaPlatform.ConnectAsync();
Console.WriteLine(platform.User.Id);
await platform.Activity.SetAsync("旅行中");
var stats = await platform.Stats.GetAsync();
Console.WriteLine($"{platform.User.Name}，本次 {stats.ElapsedSeconds} 秒，本机累计 {stats.TotalSeconds} 秒");
```

- 成功连接后自动计时。动态为单行纯文本，最多 48 个 Unicode 标量，首尾不能有空白，不含控制和格式字符。请勿填写敏感信息。`await platform.Activity.PauseAsync()` 暂停计时并清除动态，`await platform.Activity.ResumeAsync()` 恢复计时和默认动态，`SetAsync` 也会恢复计时。累计时长按站点、账号和应用隔离，包含本次有效时间。
- 连接时取得的账号标识和名称可直接读取。若需刷新显示名称，可调用 `await platform.User.GetAsync()`。
- 保持连接直到退出。会话凭据最长有效 5 分钟，SDK 会在请求前按需向原 Hola Chat 续期。账号、授权版本或权限变化时停止续期。退出 `using` 作用域后释放连接及凭据。需撤销授权时由用户在 Hola Chat 操作。
- 捕获 `HolaPlatformException` 后可按 `Code` 核对原因。`desktop_unavailable` 提示从新版应用中心启动，`login_required` 提示先登录，`insufficient_scope` 表示当前应用缺少权限。断开后请核对原业务结果，再从应用中心重新启动。不会自动重放购买或分享。

#### 同玩好友

在开发者中心申请 `friends`，使用支持好友互动的站点和 Windows 版 Hola Chat 0.4.35 或更高版本。双方都同意并使用过本应用才会互相显示。每页最多 40 人，返回账号标识、昵称、头像键和本应用的公开游玩状态。没有展示游玩状态不代表离线。遇到 409 请从第一页重新查询。拉黑、隐藏和撤销会改变可见范围。

```cs
using System;
using Hola.Sdk;

using var app = await HolaPlatform.ConnectAsync();
var page = await app.Friends.ListAsync();
while (true)
{
    foreach (var friend in page.Items)
        Console.WriteLine($"{friend.Name} {friend.IsPlaying}");
    if (page.Next is null) break;
    page = await app.Friends.ListAsync(after: page.Next);
}
```

互动前可查询单个好友。打开主页应由玩家点击触发。自建服务器可在下节核验请求中指定 `friendId`，比对返回的应用、用户和好友标识，拒绝缺项或失败的核验。每次使用新的挑战，不能直接用客户端传来的好友标识发奖。

#### 登录自建应用服务器

1. 应用服务器为本次登录生成 32 字节安全随机数，转为 64 位小写十六进制 `challenge`，与待登录会话绑定并设短时过期。
2. 客户端用 `await platform.User.GetServerTicketAsync(challenge)` 请求 60 秒内有效的一次性登录票据，仅通过 HTTPS 交给自己的应用服务器。同一账号在本应用新取票据后，旧票据失效。
3. 应用服务器向预先配置的可信 Hola 站点发送 `POST /api/platform/verify`，JSON 请求体为 `{"ticket":"返回的票据","clientId":"已登记的应用编号","challenge":"原挑战值"}`。不带 Cookie 或 Authorization。站点、应用编号和挑战值都由服务端确定。
4. 仅当核验成功、返回的 `clientId` 一致且 `userId` 有效时，原子核销本次挑战，再为该用户创建会话。核验失败、超时、挑战已消耗或信息不符时拒绝登录，重试使用新挑战。

票据仅用于登录。客户端上报的账号标识和本机购买回执都不能作为应用服务器的发货凭证。

#### 共享空间

在开发者中心声明 `shared` 并由玩家授权。默认 `private` 仅本人可见。`friends` 需要双方都开通共享空间和好友互动，`public` 需要双方都开通 `shared.public`，仅向本应用中符合条件的玩家展示内容和作者昵称。公开前应让玩家明确选择。拉黑、隐藏、撤销授权会影响可见性。撤销后已分享内容转为私密，已下载的副本无法远程收回。

集合、场景和键长度 1 至 48，以小写字母开头，只用小写字母、数字、连字符和下划线。每个应用的每位玩家可保存 100 条限时内容（1 至 30 天，默认 7 天，每条 8 KiB）及 8 条长期内容（0 天，每条 256 KiB）。大小按紧凑 JSON 对象的 UTF-8 字节计算。只共享游戏数据，避免个人资料、凭据、音视频与二进制文件。始终验证字段范围，不能依赖共享内容判定奖励。

以下示例在玩家主动选择向好友放置路标后执行。

```cs
using System;
using System.Text.Json;
using Hola.Sdk;

using var platform = await HolaPlatform.ConnectAsync();
var op = Guid.NewGuid().ToString("N");
var data = JsonSerializer.SerializeToElement(new { x = 8, y = 3 });
var saved = await platform.Shared.SaveAsync("signs", "forest", "gate", data,
    visibility: "friends", operationId: op);
var page = await platform.Shared.ListAsync("signs", "forest");
foreach (var sign in page.Items)
    Console.WriteLine($"{sign.Name} {sign.Likes} {sign.Data}");
// 打开时再取完整内容，点赞前确认玩家意图
// var sign = await platform.Shared.GetAsync(itemId);
// await platform.Shared.LikeAsync(sign.Id, sign.Version, liked: true);
```

`MineAsync()` 列出本人内容，`FeedbackAsync()` 只列获赞条目，`SampleAsync("signs", "forest")` 用于随机发现。列表中 `Data` 可以为 `null`。把 `page.Next` 传给 `after`，参考 `page.RefreshAfter` 刷新。更新时传 `expectedVersion: saved.Version`，撤回用 `DeleteAsync(saved.Id, saved.Version)`。取消点赞传 `liked: false`。

同一集合、场景和键只对应本人一条记录。空版本只创建，覆盖需传上次版本。写入前生成并保存非全零的 32 位小写十六进制操作编号。超时或回执不完整时保留原请求，同号同参重试。409 时核对原操作、条目版本及配额，确认新操作后再换编号。

场景可选 `friends`、`public` 或 `all`。每页至多 20 条及 16 KiB，按创建时间从新到旧，使用返回的下一页位置继续。抽样每五分钟轮换，不翻页。详情不可见时返回 404。进入场景再读取，刷新至少间隔一分钟，429 按 `Retry-After` 等待。SDK 只在当前会话中保留少量正文，重新验证权限后才复用，没有自动轮询。请用新页面的可见条目更新当前展示，单页缺项不能推断其他页的条目已删除。

#### 云存档、成就和排行榜

示例要求应用声明支持上述三项功能。代码先初始化一个存档，随后上报一项成就和一次分数。

```cs
using Hola.Sdk;

using var platform = await HolaPlatform.ConnectAsync();
var save = await platform.Cloud.LoadAsync("main");
if (save is null)
    await platform.Cloud.SaveAsync("main", """{"level":1}"""u8.ToArray());
else
    Console.WriteLine($"{save.Version}  {save.Data.Length} bytes");
var progress = await platform.Achievements.ReportAsync("travel", 3, 5);
var score = await platform.Leaderboards.SubmitAsync("distance", 42);
var friends = await platform.Leaderboards.GetAsync("distance", audience: "friends", season: score.Season);
foreach (var entry in friends.Entries)
    Console.WriteLine($"{entry.Rank}  {entry.Name}  {entry.Score}");
```

- 存档槽、成就和榜单标识以小写字母开头，只含小写字母、数字、下划线或连字符，最多 48 位。数据按应用隔离。
- `Cloud.ListAsync()` 只列出摘要。每账号在本应用可使用 4 个槽，每槽最多 1 MiB 原始数据。原有超过 4 槽的账号仍可读取并原位更新，总量不能超过 4 MiB。`Cloud.LoadAsync(slot)` 仅在站点明确确认缺档时返回 `null`。`Cloud.SaveAsync(slot, data)` 使用该连接最近读取或保存的版本，尚未读写过时仅创建。可显式传 `expectedVersion: save.Version`，空串仅创建。遇到 HTTP 409 `cloud_version_conflict` 时重新读取，比较内容后再决定是否写入。并发编辑请显式传入每份内容对应的原版本。
- `Achievements.ListAsync()` 列出应用为当前玩家上报的进度。最多 128 项，首次上报指定固定目标，范围为 1～10 亿。传入 0 到目标之间的累计值，进度只增不减。单次成就用 `Achievements.UnlockAsync("first_trip")`，已有目标时用 `Achievements.UnlockAsync("travel", target: 5)`。通过 `progress.Unlocked` 判断是否完成。
- 在支持成就展示的站点，打开「开发者中心 → 我的应用」，提交版本时在「成就」页填写与 SDK 上报一致的编号。上例填写 `travel`。开启「解锁前隐藏」后，尚未解锁的玩家在「成绩与成就」里只会看到带锁的「隐藏成就」。应用仍按原方式上报进度，无需传入隐藏标记。
- Windows 版 Hola Chat 0.4.56 起，「我的库」按当前在架版本的清单显示解锁进度，隐藏项也计入总数。未配置清单时，「成绩与成就」仍展示应用已上报的记录。
- 每账号在本应用最多参与 16 个榜单。分数为 0～10 亿的整数，保留全期和当月最高分。榜单默认取全站前 20 名，`audience` 可选 `global` 或 `friends`，`season` 为 `all` 或 UTC 自然月 `YYYY-MM`，`limit` 为 1～100。
- 写入可传 `operationId`，省略时自动生成。可用 `Guid.NewGuid().ToString("N")` 事先分配并保留操作编号和原参数。异常可通过 `exception.GetOperationId()` 核对。超时或取消后操作可能已提交，SDK 不会自动重放。重试时使用原编号、原参数和原存档版本。同一站点、应用和账号下，三类写入共用操作编号，换操作时请用新编号。

用户主动点击分享时调用 `await platform.Share.AppAsync()`、`await platform.Share.InviteAsync("一起旅行吧")` 或 `await platform.Share.ResultAsync("今天走了 42 公里")`。内容为不含链接的单行文字，最多 120 个 Unicode 标量，只有分享应用可省略。用户在 Hola Chat 内选择会话并确认，取消返回 `false`。

若 `HolaPlatformException.Code` 为 `share_outcome_unknown`，分享结果尚未确认。发出请求后断线、超时或收到损坏的回执也会触发此错误。消息可能已送达，请让用户先核对聊天记录，不要自动重发。调用方用 `CancellationToken` 取消等待也无法撤回已发送的消息。

### 应用扩展内容 DLC

SDK 2.4.0 起，使用支持 DLC 的站点和 Windows 版 Hola Chat 0.4.40 或更高版本。请将示例中的 `atlas` 和 `island` 换成自己的 DLC 编号。编号以小写英文字母开头，限 1 到 40 位小写字母、数字、下划线或连字符。玩家在应用中心领取、购买及管理安装。

```cs
using System;
using Hola.Sdk;

using var platform = await HolaPlatform.ConnectAsync();
foreach (var item in await platform.Dlc.ListAsync())
    Console.WriteLine($"{item.Id} {item.Name} {item.Owned} {item.Installed}");
if (await platform.Dlc.IsInstalledAsync("atlas"))
    Console.WriteLine("已解锁星图");
if (await platform.Dlc.IsOwnedAsync("island"))
{
    var folder = await platform.Dlc.GetInstallPathAsync("island");
    if (folder is null)
        Console.WriteLine("请在应用中心检查海岛资源包与本体版本");
}
```

以上四个方法均可传入 `CancellationToken`。列表返回 `DlcItem`，包含未拥有的条目。已拥有只代表当前账号持有权益，载入时还要核对可用状态。解锁型 `unlock` 在已拥有且兼容时即可使用，无需下载。资源包 `resource` 还需安装并通过校验。未知编号的拥有和可用状态均为 `false`。仅检测为可用的独立资源包才会返回绝对目录，其他情况返回 `null`。

请按需查询，更新后重新获取目录。启动环境的 `HOLA_DLC_API` 仅用于判断客户端兼容性。旧客户端会收到 `unsupported_version`，暂时无法核对时会收到 `dlc_unavailable`。查询失败请保留此前的完整记录，稍后重试。不要根据缺失响应删除用户数据，或将客户端上传的状态用作服务器发放权益的凭证。

### 应用内购买

第三方应用须通过应用中心安装，并由当前 Hola Chat 账号启动。只有当前在架正式版的主进程可请求真实付款。先开通开发者收款，在开发者中心提交商品并等待上架。站点和客户端支持内购时，默认的 `profile` 即可请求购买。应用无法通过这组接口读取余额或自行扣款。

**内测沙箱。** 从支持沙箱的 Windows 应用中心启动当前内测版，在入口进程使用内测应用编号连接。无需开通收款或上架商品。旧版内测客户端可能返回 `store_unavailable`。

- 在内测构建中，将下例的 `star_train` 映射到 `sandbox_permanent`（永久，1 果果）或 `sandbox_consumable`（消耗品，0.01 果果）。可加后缀区分测试品，例如 `sandbox_permanent_blue`。编号总长不超过 40 个字符。
- 在「内购沙箱」窗口选择模拟成功、取消或余额不足。取消和余额不足都不产生订单。成功后可按原编号查单、重复请求同一回执、恢复未消耗商品和测试核销。永久商品只能买一次，同一消耗操作重试仍返回原结果。用新编号重复核销会收到 `store_conflict`。
- 测试订单不扣果果、不计入营业统计。每个站点、账号和内测应用在本机独立保存最多 1024 笔，重启后仍可查询。模拟订单号以 `facefeed` 开头，仅供识别。务必用内测应用编号隔离订单、存档和发货，禁止用测试回执发放正式权益。

**开发者自购会实际扣款。** 在支持自购的站点，开发者确认购买自己应用的内购商品后，果果从个人钱包转入本人的收款账户，提现照常收费。请按正常订单核对回执并发货。消耗品交付后照常核销。自购保留订单和收付款流水，不计入商品销量、销售额、销售明细或经营统计。Windows 版 Hola Chat 从 0.4.56 起在付款前提示自购。旧版即使没有这条提示，确认后也会实际扣款。

取得报价后展示名称、果果价格和类型。在用户点击购买时再提交同一份报价。永久商品为 `permanent`，消耗品为 `consumable`。以下示例使用上文连接的 `platform` 和示例商品编号 `star_train`，请按渠道换成在售或测试商品编号。

```cs
var product = await platform.Store.GetAsync("star_train");
Console.WriteLine($"{product.Name} {product.Kind} {product.ExactPrice}");

async Task<StoreReceipt?> BuyAfterClickAsync(StoreProduct quote,
    Func<string, string, string, decimal, Task> savePending)
{
    var op = Guid.NewGuid().ToString("N");
    // 由应用提供持久化函数。记录当前站点、账号、应用、操作编号和原报价。
    await savePending(op, quote.Sku, quote.Revision, quote.ExactPrice);
    var result = await platform.Store.PurchaseAsync(quote, operationId: op);
    return result.Paid ? result.Receipt : null;
}
```

- 每笔新购买都需要用户在 Hola Chat 确认，明确取消返回 `Paid == false`。操作编号为非全零的 32 位小写十六进制。省略时 SDK 自动生成，异常可用 `error.GetOperationId()` 核对。为支持崩溃恢复，建议在提交前自行保存。写操作不会自动重放。
- 超时、断开、取消等待或 `HolaPlatformException.Code == "store_outcome_unknown"` 时，保留原请求。收到不匹配的回执后，SDK 会关闭桌面连接。重新连接并核对站点、应用和账号后，用 `await platform.Store.GetOrderAsync(op)` 查询原购买。返回 `null` 只说明暂未查到付款，不能据此换号重买。
- 若 `store_conflict`，可在原连接上核对订单。商品变化时重新展示报价并等待用户选择。若 `store_unavailable`，检查应用启动方式、当前版本及商品可用性。旧客户端可能断开连接。
- `Paid` 表示该订单已付款。同号重查可能返回已交付或已消耗的订单。核对 `receipt.Product` 和 `receipt.OperationId`，跳过 `receipt.Consumed`，按 `receipt.OrderId` 将发货与去重记录一起持久化。
- `await foreach (var receipt in platform.Store.OwnedAsync())` 按需读取永久商品和未确认消耗的回执。永久权益按商品编号恢复，消耗品按订单号去重。遍历失败请保留已有权益。回执仅供本机应用使用，第三方服务器不能直接信任客户端上传的回执。
- 仅在消耗品交付完成后，使用另存的新编号调用 `await platform.Store.ConsumeAsync(receipt, operationId: consumeOp)`。若中断，先按原购买编号查询 `receipt.Consumed`。未消耗且业务已交付时，用刚查到的回执和同一消耗编号继续确认。消耗回执中的 `OperationId` 始终是购买编号。报价和回执仅供当前连接使用，重连后重新读取。

### 个人 API 令牌

在开发者中心创建个人 API 令牌，仅授予所用模块的权限。例如，查询余额需要 `fruit`，创建和查询收款订单需要 `collections`。将站点根地址和令牌原文通过环境变量或密钥服务提供给应用。避免将令牌放入分发给用户的客户端、源码或日志。

下面的余额简查需要站点支持 `GET /api/fruit/balance`。若站点仍只提供旧版钱包接口，请在示例中改用 `await client.Wallet.GetBalanceAsync(deadline.Token)`。

```csharp
using Hola.Sdk;

var baseUrl = Environment.GetEnvironmentVariable("HOLA_BASE_URL")
    ?? throw new InvalidOperationException("请配置 HOLA_BASE_URL");
var token = Environment.GetEnvironmentVariable("HOLA_API_TOKEN")
    ?? throw new InvalidOperationException("请配置 HOLA_API_TOKEN");

using var app = new HolaApp(baseUrl, token);
var client = app.Api;
using var deadline = new CancellationTokenSource(TimeSpan.FromSeconds(15));
try
{
    decimal balance = await app.Wallet.BalanceExactAsync(deadline.Token);
    Console.WriteLine(balance);
}
catch (HolaApiException ex)
{
    Console.Error.WriteLine($"{(int)ex.StatusCode} {ex.Code} {ex.ErrorField} {ex.RequestId}");
}
```

`baseUrl` 必填，支持反向代理路径前缀，请省略末尾的 `/api`。使用 HTTPS，本机回环调试允许 HTTP。`token` 省略 `Bearer ` 前缀。SDK 禁用 Cookie 和自动重定向。一个客户端可供同站点、同令牌的多个请求并发复用，用完后释放。单次请求默认超时 100 秒，长时间签到时可传入第三个构造参数 `timeout`。

## 用对象完成常见操作

1.3.0 起可以通过 `HolaApp` 直接操作会话、消息、地块和订单。属性读取只访问本地快照，异步枚举按需翻页，提前退出就停止请求。要检查所有字段或控制请求细节，可读取对象的 `Raw` 属性或使用下文的[单接口方法](#按资源查找方法)。

### 打开会话、发消息和看历史

以下示例使用上文的 `app`。将要发送的会话 ID 放在 `HOLA_CONVERSATION_ID`。通过 `await app.Chats.ListAsync(take: 20)` 可一次获得一页会话，每个对象都能直接读取历史、发送消息。已知编号时，`OpenAsync` 只获取会话身份。请确认站点支持会话摘要、历史时间线和发送回执。旧站点可继续用原有 `client.Conversations` 和 `client.Messages` 的单接口方法。

```csharp
var chatId = Environment.GetEnvironmentVariable("HOLA_CONVERSATION_ID")
    ?? throw new InvalidOperationException("请配置 HOLA_CONVERSATION_ID");
var chat = await app.Chats.OpenAsync(chatId);
var receipt = await chat.SendAsync("周末一起去果园吗？");

await foreach (var message in chat.HistoryAsync(limit: 20))
{
    var summary = message.Content switch
    {
        ImageContent photo => $"图片 {photo.Width} × {photo.Height}",
        FileContent file => $"文件 {file.FileName}",
        PollContent poll => $"投票 {poll.Question}",
        _ => message.Text
    };
    Console.WriteLine($"{message.Sender.Name} · {summary}");
}
```

- 只知道账号名时，用 `var user = await app.Users.FindAsync("alice")` 精确查找，区分大小写。未找到时站点返回 404。调用 `await user.SendAsync("你好")` 会创建或打开与该用户的私聊并发送。
- 发送文字、回复、发送图片或文件、转发都返回 `SentMessage`。用 `ConversationId`、`OperationId`、`MessageId`、`Sequence` 核对结果。上传并发送时，`Media` 提供图片或文件的上传回执，`UploadOperationId` 提供上传编号。转发时这两项为空。
- `await chat.LatestAsync()` 读取最新一条消息，无消息时返回 `null`。`HistoryAsync()` 默认从新到旧取最近 50 条。`HistoryAsync(after: receipt.Sequence)` 按序号递增读取之后的消息。读取历史不会标记已读，也不会自动下载附件。群成员身份变化后，请重新打开会话并确认待发内容。
- `message.ReplyAsync("收到")` 引用回复，`message.ReactAsync("👍")` 添加回应，`message.ForwardAsync(otherChat)` 转发到同一客户端打开的会话，`message.RecallAsync()` 撤回本人消息。转发媒体复用原文件。图文保留段落顺序，未知卡片通过 `UnknownContent` 保留类型、版本和数据。单接口返回的 `MessageItem` 同样可调用 `ParseContent()`。
- 可用 `await chat.SendImageAsync("photo.jpg", caption: "收获")` 和 `await chat.SendFileAsync("report.pdf")` 发送本地文件。用 `onUploaded` 保存回执，已上传后可用下文的单接口续发。出错时，可用异常上的 `GetOperationId()`、`GetUploadOperationId()` 和 `GetUploadedMediaId()` 核对编号。未确认上传成功时媒体编号为空。

每次省略 `operationId` 都会创建新操作。需跨进程恢复文字消息时，用 `var draft = chat.PrepareSend("周末见")` 生成一次请求，将 `draft.ExportJson()` 返回的完整内容按站点和账号安全保存，落盘后再用 `await draft.SubmitAsync()` 提交。导出内容含正文，不含令牌。结果不明时保留原记录，核对后可在同一账号下用 `await chat.RestoreSend(savedJson).SubmitAsync()` 原样续发。站点、账号、会话或入群序号不符时会拒绝恢复。跨语言恢复时请使用相同的站点地址。只忽略末尾的 `/`，主机名大小写、端口和部署路径都应保持原样。

### 按需读取农场和库存

```csharp
var farm = await app.Farm.LoadAsync();
var plot = farm.Plot(1);
if (plot.CanWater)
{
    var result = await plot.WaterAsync();
    Console.WriteLine(result.Message);
}
var inventory = await farm.InventoryAsync();
foreach (var seed in inventory.Seeds)
    Console.WriteLine($"{seed.Name} × {seed.Quantity}");
```

`await seed.PlantAsync([1, 3])` 使用所选种子批次和快照中的农场规则版本。地块状态以读取时的服务器时间为准，`plot.WaterAsync()` 指向看到的这一季作物。`farm.WaterAllAsync()` 和 `farm.HarvestAllAsync()` 各提交一条命令，作用于执行时符合条件的所有地块。检查回执的 `Succeeded`、`Message` 和 `OperationId`。规则变化时重新加载并确认，SDK 不会自动替换版本重试。

### 查账、收款和通知

- `await app.Wallet.BalanceExactAsync()` 使用新版站点的余额专用接口。用 `var today = await app.Wallet.TodayExactAsync()` 读取当天合计，`today.Income` 为收入、`today.Expense` 为正数支出。`await foreach (var item in app.Wallet.StatementAsync(days: 7))` 按北京时间读取含今天在内的七天账单，自动沿用首页快照，每次最多取 100 条。
- 保存业务订单号、金额和用途后，用 `var order = await app.Payments.CreateAsync(orderNo, 10, "活动报名")` 开单。仅待付时 `order.PaymentUrl` 可用。用 `var result = await order.WaitAsync(adaptive: true)` 核对结果。等待上限默认 60 秒，可选的渐进轮询在第 10 秒和第 30 秒将间隔从 2 秒调至 4 秒和 6 秒，每次上下浮动最多 10%。超时后可用 `await app.Payments.GetAsync(orderNo, expectedAmount: 10)` 查回原订单。**仅当 `result.IsPaid` 为真时按订单号去重交付。**
- 多单核对可用 `var orders = await app.Payments.GetManyAsync(new Dictionary<string, long> { ["A1"] = 10, ["B2"] = 20 })`。每次 1～20 笔，键为原始订单号，值为预期金额。可通过 `orders["A1"].IsPaid` 判断状态。缺单、重复或金额不符会抛出异常，保留原单号再核对。每次只查询一次，不自动轮询。
- `await foreach (var notice in app.Notifications.UnreadAsync(channel: "farm"))` 逐页读取未读通知。处理成功后在循环内调用 `await notice.MarkAsReadAsync()`，SDK 会在翻页时扣除已确认的条目。列表会随其他客户端的读写而变化。`await app.Notifications.MuteAsync("farm")` 开启免打扰，传入 `muted: false` 恢复。

## 按资源查找方法

下文的 `client` 来自 `app.Api`，也可单独创建 `new HolaClient(baseUrl, token)`。从 `client.` 选择资源，再选择操作。异步方法按需接受命名参数、强类型请求和可选的 `CancellationToken`。原有单接口方法默认只发送一个请求。`Wallet.GetBalanceAsync()` 省略近期流水并直接返回 `long`，需要完整钱包时调用 `Wallet.GetAsync()`。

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

### 发送图片、文件和投票

以下方法均属于 `client.Messages`。每个示例中的 `operationId` 表示各自独立、已保存的操作编号。发到群聊时，可传入 `expectedJoinedSequence`，重试时保持原值。

| 操作 | 调用示例 |
| --- | --- |
| 上传并发送图片 | `await client.Messages.SendImageAsync(chatId, "photo.jpg", operationId, caption: "收获")` |
| 上传并发送文件 | `await client.Messages.SendFileAsync(chatId, "report.pdf", operationId)` |
| 发送已上传的图文段落 | `await client.Messages.SendRichImageAsync(chatId, [firstImage, "附图", secondImage], operationId)`，图片为 `ChatMediaItem` 上传回执 |
| 发送收藏表情 | `await client.Messages.SendStickerAsync(chatId, mediaId, operationId)` |
| 发起群投票 | `await client.Messages.SendPollAsync(chatId, "种什么？", ["南瓜", "土豆"], operationId, hours: 24)` |
| 转发已有文件 | `await client.Messages.ForwardFileAsync(chatId, sourceMessageId, operationId, mediaId)` |
| 转发图文 | `await client.Messages.ForwardImageAsync(chatId, sourceMessageId, operationId)` |

路径发送包含上传和发送两次写入。省略 `uploadOperationId` 时，上传和发送分别在各自的去重范围内使用同一个编号。可通过 `onUploaded` 回调保存上传回执。若已取得回执，重试发送时可用 `SendUploadedFileAsync(chatId, mediaId, uploadOperationId, operationId)` 或 `SendUploadedImageAsync(chatId, mediaId, operationId, caption)`，保留原数据和引用。转发复用原媒体，不消耗上传额度。

### 流式传输与账单翻页

- `await client.Media.UploadImageFromAsync(uploadOperationId, source, "image/png", progress, ct)` 流式上传原始图片，最多 2 MiB。路径发送图片和文件也可传入 `progress` 跟踪上传进度。
- `await client.Media.DownloadImageToAsync(mediaId, "full", destination, messageId, progress, ct)` 下载站内 WebP 图片，缩略图用 `"thumb"`。普通聊天图片需提供来源消息编号。
- `await client.Media.UploadFileFromAsync(uploadOperationId, "report.pdf", source, progress, ct)` 从输入流当前位置读至末尾。需要重试时，将流复位到原位置，并保持原编号、名称和字节。
- `await client.Media.DownloadFileToAsync(mediaId, messageId, destination, progress, ct)` 写入目标流当前位置，返回写入字节数，适用于站内下载。两种流都由调用方管理，`progress` 可传 `IProgress<long>` 以获取累计字节数。取消或失败时需丢弃不完整内容。仅在请求成功后使用结果。
- 对象存储直连模式请先调用 `GetFileAccessAsync`，对返回的外部 HTTPS 签名地址使用独立、无本站凭据的下载请求，不记录或转发该地址。
- `await foreach (var item in client.Wallet.IterateStatementAsync(start, end, direction: "income"))` 可按需读取账单明细。日期为北京时间的 `DateOnly`，含首尾两天。SDK 自动保持首个快照，遇到快照异常或重复游标时抛出 `InvalidDataException`。若需整个时段的合计，使用 `GetStatementAsync` 的首个响应。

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
- 当 `order.Status == "pending"` 时，将 `client.Collections.GetPaymentUrl(order)` 返回的链接编码为二维码。开单超时先用原单号查单。调用 `await client.Collections.WaitForPaymentAsync(orderNo, expectedAmount: 10, cancellationToken: ct)` 可等待状态变化，金额取自业务系统。默认每次等待 2 秒后继续查询，`pollInterval` 最短为 1 秒。总等待时间 `timeout` 默认 60 秒，超过时抛出 `TimeoutException`，订单仍可能有效。单号、金额不符或状态未知会抛出 `InvalidDataException`。返回 `expired` 或 `disabled` 时停止等待，只有 `paid` 才可按订单去重交付。
- HTTP 成功仍需检查业务回执。`HolaApiException` 提供 `StatusCode`、`Code`、`Message`、`RequestId`、`ErrorField` 和可空的 `RetryAfter`。`RequestId` 只标识一次 HTTP 请求。成功响应无法解析时，`Code` 为 `invalid_response`。
- `Category` 区分 `authentication`（核对令牌）、`permission`（核对权限与资格）、`rate_limit`（按建议间隔等待）、`server`（记录请求编号）、`invalid_response`（核对站点及契约）和 `request`（核对参数或状态）。
- HTTP 503 维护响应只有在 `Code` 为 `deployment_draining` 或 `deployment_maintenance` 且 `Submitted` 为 `false` 时，才能确认本次请求未提交。此前同号请求仍须单独核对。
- 传输失败可能抛出 `HttpRequestException`，取消或超时可能抛出 `OperationCanceledException`。默认不自动重试。可用 `new HolaApp(baseUrl, token, maxReadRetries: 2)` 或 `new HolaClient(baseUrl, token) { MaxReadRetries = 2 }` 启用 GET 临时网络故障及 429、502、503、504 重试，最多额外 3 次。遵循 `Retry-After`，等待超过 30 秒则直接返回错误。流式下载和所有写请求均不自动重试。写请求结果未知时保留原请求，先按接口说明查询，再决定是否可原样重试。

## 方法与类型

`Hola.Sdk/Operations.g.cs` 按资源列出方法、HTTP 路径和令牌权限，`Hola.Sdk/Models.g.cs` 提供字段说明。简单命令可以直接传值，例如 `await client.Notifications.SetMutedAsync("farm", muted: true)`。复杂命令接收强类型请求对象，例如签到的 `CheckInRequest`、发送卡片的 `SendCardRequest`。调用时可用 `new() { ... }` 填写字段，编辑器会提示必填属性和枚举。

- 可选查询参数和可选 DTO 属性为 `null` 时省略。标为 `required` 的可空属性会显式发送 `null`。JSON 序列化使用源生成的元数据。
- 无正文的命令返回 `Task`。`client.CheckIn.GetBindingAsync()` 在未绑定时将 HTTP 204 返回为 `null`。
- `client.Farm.ExecuteAsync` 和 `client.Fishing.ExecuteAsync` 必须明确指定 `Action`。农场的所有操作，以及渔场的 `Begin`、`UpgradeRod`，还需提供用户确认过的规则版本 `Version`。SDK 在发送前检查，操作无效或缺少所需版本时抛出 `ArgumentException`。
- 上传文件和图片使用 `ReadOnlyMemory<byte>`。图片需显式传 `image/jpeg`、`image/png`、`image/webp` 或 `image/gif`。文件内容按需调用 `client.Media.DownloadFileAsync(mediaId, messageId)` 下载，返回 `byte[]`。客户端单次响应缓冲上限 32 MiB，服务端业务配额另计。
