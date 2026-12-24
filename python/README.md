# Hola Python SDK

用 Python 3.11 或更高版本通过个人 API 令牌或用户同意的应用授权调用 Hola。运行时只使用标准库。可用操作受授权范围和账号资格限制。SDK 不接收用户密码、网站 Cookie，也不连接 WebSocket。

## 选择入口

个人脚本可直接传入站点地址和个人令牌。为其他用户开发的桌面应用可通过 Hola Chat 或系统浏览器授权。

| 适用场景 | 同步入口 | 异步入口 |
| --- | --- | --- |
| Windows 应用中心登录、动态、时长、云存档、成就、排行榜和分享 | `HolaPlatform` | `AsyncHolaPlatform` |
| 通过系统浏览器登录，读取获准的基本资料和余额 | `HolaOAuth` | `AsyncHolaOAuth` |
| 直接操作用户、会话、订单、钱包、农场和通知 | `HolaApp` | `AsyncHolaApp` |
| 按 HTTP 接口传参、读取完整响应 | `app.api` 或独立的 `HolaClient` | `app.api` 或独立的 `AsyncHolaClient` |

`app.api` 就是当前应用使用的资源客户端，沿用同一账号、超时、重试和连接上下文。已有项目可继续直接构造 `HolaClient` 或 `AsyncHolaClient`。

## 版本与升级

在源码包的 `pyproject.toml` 查看 SDK 版本，安装后也可用 `importlib.metadata.version("hola-sdk")` 查询。版本号依次为主版本、次版本和修订号。同一主版本保留已发布的方法、位置参数、关键字名、默认行为和异常语义。新增可选参数优先使用仅限关键字的形式。响应字典可增加字段，按需读取已有键即可。

`hola_sdk.API_VERSION` 表示生成时的 API 契约日期。升级服务端后，已有调用可以继续使用原 SDK。使用新增方法前，请同时核对站点接口和本地 SDK 版本。例如 1.1.0 增加 `client.notifications.set_wallet_threshold(threshold=100)`，需要站点提供单笔提醒门槛接口和通知读写权限。仅保存接收范围仍可使用原有方法。

## 安装与首次调用

