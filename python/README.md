# Hola Python SDK

用 Python 3.11 或更高版本调用 Hola 接受个人 API 令牌的 HTTP 接口。运行时只使用标准库。可用操作受令牌权限和账号资格限制。网站登录、仅限 Cookie 会话的操作和 WebSocket 均不在此包中。

## 版本与升级

在源码包的 `pyproject.toml` 查看 SDK 版本，安装后也可用 `importlib.metadata.version("hola-sdk")` 查询。版本号依次为主版本、次版本和修订号。同一主版本保留已发布的方法、位置参数、关键字名、默认行为和异常语义。新增可选参数优先使用仅限关键字的形式。响应字典可增加字段，按需读取已有键即可。

`hola_sdk.API_VERSION` 表示生成时的 API 契约日期。升级服务端后，已有调用可以继续使用原 SDK。使用新增方法前，请同时核对站点接口和本地 SDK 版本。例如 1.1.0 增加 `client.notifications.set_wallet_threshold(threshold=100)`，需要站点提供单笔提醒门槛接口和通知读写权限。仅保存接收范围仍可使用原有方法。

## 安装与首次调用

将下载的源码包解压，在包含 `pyproject.toml` 的目录运行 `python -m pip install .`。如果使用完整仓库，在仓库根目录运行 `python -m pip install ./Sdk/python`。

在开发者中心创建具有果果账户读取权限的个人 API 令牌。示例从环境变量读取站点地址 `HOLA_BASE_URL` 和令牌原文 `HOLA_API_TOKEN`。请勿将令牌写入源码或日志。

```python
import os
from hola_sdk import HolaApiError, HolaClient, HolaTransportError

client = HolaClient(
    base_url=os.environ["HOLA_BASE_URL"],
    token=os.environ["HOLA_API_TOKEN"],
)

try:
    print(client.wallet.get_balance())
except HolaApiError as exc:
    print(exc.status_code, exc.code, exc.error_field, exc.request_id, exc.retry_after, exc.submitted)
except HolaTransportError:
    print("未取得有效的钱包响应，请检查连接和站点地址")
```

- `base_url` 必填，使用自己的 HTTPS 站点地址，可带端口和部署子路径，末尾无需添加 `/api`。仅本机回环地址允许用 HTTP 调试。客户端直连该站点，不跟随重定向。
- `token` 必填，省略 `Bearer ` 前缀。SDK 仅在请求头中携带令牌。
- `timeout` 默认为 60 秒，限制每次阻塞网络操作的等待时间。可为耗时的签到操作设置更长时间，传入 `None` 可取消超时。请求为同步调用，中断等待后仍需核对写入结果。

## 选择资源和操作

输入 `client.` 选择业务，再输入方法名。用 `help(client.messages)` 查看消息操作和参数，用 `help(client.messages.send)` 查看对应请求与权限。每个方法只发起一次请求。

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
order_no = os.environ["HOLA_ORDER_NO"]
result = client.collections.create_order(
    order_no=order_no,
    amount=100,
    purpose="线上画展门票",
)
if not result["succeeded"]:
    print(result["message"])
```

开单成功仅代表已生成收款码。按原订单号查询时只需开发者收款只读权限。开单超时也先查单，不要更换订单号重新开单。

```python
order = client.collections.get_order(os.environ["HOLA_ORDER_NO"])
print(order["status"], order["amount"])
```

核对订单号、金额和付款状态后再交付，交付时按订单去重。`orderNo` 在同一收款账号内去重，使用 1 至 64 位 ASCII 字母、数字、短横线或下划线，区分大小写。

## 发送和批量读取消息

下例需要消息中心读写权限。先将目标会话、正文与操作编号一起保存。新操作可用 `uuid.uuid4().hex` 生成编号。SDK 要求显式传入已有编号，避免重试时意外变成新消息。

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

## 出错和重试

- HTTP 非成功响应抛出 `HolaApiError`。按 `status_code`、`code` 和 `error_field` 判断，`message` 用于展示，排查时记录 `request_id`。限流时参考 `retry_after`，该值保留 `Retry-After` 响应头原文，缺失时为 `None`。
- HTTP 503 且错误码为 `deployment_draining` 或 `deployment_maintenance` 时，`exc.submitted is False` 表示**本次尝试**未被受理。此前的请求仍可能已经生效。`submitted` 缺失或类型不符合布尔值时为 `None`，此时受理情况未知。
- 网络中断、超时、响应格式异常或响应超过 32 MiB 时抛出 `HolaTransportError`。已收到追踪编号时可读取 `request_id`。两类异常都继承自 `HolaError`。无效站点地址和令牌格式会在发出请求前触发 `ValueError`。
- SDK 不会自动重发请求。写操作遇到超时、中断或结果未知时，先用原编号核对业务状态。确认接口允许重试后，沿用原编号和原参数。请参阅站内 `/docs/api/reference` 的接口说明。

## 维护和验证

生成脚本、OpenAPI 契约和离线测试位于完整源码仓库。以下命令从仓库根目录运行。

```sh
python Sdk/python/tools/generate.py
python Sdk/python/tools/generate.py --check
python -m unittest discover -s Sdk/python/tests -v
```

生成器从 `docs/openapi.json` 选取接受 `personalToken` 的操作，按 `Sdk/operations.json` 分组命名，更新 `client.py` 和 `models.py`。`--check` 只核对生成结果。
