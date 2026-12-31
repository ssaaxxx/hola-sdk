# Hola Python SDK

SDK 2.5.5 同步 2027-01-01 接口契约日期。支持新版应用中心的玩家可查看成就解锁率、恢复云存档，并在内测时调试 SDK 和模拟内购。现有调用和权限保持不变。

SDK 2.5.2 补充连连看同分排序说明。读取榜单时可用 `entry.get("elapsedMilliseconds")` 取得用时。旧站点可能返回空值。月榜用服务器计时，周榜和总榜用游戏内计时。

SDK 2.5.1 补充果园方块和果园连连看的榜单说明。站点支持相应游戏时，使用有 `rank` 读取权限的个人令牌客户端调用 `client.leaderboards.get(board="blocks", period="month")` 查询果园方块月榜。传入 `board="pairs"` 可查果园连连看。

SDK 自 2.5.0 起支持 0.01 果果。金额单位仍为果果，原整数订单不必转换。用 `from decimal import Decimal` 导入类型后，可传 `amount=Decimal("0.01")` 或 `expected_amount=Decimal("0.01")`。小数金额返回 Decimal，请勿传入 float。站点开放前继续使用整数。发货前用原单号、原金额和用途核对，遇到无法识别的金额保留待核对记录。

用 Python 3.11 或更高版本通过个人 API 令牌或用户同意的应用授权调用 Hola。运行时只使用标准库。可用操作受授权范围和账号资格限制。SDK 不接收用户密码、网站 Cookie，也不连接 WebSocket。

## 选择入口

个人脚本可直接传入站点地址和个人令牌。为其他用户开发的桌面应用可通过 Windows 版 Hola Chat 接入。

| 适用场景 | 同步入口 | 异步入口 |
| --- | --- | --- |
| Windows 应用中心登录、动态、时长、云存档、成就、排行榜、分享和内购 | `HolaPlatform` | `AsyncHolaPlatform` |
| 直接操作用户、会话、订单、钱包、农场和通知 | `HolaApp` | `AsyncHolaApp` |
| 按 HTTP 接口传参、读取完整响应 | `app.api` 或独立的 `HolaClient` | `app.api` 或独立的 `AsyncHolaClient` |

`app.api` 就是当前应用使用的资源客户端，沿用同一账号、超时、重试和连接上下文。已有项目可继续直接构造 `HolaClient` 或 `AsyncHolaClient`。

## 版本与升级

个人令牌调用方式不变。从 1.4 迁移桌面应用时，请确认站点支持应用中心会话。旧应用凭据已失效，回退 SDK 无法在新版站点恢复浏览器登录。

- 用 `HolaPlatform.connect()` 或 `await AsyncHolaPlatform.connect()` 替换 `HolaOAuth`、`AsyncHolaOAuth` 登录。原来使用应用中心的代码也要移除 `base_url`、`client_id` 和 `scopes` 参数。
- 连接和桌面操作的异常由 `HolaOAuthError` 改为 `HolaPlatformError`。站点 HTTP 错误仍用 `HolaApiError` 处理。
- 移除 `revoke()` 调用，由用户在 Hola Chat 撤销授权。应用不再支持 `wallet.read`，内购由用户逐笔确认。

在源码包的 `pyproject.toml` 查看 SDK 版本，安装后也可用 `importlib.metadata.version("hola-sdk")` 查询。版本号依次为主版本、次版本和修订号。同一主版本保留已发布的方法、位置参数、关键字名、默认行为和异常语义。新增可选参数优先使用仅限关键字的形式。响应字典可增加字段，按需读取已有键即可。

`hola_sdk.API_VERSION` 表示生成时的 API 契约日期。使用新增方法前，请同时核对站点接口和本地 SDK 版本。例如 1.1.0 增加 `client.notifications.set_wallet_threshold(threshold=100)`，需要站点提供单笔提醒门槛接口和通知读写权限。仅保存接收范围仍可使用原有方法。

## 安装与首次调用