从 [GitHub Releases](https://github.com/ssaaxxx/hola-sdk/releases) 下载所需版本的 wheel，在下载目录安装。例如使用 1.4.0 时执行

```sh
python -m pip install ./hola_sdk-1.4.0-py3-none-any.whl
```

也可解压[最新正式版源码包](https://github.com/ssaaxxx/hola-sdk/releases/latest/download/hola-sdk.zip)，进入 `hola-sdk-release/python/`。使用主分支源码时进入 `hola-sdk-main/python/`。使用独立 Python 包时进入解压目录。在包含 `pyproject.toml` 的目录执行以下命令。

```sh
python -m pip install .
```

### Windows 应用中心

从 1.4.0 起，可通过当前 Windows 会话里已登录的 Hola Chat 请求授权。在支持应用中心的站点登记应用，审核通过后配置 `HOLA_CLIENT_ID` 和 `HOLA_BASE_URL`。地址只含协议、主机和可选端口，必须与聊天客户端一致。请在用户点击登录后连接。

```py
import os
from hola_sdk import HolaPlatform

with HolaPlatform.connect(os.environ["HOLA_BASE_URL"], os.environ["HOLA_CLIENT_ID"]) as platform:
    me = platform.user.get()
    print(me.name)
    platform.activity.set("旅行中")
    stats = platform.stats.get()
    print(stats.elapsed_seconds, stats.total_seconds)
```

异步入口的所有操作都可以等待。实际应用请保持连接直到退出。

```py
import asyncio
import os
from hola_sdk import AsyncHolaPlatform

async def main():
    site, client_id = os.environ["HOLA_BASE_URL"], os.environ["HOLA_CLIENT_ID"]
    async with await AsyncHolaPlatform.connect(site, client_id) as platform:
        print((await platform.user.get()).name)
        await platform.activity.pause()
        await platform.activity.resume()
        print((await platform.stats.get()).total_seconds)

asyncio.run(main())
```

- 默认仅请求 `profile`。另需读取余额时，传入 `scopes=("profile", "wallet.read")` 并调用 `platform.app.wallet.balance()`。异步版本在调用前加 `await`。同一授权不提供聊天或支付权限。
- 成功连接后自动计时。动态为单行纯文本，最多 48 个 Unicode 标量，首尾不能有空白，不含控制和格式字符。请勿填写敏感信息。`pause()` 暂停计时并清除动态，`resume()` 恢复计时和默认动态，`set(detail)` 也会恢复计时。时长依次为本次有效秒数和同一站点、账号、应用在本机累计的有效秒数，累计值包含本次。
- 退出上下文或调用 `close()`、`await aclose()` 结束计时、释放连接与内存中的凭据。显式调用 `platform.revoke()` 才会同时撤销站点授权。已确认的授权也可在账号设置中撤销。
- 桌面授权和每次分享最多各等待 3 分钟。首次启动计时需要客户端向站点确认授权，最多等待 60 秒。后续动态和计时请求最多各等待 5 秒。`timeout` 控制单次 HTTP 请求。通过 `HolaOAuthError.code` 区分 `desktop_unavailable`（打开新版 Hola Chat）、`login_required`（先登录）和 `access_denied`（用户拒绝）。取消、超时或断线后请核对授权状态，由用户决定是否重新连接。不会自动打开浏览器。

#### 云存档、成就和排行榜

三项权限可独立申请，登录时只请求已经审核且需要的权限。以下示例初始化一个存档，随后上报一项成就和一次分数。异步入口的方法同名，调用时加 `await`。

```py
import os
from hola_sdk import HolaPlatform

scopes = ("profile", "cloud.save", "achievements", "leaderboards")
with HolaPlatform.connect(os.environ["HOLA_BASE_URL"], os.environ["HOLA_CLIENT_ID"], scopes=scopes) as platform:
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
- `cloud.list()` 只列出摘要。每账号在本应用最多 16 个槽，每槽最多 256 KiB 原始字节。`cloud.load(slot)` 仅在站点明确确认缺档时返回 `None`。`cloud.save(slot, data)` 使用该连接最近读取或保存的版本，尚未读写过时仅创建。可显式传 `expected_version=save.version`，空串仅创建。遇到 HTTP 409 `cloud_version_conflict` 时重新读取，比较内容后再决定是否写入。并发编辑请显式传入每份内容对应的原版本。
- `achievements.list()` 列出进度。最多 128 项，首次上报指定固定目标，范围为 1～10 亿。传入 0 到目标之间的累计值，进度只增不减。单次成就用 `achievements.unlock("first_trip")`，已有目标时用 `achievements.unlock("travel", target=5)`。通过 `progress.unlocked` 判断是否完成。
- 每账号在本应用最多参与 16 个榜单。分数为 0～10 亿的整数，保留全期和当月最高分。榜单默认取全站前 20 名，`audience` 可选 `global` 或 `friends`，`season` 为 `all` 或 UTC 自然月 `YYYY-MM`，`limit` 为 1～100。
- 写入可传 `operation_id`，省略时自动生成。可用 `uuid.uuid4().hex` 事先分配并保留操作编号和原参数。异常可通过 `getattr(error, "operation_id", None)` 核对。超时或取消后操作可能已提交，SDK 不会自动重放。重试时使用原编号、原参数和原存档版本。同一站点、应用和账号下，三类写入共用操作编号，换操作时请用新编号。

用户主动点击分享时调用 `platform.share.app()`、`platform.share.invite("一起旅行吧")` 或 `platform.share.result("今天走了 42 公里")`。内容为不含链接的单行文字，最多 120 个 Unicode 标量，只有分享应用可省略。用户在 Hola Chat 内选择会话并确认，取消返回 `False`。分享和新增权限需要支持这些功能的桌面端和站点。旧桌面端可能在收到分享请求时断开连接。

若 `HolaOAuthError.code` 为 `share_outcome_unknown`，分享结果尚未确认。发出请求后断线、超时或收到损坏的回执也会触发此错误。消息可能已送达，请让用户先核对聊天记录，不要自动重发。取消异步等待也无法撤回已发送的消息。

### 应用内购买

仅限通过应用中心安装、由当前 Hola Chat 账号启动的已上架第三方应用当前版本。先开通开发者收款，在开发者中心提交商品并等待上架。请将 SDK 和解释器打包为由入口 EXE 在本进程运行的 Windows 程序。直接启动 `python.exe`、派生子进程执行脚本或由解包器启动另一个进程都无法发起内购。需要支持内购的站点和客户端，默认的 `profile` 即可。应用无法通过这组接口读取余额或自行扣款。

取得报价后展示名称、果果价格和类型。在用户点击购买时再提交同一份报价。永久商品为 `permanent`，消耗品为 `consumable`。以下示例使用上文连接的 `platform` 和示例商品编号 `star_train`，请换成自己的在售商品编号。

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
- 超时、断开、取消等待或 `HolaOAuthError.code == "store_outcome_unknown"` 时，保留原请求。收到不匹配的回执后，SDK 会关闭桌面连接。重新连接并核对站点、应用和账号后，用 `platform.store.get_order(op)` 查询原购买。返回 `None` 只说明暂未查到付款，不能据此换号重买。
- 若 `store_conflict`，可在原连接上核对订单。商品变化时重新展示报价并等待用户选择。若 `store_unavailable`，检查应用启动方式、当前版本及商品可用性。旧客户端可能断开连接。
- `paid` 表示该订单已付款。同号重查可能返回已交付或已消耗的订单。核对 `receipt.product` 和 `receipt.operation_id`，跳过 `receipt.consumed`，按 `receipt.order_id` 将发货与去重记录一起持久化。
- `for receipt in platform.store.owned()` 按需读取永久商品和未确认消耗的回执。永久权益按商品编号恢复，消耗品按订单号去重。遍历失败请保留已有权益。回执仅供本机应用使用，第三方服务器不能直接信任客户端上传的回执。
- 仅在消耗品交付完成后，使用另存的新编号调用 `platform.store.consume(receipt, operation_id=consume_op)`。若中断，先按原购买编号查询 `receipt.consumed`。未消耗且业务已交付时，用刚查到的回执和同一消耗编号继续确认。消耗回执中的 `operation_id` 始终是购买编号。报价和回执仅供当前连接使用，重连后重新读取。
- `AsyncHolaPlatform` 下对单次操作加 `await`，恢复使用 `async for receipt in platform.store.owned()`。写操作不会自动重放。

### 浏览器授权

从 1.4.0 开始，可以在支持第三方应用授权的站点申请应用。待审核通过后，将站点地址和应用编号分别设为 `HOLA_BASE_URL` 和 `HOLA_CLIENT_ID`。下面的示例需要基本资料和余额两项权限。

```py
import os
from hola_sdk import HolaOAuth

auth = HolaOAuth(os.environ["HOLA_BASE_URL"], os.environ["HOLA_CLIENT_ID"])
with auth.login(scopes=["profile", "wallet.read"]) as app:
    me = app.me()
    print(me.name, app.wallet.balance())
```

若只需识别用户，调用 `auth.login()` 即可，默认只请求必选的 `profile`。用站点地址与 `me.id` 一起区分账号，`me.name` 用于展示。`wallet.read` 当前仅允许余额简查，可调用 `app.wallet.balance()` 或 `app.api.wallet.read_balance()`。其余钱包、聊天等资源仍需个人令牌。

在异步程序中可这样调用。

```py
import asyncio
import os
from hola_sdk import AsyncHolaOAuth

async def main():
    auth = AsyncHolaOAuth(os.environ["HOLA_BASE_URL"], os.environ["HOLA_CLIENT_ID"])
    async with await auth.login() as app:
        print((await app.me()).name)

asyncio.run(main())
```

- 在有浏览器的用户设备上运行。SDK 只在 `127.0.0.1` 临时端口等待回调，核对站点、请求状态后用 PKCE 兑换一次性授权码。默认等待 180 秒，可用 `login(timeout=90)` 调整。不要记录网址、回调或令牌。
- 自定义打开方式可传同步函数 `open_browser(url)`。该函数在工作线程中执行，返回 `False` 表示打开失败。等待浏览器期间超时或取消，SDK 会关闭监听并停止登录，但无法强制中止外部启动函数。请让它及时返回，否则同一授权实例再次登录会报 `browser_error`，直至它结束。
- 令牌只保存在本次应用实例的内存中。`app.api` 与高层方法共用授权，普通读取可并发。需要续期时，SDK 先等待已发出的读取完成，避免旧令牌提前失效。退出上下文只释放空闲连接。若要结束授权，调用 `app.revoke()` 或 `await app.revoke()`，也可在网站账号设置中撤销。
- 授权失败可捕获 `HolaOAuthError`。检查 `code`，例如 `access_denied` 表示用户取消，`timeout` 表示等待超时，`insufficient_scope` 表示当前授权不支持该操作。续期结果不明时 SDK 停止使用该授权，需重新调用 `login()`。撤销结果不明时先在账号设置中核对。请求受保护的接口时仍可能遇到 `HolaApiError`，例如授权已失效时的 HTTP 401。
- 续期或撤销遇到 HTTP 429 且站点明确返回 `rate_limited`、未受理本次请求时，SDK 抛出 `HolaOAuthError`。等待 `exc.retry_after` 指示的秒数后，续期限流可再次调用原读取方法，撤销限流只可再次手动调用 `revoke()`，当前实例不能继续读取或续期。等待期间重复调用不会再次请求相应接口，SDK 也不会自动重放请求。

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