从 [GitHub Releases](https://github.com/ssaaxxx/hola-sdk/releases) 下载所需版本的 wheel，在下载目录安装。例如使用 2.5.5 时执行

```sh
python -m pip install ./hola_sdk-2.5.5-py3-none-any.whl
```

也可解压[最新正式版源码包](https://github.com/ssaaxxx/hola-sdk/releases/latest/download/hola-sdk.zip)，进入 `hola-sdk-release/python/`。使用主分支源码时进入 `hola-sdk-main/python/`。使用独立 Python 包时进入解压目录。在包含 `pyproject.toml` 的目录执行以下命令。

```sh
python -m pip install .
```

### Windows 应用中心

在「开发者中心 → 我的应用」登记应用，提交 Windows 版本供审核。用户登录 Hola Chat 0.4.30 或更高版本后，从应用中心启动应用。打包时请确保解释器和 SDK 在入口 EXE 进程内运行。直接运行 `python.exe` 或由启动器派生子进程执行脚本都无法连接应用中心。

客户端提供 `HOLA_BASE_URL` 和 `HOLA_CLIENT_ID`，SDK 自动核对站点与应用编号。手动设置这两个变量无法替代应用中心启动。

基础登录自动完成，若用户曾撤销授权，再次启动需重新确认。基础资料 `profile` 只有账号标识和名称，不能查询钱包余额。应用可分别声明支持云存档 `cloud.save`、成就 `achievements` 和排行榜 `leaderboards`，无需用户逐项开启。新版应用中心默认向好友展示动态和游玩记录，玩家可自行关闭。聊天分享和购买逐次确认。进度也可由应用自行保存在本机或自己的服务器上。

正式版的排行榜成绩和已解锁成就可公开展示。如果成就设为「解锁前隐藏」，即使好友已经解锁，查看者也要自己解锁后才能看到详情。内测版与正式版的成就和榜单相互独立。

请用 `platform.base_url`、`platform.client_id` 和 `platform.user.id` 区分本机数据。重连后核对三者再恢复未完成的操作，名称只用于展示。会话凭据仅在 SDK 内存中使用，不可转交应用服务器。请勿记录凭据或登录票据。

```py
from hola_sdk import HolaPlatform

with HolaPlatform.connect() as platform:
    print(platform.user.id, platform.user.name)
    platform.activity.set("旅行中")
    stats = platform.stats.get()
    print(stats.elapsed_seconds, stats.total_seconds)
```

异步入口的网络操作和桌面调用需要等待。实际应用请保持连接直到退出。

```py
import asyncio
from hola_sdk import AsyncHolaPlatform

async def main():
    async with await AsyncHolaPlatform.connect() as platform:
        print(platform.user.id, platform.user.name)
        await platform.activity.pause()
        await platform.activity.resume()
        print((await platform.stats.get()).total_seconds)

asyncio.run(main())
```

- 成功连接后自动计时。动态为单行纯文本，最多 48 个 Unicode 标量，首尾不能有空白，不含控制和格式字符。请勿填写敏感信息。`pause()` 暂停计时并清除动态，`resume()` 恢复计时和默认动态，`set(detail)` 也会恢复计时。时长依次为本次有效秒数和同一站点、账号、应用在本机累计的有效秒数，累计值包含本次。
- 连接时取得的账号标识和名称可直接读取。若需刷新显示名称，可调用 `platform.user.get()`，异步时加 `await`。
- 保持连接直到退出。会话凭据最长有效 5 分钟，SDK 会在请求前按需向原 Hola Chat 续期。账号、授权版本或权限变化时停止续期。退出 `with` 或 `async with` 后释放连接及凭据。需撤销授权时由用户在 Hola Chat 操作。
- 捕获 `HolaPlatformError` 后可按 `code` 核对原因。`desktop_unavailable` 提示从新版应用中心启动，`login_required` 提示先登录，`insufficient_scope` 表示当前应用缺少权限。断开后请核对原业务结果，再从应用中心重新启动。不会自动重放购买或分享。

#### 同玩好友

在开发者中心申请 `friends`，使用支持好友互动的站点和 Windows 版 Hola Chat 0.4.35 或更高版本。双方都同意并使用过本应用才会互相显示。每页最多 40 人，返回账号标识、昵称、头像键和本应用的公开游玩状态。没有展示游玩状态不代表离线。遇到 409 请从第一页重新查询。拉黑、隐藏和撤销会改变可见范围。

```py
from hola_sdk import HolaPlatform

with HolaPlatform.connect() as app:
    page = app.friends.list()
    while True:
        for friend in page:
            print(friend.name, friend.is_playing)
        if page.next is None:
            break
        page = app.friends.list(after=page.next)
```

互动前可查询单个好友。打开主页应由玩家点击触发。自建服务器可在下节核验请求中指定 `friendId`，比对返回的应用、用户和好友标识，拒绝缺项或失败的核验。每次使用新的挑战，不能直接用客户端传来的好友标识发奖。

#### 登录自建应用服务器

1. 应用服务器为本次登录生成 32 字节安全随机数，转为 64 位小写十六进制 `challenge`，与待登录会话绑定并设短时过期。
2. 客户端用 `platform.user.get_server_ticket(challenge)`（异步调用时加 `await`）请求 60 秒内有效的一次性登录票据，仅通过 HTTPS 交给自己的应用服务器。同一账号在本应用新取票据后，旧票据失效。
3. 应用服务器向预先配置的可信 Hola 站点发送 `POST /api/platform/verify`，JSON 请求体为 `{"ticket":"返回的票据","clientId":"已登记的应用编号","challenge":"原挑战值"}`。不带 Cookie 或 Authorization。站点、应用编号和挑战值都由服务端确定。
4. 仅当核验成功、返回的 `clientId` 一致且 `userId` 有效时，原子核销本次挑战，再为该用户创建会话。核验失败、超时、挑战已消耗或信息不符时拒绝登录，重试使用新挑战。

票据仅用于登录。客户端上报的账号标识和本机购买回执都不能作为应用服务器的发货凭证。

#### 共享空间

在开发者中心声明 `shared` 并由玩家授权。默认 `private` 仅本人可见。`friends` 需要双方都开通共享空间和好友互动，`public` 需要双方都开通 `shared.public`，仅向本应用中符合条件的玩家展示内容和作者昵称。公开前应让玩家明确选择。拉黑、隐藏、撤销授权会影响可见性。撤销后已分享内容转为私密，已下载的副本无法远程收回。

集合、场景和键长度 1 至 48，以小写字母开头，只用小写字母、数字、连字符和下划线。每个应用的每位玩家可保存 100 条限时内容（1 至 30 天，默认 7 天，每条 8 KiB）及 8 条长期内容（0 天，每条 256 KiB）。大小按紧凑 JSON 对象的 UTF-8 字节计算。只共享游戏数据，避免个人资料、凭据、音视频与二进制文件。始终验证字段范围，不能依赖共享内容判定奖励。

以下示例在玩家主动选择向好友放置路标后执行。异步版本用 `await` 调用同名方法。

```py
from uuid import uuid4
from hola_sdk import HolaPlatform

with HolaPlatform.connect() as platform:
    op = uuid4().hex
    saved = platform.shared.save("signs", "forest", "gate", {"x": 8, "y": 3},
                                 visibility="friends", operation_id=op)
    page = platform.shared.list("signs", "forest")
    for sign in page.items:
        print(sign.name, sign.likes, sign.data)
    # 打开时再取完整内容，点赞前确认玩家意图
    # sign = platform.shared.get(item_id)
    # platform.shared.like(sign.id, sign.version, liked=True)
```

`mine()` 列出本人内容，`feedback()` 只列获赞条目，`sample("signs", "forest")` 用于随机发现。列表中 `data` 可以为 `None`。把 `page.next` 传给 `after`，参考 `page.refresh_after` 秒刷新。更新时传 `expected_version=saved.version`，撤回用 `delete(saved.id, saved.version)`。取消点赞传 `liked=False`。

同一集合、场景和键只对应本人一条记录。空版本只创建，覆盖需传上次版本。写入前生成并保存非全零的 32 位小写十六进制操作编号。超时或回执不完整时保留原请求，同号同参重试。409 时核对原操作、条目版本及配额，确认新操作后再换编号。

场景可选 `friends`、`public` 或 `all`。每页至多 20 条及 16 KiB，按创建时间从新到旧，使用返回的下一页位置继续。抽样每五分钟轮换，不翻页。详情不可见时返回 404。进入场景再读取，刷新至少间隔一分钟，429 按 `Retry-After` 等待。SDK 只在当前会话中保留少量正文，重新验证权限后才复用，没有自动轮询。请用新页面的可见条目更新当前展示，单页缺项不能推断其他页的条目已删除。

#### 云存档、成就和排行榜

示例要求应用声明支持上述三项功能。代码先初始化一个存档，随后上报一项成就和一次分数。异步入口的方法同名，调用时加 `await`。

```py
from hola_sdk import HolaPlatform

with HolaPlatform.connect() as platform:
    save = platform.cloud.load("main")
    if save is None:
        platform.cloud.save("main", b'{"level":1}')
    else:
        print(save.version, len(save.data))
    progress = platform.achievements.report("travel", 3, 5)
    score = platform.leaderboards.submit("distance", 42)
    friends = platform.leaderboards.get("distance", audience="friends", season=score.season)
    for entry in friends.entries:
        print(entry.rank, entry.name, entry.score)
```

- 存档槽、成就和榜单标识以小写字母开头，只含小写字母、数字、下划线或连字符，最多 48 位。数据按应用隔离。
- `cloud.list()` 只列出摘要。每账号在本应用可使用 4 个槽，每槽最多 1 MiB 原始数据。原有超过 4 槽的账号仍可读取并原位更新，总量不能超过 4 MiB。`cloud.load(slot)` 仅在站点明确确认缺档时返回 `None`。`cloud.save(slot, data)` 使用该连接最近读取或保存的版本，尚未读写过时仅创建。可显式传 `expected_version=save.version`，空串仅创建。遇到 HTTP 409 `cloud_version_conflict` 时重新读取，比较内容后再决定是否写入。并发编辑请显式传入每份内容对应的原版本。
- `achievements.list()` 列出应用为当前玩家上报的进度。最多 128 项，首次上报指定固定目标，范围为 1～10 亿。传入 0 到目标之间的累计值，进度只增不减。单次成就用 `achievements.unlock("first_trip")`，已有目标时用 `achievements.unlock("travel", target=5)`。通过 `progress.unlocked` 判断是否完成。
- 在支持成就展示的站点，打开「开发者中心 → 我的应用」，提交版本时在「成就」页填写与 SDK 上报一致的编号。上例填写 `travel`。开启「解锁前隐藏」后，尚未解锁的玩家在「成绩与成就」里只会看到带锁的「隐藏成就」。应用仍按原方式上报进度，无需传入隐藏标记。
- Windows 版 Hola Chat 0.4.56 起，「我的库」按当前在架版本的清单显示解锁进度，隐藏项也计入总数。未配置清单时，「成绩与成就」仍展示应用已上报的记录。
- 每账号在本应用最多参与 16 个榜单。分数为 0～10 亿的整数，保留全期和当月最高分。榜单默认取全站前 20 名，`audience` 可选 `global` 或 `friends`，`season` 为 `all` 或 UTC 自然月 `YYYY-MM`，`limit` 为 1～100。
- 写入可传 `operation_id`，省略时自动生成。可用 `uuid.uuid4().hex` 事先分配并保留操作编号和原参数。异常可通过 `getattr(error, "operation_id", None)` 核对。超时或取消后操作可能已提交，SDK 不会自动重放。重试时使用原编号、原参数和原存档版本。同一站点、应用和账号下，三类写入共用操作编号，换操作时请用新编号。

用户主动点击分享时调用 `platform.share.app()`、`platform.share.invite("一起旅行吧")` 或 `platform.share.result("今天走了 42 公里")`。内容为不含链接的单行文字，最多 120 个 Unicode 标量，只有分享应用可省略。用户在 Hola Chat 内选择会话并确认，取消返回 `False`。

若 `HolaPlatformError.code` 为 `share_outcome_unknown`，分享结果尚未确认。发出请求后断线、超时或收到损坏的回执也会触发此错误。消息可能已送达，请让用户先核对聊天记录，不要自动重发。取消异步等待也无法撤回已发送的消息。

### 应用扩展内容 DLC

SDK 2.4.0 起，使用支持 DLC 的站点和 Windows 版 Hola Chat 0.4.40 或更高版本。请将示例中的 `atlas` 和 `island` 换成自己的 DLC 编号。编号以小写英文字母开头，限 1 到 40 位小写字母、数字、下划线或连字符。玩家在应用中心领取、购买及管理安装。

```py
from hola_sdk import HolaPlatform

with HolaPlatform.connect() as platform:
    for item in platform.dlc.list():
        print(item.id, item.name, item.owned, item.installed)
    if platform.dlc.is_installed("atlas"):
        print("已解锁星图")
    if platform.dlc.is_owned("island"):
        folder = platform.dlc.get_install_path("island")
        if folder is None:
            print("请在应用中心检查海岛资源包与本体版本")
```

使用 `AsyncHolaPlatform` 时，对以上四个方法分别使用 `await`。列表返回 `DlcItem`，包含未拥有的条目。已拥有只代表当前账号持有权益，载入时还要核对可用状态。解锁型 `unlock` 在已拥有且兼容时即可使用，无需下载。资源包 `resource` 还需安装并通过校验。未知编号的拥有和可用状态均为 `False`。仅检测为可用的独立资源包才会返回绝对目录，其他情况返回 `None`。

请按需查询，更新后重新获取目录。启动环境的 `HOLA_DLC_API` 仅用于判断客户端兼容性。旧客户端会收到 `unsupported_version`，暂时无法核对时会收到 `dlc_unavailable`。查询失败请保留此前的完整记录，稍后重试。不要根据缺失响应删除用户数据，或将客户端上传的状态用作服务器发放权益的凭证。

### 应用内购买

第三方应用须通过应用中心安装，并由当前 Hola Chat 账号启动。只有当前在架正式版的主进程可请求真实付款。先开通开发者收款，在开发者中心提交商品并等待上架。站点和客户端支持内购时，默认的 `profile` 即可请求购买。应用无法通过这组接口读取余额或自行扣款。

**内测沙箱。** 从支持沙箱的 Windows 应用中心启动当前内测版，在入口进程使用内测应用编号连接。无需开通收款或上架商品。旧版内测客户端可能返回 `store_unavailable`。

- 在内测构建中，将下例的 `star_train` 映射到 `sandbox_permanent`（永久，1 果果）或 `sandbox_consumable`（消耗品，0.01 果果）。可加后缀区分测试品，例如 `sandbox_permanent_blue`。编号总长不超过 40 个字符。
- 在「内购沙箱」窗口选择模拟成功、取消或余额不足。取消和余额不足都不产生订单。成功后可按原编号查单、重复请求同一回执、恢复未消耗商品和测试核销。永久商品只能买一次，同一消耗操作重试仍返回原结果。用新编号重复核销会收到 `store_conflict`。
- 测试订单不扣果果、不计入营业统计。每个站点、账号和内测应用在本机独立保存最多 1024 笔，重启后仍可查询。模拟订单号以 `facefeed` 开头，仅供识别。务必用内测应用编号隔离订单、存档和发货，禁止用测试回执发放正式权益。

**开发者自购会实际扣款。** 在支持自购的站点，开发者确认购买自己应用的内购商品后，果果从个人钱包转入本人的收款账户，提现照常收费。请按正常订单核对回执并发货。消耗品交付后照常核销。自购保留订单和收付款流水，不计入商品销量、销售额、销售明细或经营统计。Windows 版 Hola Chat 从 0.4.56 起在付款前提示自购。旧版即使没有这条提示，确认后也会实际扣款。

取得报价后展示名称、果果价格和类型。在用户点击购买时再提交同一份报价。永久商品为 `permanent`，消耗品为 `consumable`。以下示例使用上文连接的 `platform` 和示例商品编号 `star_train`，请按渠道换成在售或测试商品编号。

```py
from uuid import uuid4

product = platform.store.get("star_train")
print(product.name, product.kind, product.price)

def buy_after_click(product, save_pending):
    op = uuid4().hex
    # 由应用提供持久化函数。记录当前站点、账号、应用、操作编号和原报价。
    save_pending(op, product.sku, product.revision, product.price)
    result = platform.store.purchase(product, operation_id=op)
    if result.paid:
        return result.receipt
    return None
```

- 每笔新购买都需要用户在 Hola Chat 确认，明确取消返回 `paid=False`。操作编号为非全零的 32 位小写十六进制。省略时 SDK 自动生成，异常可用 `getattr(error, "operation_id", None)` 核对。为支持崩溃恢复，建议在提交前自行保存。
- 超时、断开、取消等待或 `HolaPlatformError.code == "store_outcome_unknown"` 时，保留原请求。收到不匹配的回执后，SDK 会关闭桌面连接。重新连接并核对站点、应用和账号后，用 `platform.store.get_order(op)` 查询原购买。返回 `None` 只说明暂未查到付款，不能据此换号重买。
- 若 `store_conflict`，可在原连接上核对订单。商品变化时重新展示报价并等待用户选择。若 `store_unavailable`，检查应用启动方式、当前版本及商品可用性。旧客户端可能断开连接。
- `paid` 表示该订单已付款。同号重查可能返回已交付或已消耗的订单。核对 `receipt.product` 和 `receipt.operation_id`，跳过 `receipt.consumed`，按 `receipt.order_id` 将发货与去重记录一起持久化。
- `for receipt in platform.store.owned()` 按需读取永久商品和未确认消耗的回执。永久权益按商品编号恢复，消耗品按订单号去重。遍历失败请保留已有权益。回执仅供本机应用使用，第三方服务器不能直接信任客户端上传的回执。
- 仅在消耗品交付完成后，使用另存的新编号调用 `platform.store.consume(receipt, operation_id=consume_op)`。若中断，先按原购买编号查询 `receipt.consumed`。未消耗且业务已交付时，用刚查到的回执和同一消耗编号继续确认。消耗回执中的 `operation_id` 始终是购买编号。报价和回执仅供当前连接使用，重连后重新读取。
- `AsyncHolaPlatform` 下对单次操作加 `await`，恢复使用 `async for receipt in platform.store.owned()`。写操作不会自动重放。

### 个人令牌

在开发者中心创建具有果果账户读取权限的个人 API 令牌。示例从环境变量读取站点地址 `HOLA_BASE_URL` 和令牌原文 `HOLA_API_TOKEN`。请勿将令牌写入源码或日志。

下面的余额简查需要站点支持 `GET /api/fruit/balance`。若站点仍只提供旧版钱包接口，请在示例中改用 `app.api.wallet.get_balance()`。

```python
import os
from hola_sdk import HolaApiError, HolaApp, HolaTransportError

app = HolaApp(
    base_url=os.environ["HOLA_BASE_URL"],
    token=os.environ["HOLA_API_TOKEN"],
)

try:
    print(app.wallet.balance())
except HolaApiError as exc:
    print(exc.status_code, exc.code, exc.error_field, exc.request_id, exc.retry_after, exc.submitted)
except HolaTransportError:
    print("未取得有效的钱包响应，请检查连接和站点地址")
```

- `base_url` 必填，使用自己的 HTTPS 站点地址，可带端口和部署子路径，末尾无需添加 `/api`。仅本机回环地址允许用 HTTP 调试。客户端直连该站点，不跟随重定向。
- `token` 必填，省略 `Bearer ` 前缀。SDK 仅在请求头中携带令牌。
- `timeout` 默认为 60 秒，限制每次阻塞网络操作的等待时间。可为耗时的签到操作设置更长时间，传入 `None` 可取消超时。中断等待后仍需核对写入结果。
- 连续调用时可使用 `with app:` 复用连接。退出时关闭空闲连接。未使用上下文管理器时仍会逐次关闭连接。

## 高层业务接口

1.3.0 新增的高层接口会核对会话身份和发送回执。访问对象属性不会发起网络请求。

### 读取和回复消息

使用消息中心读取权限，把目标会话编号放入 `HOLA_CONVERSATION_ID`。下面的示例只读取消息。

```python
with app:
    chat = app.chats.open(os.environ["HOLA_CONVERSATION_ID"])
    for message in chat.history(limit=10):
        print(message.sender.name, message.text)
```

`open` 仅读取会话身份。浏览会话列表时，可用 `app.chats.list(take=20, skip=0)` 一次获取一页已绑定身份的会话，无需再逐条打开。每页 1～200 条。

`history()` 默认从新到旧读取 50 条，`history(after=120)` 从序号 120 之后按升序读取。翻页按需进行，每页最多 160 条。读取不会标记已读或下载附件。若入群身份变化，请重新打开会话并核对草稿。

| 操作 | 同步调用 |
| --- | --- |
| 读取最新一条可见消息，没有消息时返回 `None` | `chat.latest()` |
| 精确查找账号并发送私聊 | `user = app.users.find("alice")`、`sent = user.send("你好")` |
| 发送文字、图片或文件 | `chat.send("你好")`、`chat.send_image("photo.jpg", caption="春天")`、`chat.send_file("report.pdf")` |
| 引用回复、回应、撤回 | `message.reply("收到")`、`message.react("👍")`、`message.recall()` |
| 转发文字或媒体给同一客户端打开的另一个会话 | `message.forward(other_chat)` |
| 读取卡片、提及和引用 | `message.content`、`message.raw.get("mentions")`、`message.raw.get("quote")` |

查找账号区分大小写。找不到用户时抛出 `HolaApiError`，状态码为 404。发送需要消息中心读写权限。`user.send` 会先发起或复用与此用户的私聊，再发送文字。需要连续发送多条消息时，可用首次发送得到的 `sent.conversation_id` 打开会话。

文字、图片、文件、回复和单条转发均返回 `SentMessage`。可直接读取 `conversation_id`、`operation_id`、`message_id`、`sequence` 和原始回执 `raw`。上传图片或文件时，`media` 保存上传回执字典，`upload_operation_id` 保存上传编号。其他情况下这两项均为 `None`。

从 `hola_sdk` 导入 `TextContent`、`ImageContent`、`StickerContent`、`RichImageContent`、`FileContent`、`PollContent`、`PatContent` 或 `UnknownContent`，用 `isinstance` 区分内容类型。图片和收藏表情都继承 `MediaContent`。未识别的卡片保留 `kind`、`version` 和原始 `data`。资源方法返回的消息字典也可交给 `hola_sdk.parse_content` 解析。

**需要恢复的发送先保存请求。** `draft = chat.prepare_send("你好")` 仅在本机分配操作编号。先把 `draft.export_json()` 保存到业务系统，再调用 `draft.submit()`。导出内容包含正文、引用编号、操作编号和会话范围，请按站点与账号妥善保存。重启后重新打开会话，用 `chat.restore_send(saved_json)` 恢复，核对后再提交。站点、账号、会话或入群身份不匹配时会拒绝恢复。跨语言恢复时请使用相同的站点地址。只忽略末尾的 `/`，主机名大小写、端口和部署路径都应保持原样。

发送、转发和农场操作可显式传 `operation_id`。每次省略编号的调用都会分配新编号。遇到 `HolaError`，先查看 `exc.operation_id`。图片和文件可另传 `upload_operation_id`，上传成功后通过 `on_uploaded` 立即保存回执。发送失败时可读取 `exc.upload_operation_id`、`exc.media_id`，按原编号和回执续发。重要操作在调用前保存编号与参数，避免进程退出时无法恢复。

### 钱包、订单、农场和通知

| 操作 | 同步调用 |
| --- | --- |
| 查询余额、按北京时间读最近七天流水 | `app.wallet.balance()`、`for row in app.wallet.statement(days=7): print(row.amount, row.balance_after)` |
| 按北京时间查今日收入和支出 | `totals = app.wallet.today()`、`totals.income`、`totals.expense` |
| 用已保存的业务订单号收款 | `order = app.payments.create(order_no=order_no, amount=100, purpose="线上画展门票")` |
| 恢复查单 | `order = app.payments.get(order_no, expected_amount=100)` |
| 一次核对多笔订单 | `orders = app.payments.get_many({"A_1": 100, "A_2": 80})`、`orders["A_1"].is_paid` |
| 读取本人农场与一块地的可浇水状态 | `farm = app.farm.load()`、`farm.plot(1).can_water` |
| 显式读取库存、用选中的种子播种 | `inventory = farm.inventory(page=1)`、`seed.plant([1, 2])`，其中 `seed` 从 `inventory.seeds` 选取 |
| 浇灌指定地块的当前作物、批量浇水或收获 | `farm.plot(1).water()`、`farm.water_all()`、`farm.harvest_all()` |
| 遍历未读通知、按需标记已读 | `app.notifications.unread(channel="farm")`、`notice.mark_as_read()` |
| 开启、关闭频道免打扰 | `app.notifications.mute("farm")`、`app.notifications.unmute("farm")` |

待付订单通过 `order.payment_url` 取得付款链接，其他状态该值为 `None`。用 `final = order.wait(timeout=60, adaptive=True)` 获取终态快照，仅当 `final.is_paid` 为真才可按业务单号去重交付。默认每 2 秒查询一次，开启自适应时，等待 10 秒、30 秒后间隔分别增至约 4 秒、6 秒。超时后按原单号查单。

同时跟踪多笔订单时，给 `get_many` 传入 1～20 组原业务单号和预期金额。一次查询返回以区分大小写的单号为键的字典，不会自行轮询。订单不可见或不存在时整批返回 HTTP 404。响应缺项、单号重复或金额不符时抛出 `HolaTransportError`。保留未确认订单，待核对后再交付。

农场状态按快照中的服务器时间计算。写入沿用原规则版本，返回 `succeeded`、`message`、`operation_id` 和 `raw`。批量操作以执行时符合条件的地块为准。需要查看新状态时重新调用 `app.farm.load()`。

未读通知按需分页，边遍历边标记时，遇到重叠会合并相邻两页。通知列表是实时结果。多设备同时操作时，页内位置可能变动，需要完整核对时请重新读取。

使用新功能前，请在站点 API 文档核对相应支持，例如精确查找账号、会话身份、时间线、卡片与转发回执、批量查单、独立余额接口和账单的 `take` 参数。旧站点可继续使用下文的资源方法。

## 异步调用

`AsyncHolaApp` 使用同样的参数，在工作线程中执行网络请求。以下代码使用具有果果账户读取权限的个人令牌，查询余额和本月账单。

```python
import asyncio
import os
from datetime import datetime, timedelta, timezone
from hola_sdk import AsyncHolaApp

async def recent(app: AsyncHolaApp, conversation_id: str):
    chat = await app.chats.open(conversation_id)
    async for message in chat.history(limit=10):
        print(message.sender.name, message.text)

async def main():
    today = datetime.now(timezone(timedelta(hours=8))).date()
    async with AsyncHolaApp(
        base_url=os.environ["HOLA_BASE_URL"],
        token=os.environ["HOLA_API_TOKEN"],
    ) as app:
        print(await app.wallet.balance())
        async for row in app.api.wallet.iter_statement(
            start=today.replace(day=1).isoformat(), end=today.isoformat(),
        ):
            print(row["id"], row["amount"])

asyncio.run(main())
```

同步客户端用 `for row in app.api.wallet.iter_statement(start=..., end=...)`。日期按北京时间计算，含首尾两天。两种客户端都按需读取下一页，保留首页快照，遇到快照变化、重复游标或缺页标志异常时抛出 `HolaTransportError`。需要时段合计可直接用 `get_statement` 读取第一页。

上面的 `recent` 展示异步会话用法。已授予消息中心读取权限时，可在 `async with` 内调用 `await recent(app, os.environ["HOLA_CONVERSATION_ID"])`。对象方法中的网络操作使用 `await`，如 `await chat.send("你好")`、`await order.wait()`。准备、导出和恢复请求都在本机完成，仅提交时需要 `await draft.submit()`。

异步调用中，网络方法使用 `await`，生成付款链接的本地方法 `get_payment_url` 直接调用。取消任务会停止等待和后续轮询，已发出的请求仍可能生效。工作线程需要等当前阻塞操作返回才会停止，建议保留网络超时。进度与上传回调在工作线程中执行，向事件循环传递结果可用 `loop.call_soon_threadsafe`。

## 底层资源接口

以下示例用 `client = app.api` 取得底层客户端。也可以从 `hola_sdk` 导入 `HolaClient` 并直接构造，参数和 `HolaApp` 相同。输入 `client.` 选择业务，再输入方法名。用 `help(client.messages)` 查看消息操作和参数，用 `help(client.messages.send)` 查看对应请求与权限。自动分页、等待支付和从路径发送附件会发出多次请求。

| 想做的事 | 调用 |
| --- | --- |
| 只查当前余额，返回整数 | `client.wallet.get_balance()` |
| 读取钱包及近期流水 | `client.wallet.get(include_transactions=True)` |
| 查看个人主页 | `client.profile.get()` |
| 查看最近的会话 | `client.conversations.get_inbox(take=20)` |
| 读取总未读数，含授权范围内未静音的通知 | `client.conversations.get_unread_count()` |
| 查看指定消息的上下文 | `client.messages.get_context(conversation_id, message_id)` |
| 查看媒体额度 | `client.media.get_quota()` |
| 查询未读的农场通知 | `client.notifications.list(channel="farm", unread_only=True)` |
| 设置农场通知免打扰 | `client.notifications.set_muted("farm", muted=True)` |

其他资源还有 `badges`、`checkin`、`groups`、`skins`、`farm`、`fishing`、`bistro`、`drawing`、`scratch` 和 `leaderboards`。各自使用对应的模块权限。

资源方法允许按位置传入路径中的编号。查询和正文参数使用 `snake_case` 关键字，SDK 负责转换成 API 字段名。查询参数传 `None` 时省略。正文中的可选字段有两种写法，省略参数时不发送该键，给可空字段显式传入 `None` 时发送 JSON `null`。嵌套对象和返回的字典使用 API 的 `camelCase` 键。类型提示见 `hola_sdk.models`，包含各接口的字符串枚举。数字字段可能是字符串。

成功响应按接口返回字典、列表、二进制 `bytes` 或空响应 `None`，查余额和查未读数的快捷方法直接返回整数。未绑定签到账号时 `client.checkin.get_binding()` 返回 `None`。HTTP 成功后仍需按业务核对回执。

`client.farm.execute` 与 `client.fishing.execute` 要求明确传入 `action`。所有农场操作，以及渔场的 `Begin` 和 `UpgradeRod`，还应带上确认操作时的规则版本 `version`。SDK 不会为你重新读取并接受变化后的规则。

## 开单与查单

开通开发者收款并授予读写权限后才能创建订单。下面的调用会实际开单。先保存本次的订单号、金额和用途，将业务订单号传入环境变量 `HOLA_ORDER_NO`。

```python
client = app.api
order_no = os.environ["HOLA_ORDER_NO"]
result = client.collections.create_order(
    order_no=order_no,
    amount=100,
    purpose="线上画展门票",
)
if not result["succeeded"]:
    print(result["message"])
elif (order := result.get("order")) and order["status"] == "pending":
    payment_url = client.collections.get_payment_url(order)
```

开单成功仅代表已生成收款码。按原订单号查询时只需开发者收款只读权限。开单超时也先查单，不要更换订单号重新开单。

```python
order = client.collections.get_order(os.environ["HOLA_ORDER_NO"])
print(order["status"], order["amount"])
```

可把 `payment_url` 编码为二维码交给付款人。需要等待付款时，用保存的订单号和原金额调用 `client.collections.wait_for_payment(order_no, expected_amount=100)`。每次查询都核对单号和金额。默认 `poll_interval=2` 秒，最短 1 秒，`timeout=60` 秒为等待预算。超时抛出 `TimeoutError`，订单仍可能有效。单号或金额不符、状态未知时抛出 `HolaTransportError`。

返回 `expired` 或 `disabled` 时停止等待，仅当 `status` 为 `paid` 时才可按订单去重交付。`orderNo` 在同一收款账号内去重，使用 1 至 64 位 ASCII 字母、数字、短横线或下划线，区分大小写。

## 发送和批量读取消息

下例需要消息中心读写权限。先将目标会话、正文与操作编号一起保存。新操作可用 `uuid.uuid4().hex` 生成编号。资源方法 `client.messages.send` 要求显式传入已有编号，避免重试时意外变成新消息。

```python
conversation_id = os.environ["HOLA_CONVERSATION_ID"]
receipt = client.messages.send(
    conversation_id,
    text="画展已开放预约",
    operation_id=os.environ["HOLA_OPERATION_ID"],
)
messages = client.messages.get_many(
    conversation_id, message_ids=[receipt["messageId"]],
)
```

群聊中可以把确认发送时的 `joinedSequence` 作为 `expected_joined_sequence` 传入。批量读取接受 1 至 40 个消息 ID。上传文件、图片用 `client.media.upload_file`、`client.media.upload_image`，`data` 传原始 `bytes`。图片需指定 `content_type`，支持 `image/png`、`image/jpeg`、`image/webp`、`image/gif`。访问对象存储签名地址时使用独立请求，切勿附带个人令牌。

### 图片、文件与卡片

下列示例沿用前文的 `conversation_id`。每次发送前单独保存一个新的 `operation_id` 和原始内容。群聊可传入确认时的 `expected_joined_sequence`。

| 操作 | 调用 |
| --- | --- |
| 发送本地图片 | `client.messages.send_image(conversation_id, file="photo.jpg", caption="今天的收获", operation_id=operation_id)` |
| 发送本地文件 | `client.messages.send_file(conversation_id, file="report.pdf", operation_id=operation_id)` |
| 发送收藏表情 | `client.messages.send_sticker(conversation_id, media_id=media_id, operation_id=operation_id)` |
| 群投票 | `client.messages.send_poll(conversation_id, question="明天种什么？", options=["玉米", "白菜"], hours=24, operation_id=operation_id)` |
| 图文混排 | `client.messages.send_rich_image(conversation_id, parts=[image_receipt, "今天的收获"], operation_id=operation_id)`，其中 `image_receipt` 是图片上传回执 |
| 转发整条图文 | `client.messages.forward_image(conversation_id, source_message_id=source_id, operation_id=operation_id)` |
| 转发文件 | `client.messages.forward_file(conversation_id, source_message_id=source_id, media_id=media_id, operation_id=operation_id)` |

底层 `send_image`、`send_file` 返回上传回执字典，`send_card`、`forward` 保留原有空响应。若要取得单条媒体或转发的完整消息回执，可使用 `client.messages.deliver`，在 `card` 和 `forward` 中只提供一项。

路径发送会先上传再发送卡片。上传与发送在各自范围去重，省略 `upload_operation_id` 时上传沿用发送编号。用 `on_uploaded` 回调保存上传回执。已上传但发送失败时，可用 `send_uploaded_image` 或 `send_uploaded_file` 保留原 `media_id`、发送编号及其他参数重试，文件还需传入原 `upload_operation_id`。转发已有消息复用原媒体，不消耗上传额度。

流式上传可用 `client.media.upload_file_stream(upload_operation_id, name="report.pdf", stream=source)` 或 `upload_image_stream`。站内下载可用 `client.media.download_file_to(media_id, message_id=message_id, stream=destination)` 或 `download_image_to`。传入二进制流，SDK 从当前位置读写，调用方负责关闭。可传 `progress` 回调接收累计字节数，或 `cancelled` 回调返回真以停止传输，抛出 `HolaCancelledError`。进度完成后仍需核对回执。失败时丢弃未完成的下载，重试上传须将流复位并沿用原编号、名称和字节。外部签名地址须单独下载，勿附加本站凭据或记录地址。

## 出错和重试

- HTTP 非成功响应抛出 `HolaApiError`。按 `status_code`、`code` 和 `error_field` 判断，`message` 用于展示，排查时记录 `request_id`。限流时参考 `retry_after`，该值保留 `Retry-After` 响应头原文，缺失时为 `None`。
- HTTP 503 且错误码为 `deployment_draining` 或 `deployment_maintenance` 时，`exc.submitted is False` 表示**本次尝试**未被受理。此前的请求仍可能已经生效。`submitted` 缺失或类型不符合布尔值时为 `None`，此时受理情况未知。
- 网络中断、超时、响应格式异常或响应超过 32 MiB 时抛出 `HolaTransportError`。已收到追踪编号时可读取 `request_id`。两类异常都继承自 `HolaError`。无效站点地址和令牌格式会在发出请求前触发 `ValueError`。
- 异常的 `category` 区分 `authentication`、`permission`、`rate_limit`、`server`、`request`、`network`、`invalid_response` 和 `cancelled`。具体原因请结合错误码和请求编号核对。
- 默认不重试。可在构造客户端时设置 `max_read_retries=2`，普通 GET 遇到短暂断连、超时或 HTTP 429、502、503、504 时按配置额外尝试，最多 3 次。遵循 `Retry-After`，等待超过 30 秒则直接抛出原异常。流式传输和写操作始终不自动重试。写入结果未知时，先用原编号核对业务状态。确认接口允许重试后，沿用原编号和原参数。请参阅站内 `/docs/api/reference` 的接口说明。
