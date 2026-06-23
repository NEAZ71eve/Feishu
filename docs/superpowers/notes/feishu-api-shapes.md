# 飞书真实 API 形状核对记录（lark-* 联调）

> 核对时间：2026-06-23。应用 appId=`cli_aab080a9a5fb9be0`，授权用户=「不想于勒」(open_id `ou_9d4d576cf42ad46b709d532d1c729c1c`)，user/bot 双身份均 ready。
> 核对工具：lark-cli v1.0.56（contact / drive / im / event 子命令 + schema）。lark-cli 是 Agent 侧核对工具，运行时仍由 `backend/app/feishu/real.py` 的 httpx 直连飞书 OpenAPI。
> 代码假设来源：`backend/app/feishu/real.py`（`list_users` / `exchange_oauth` / `list_folder_docs` / `get_doc_content` / `send_message` / `verify_webhook`）、`backend/app/api/bot.py`（webhook 解析）。

## 1. 通讯录 contact/v3——user 对象字段

**核对方法**：
- `lark-cli contact +get-user --as user`（查自己）
- `lark-cli contact +get-user --as bot --user-id ou_9d4d576cf42ad46b709d532d1c729c1c --user-id-type open_id`

**真实形状**：
- `--as user` 返回：`open_id`、`union_id`、`name`、`en_name`、`tenant_key`、头像字段。**不含 `user_id`，不含 `department_ids`**。
- `--as bot` 返回：`open_id`、`union_id`、`mobile_visible`。**不含 `user_id`，不含 `department_ids`**。

**Gate 结论：⚠️ 有 delta（待 Task 6 确认）**
- `real.py list_users` 读 `/contact/v3/users`（**列表**端点）的 `item["user_id"]`、`item.get("open_id")`、`item["department_ids"][0]`、`item.get("status",{}).get("is_activated")`。
- v3 **get-user** 单查不返回 `user_id`/`department_ids`；**列表**端点 `/contact/v3/users` 传 `user_id_type=user_id` 时通常可返回 `user_id`（依赖 `contact:user.id:readonly` 等 scope），但本应用当前已授权 scope 中未见 `contact:user.id:readonly`，且 get-user 实测无 `user_id`。
- **风险**：若列表端点同样不返回 `user_id`，`real.py list_users` 的 `item["user_id"]` 会 `KeyError`。需在 Task 6 真实通讯录同步时实测；若失败，改为 `item.get("user_id") or item.get("open_id")` 容错。
- `open_id` 字段存在 ✅（Task 4 已补 `feishu_open_id`）。
- `department_ids` 字段名（复数列表）✅ 与代码一致。

## 2. 云空间 drive/v1/files——modified_time 格式与 type 枚举

**核对方法**：
- `lark-cli drive +pull --help`（tip 确认 Drive 用 `modified_time` 字段名、type 枚举含 file/docx/sheet/bitable/mindnote/slides/shortcut/folder）
- `lark-cli drive +search --as user --query "" --page-size 3`（Search v2 实样，见下）

**真实形状（Search v2 实样）**：
```
results[].result_meta = {
  "token": "...", "doc_types": "BITABLE", "url": "https://my.feishu.cn/base/...",
  "create_time": 1782053378, "create_time_iso": "2026-06-21T22:49:38+08:00",
  "update_time": 1782053381, "update_time_iso": "2026-06-21T22:49:41+08:00",
  "owner_id": "ou_...", ...
}
```
- 时间戳为 **epoch 秒**（整数；`/drive/v1/files` 列表端点返回字符串形式，同为 epoch 秒）。
- 用户云空间现有文档均为 `BITABLE`（多维表格）类型。

**Gate 结论：⚠️ 部分 delta**
- `real.py list_folder_docs` 读 `GET /drive/v1/files?folder_token=...` 的 `data.files[]`，每项取 `token`/`type`/`name`/`modified_time`。字段名与 `+pull` tip 一致 ✅。
- `modified_time` 为 epoch 秒字符串 ✅；`_epoch_to_iso` 已兼容秒/毫秒（>1e12 当毫秒），防御充分 ✅。
- ftype 映射 `{"doc":"docx","docx":"docx","sheet":"sheet","wiki":"wiki"}.get(type,"docx")`：`bitable`/`mindnote`/`slides`/`shortcut` 落到默认 `docx`。**delta**：用户云空间实为 BITABLE，`get_doc_content` 会用 bitable token 调 `/docx/v1/documents/{token}/raw_content`，预期 404/失败。MVP 可接受（`sync_status=failed`），但 Task 6 绑定真实文件夹时应优先选含 `docx`/`doc` 类型文档的文件夹，或在后续把 bitable 等类型显式跳过/特殊处理。
- 注：lark-cli 无直接「列文件夹子项」命令（`+pull`/`+search` 走不同 API），`open.feishu.cn` WebFetch 被网络策略拦截，`/drive/v1/files` 列表端点的响应未做实测；形状结论基于 `+pull` tip + Search v2 实样 + 该 API 的长期稳定规范。Task 6 绑定真实文件夹时可端到端实测。

## 3. 云文档 docx/v1/documents/{token}/raw_content

**核对方法**：lark-cli 无 `docx`/`docs` service 暴露 raw_content；`open.feishu.cn` WebFetch 被拦截。

**Gate 结论：⚠️ 未实测，基于规范**
- `real.py get_doc_content` 调 `GET /docx/v1/documents/{doc_token}/raw_content`，读 `data.content`（纯文本）；`sheet` 类型特殊返回占位。
- 该 API 是飞书长期稳定的 docx 纯文本抽取接口，`data.content` 为纯文本。未做实测（无 lark-cli 直连命令 + WebFetch 受限）。
- Task 6 绑定真实 docx 文档后端到端验证；若该接口已废弃，改用等价原生 API（如 `docx/v1/documents/{token}/blocks` 遍历 + 文本块拼接，或 lark-cli `docs` 等价命令）。

## 4. IM——send_message 与事件 schema

### 4a. send_message
**核对方法**：`lark-cli im +messages-send --as bot --user-id <自己 open_id> --text "..." --dry-run`

**真实形状（dry-run）**：
```
POST /open-apis/im/v1/messages  params: receive_id_type=open_id
body: { "receive_id": "ou_...", "msg_type": "text", "content": "{\"text\":\"...\"}" }
```

**Gate 结论：✅ 一致**
- 与 `real.py send_message`（`POST /im/v1/messages?receive_id_type=open_id`，body `{receive_id, msg_type, content}`，`msg_type=interactive` + 卡片 JSON 作为 content 字符串）请求形状完全一致 ✅。

### 4b. 实际发送
**核对方法**：`lark-cli im +messages-send --as bot --user-id ou_9d4d... --text "..."`（去掉 --dry-run）

**真实结果**：失败，`code=230101` "Sending messages to users is temporarily unavailable."

**Gate 结论：⚠️ Task 6 前置条件（非代码缺陷）**
- 飞书 bot 主动给用户发 p2p 消息前，**用户须先在飞书里向 bot 发过消息建立会话**。当前未建立会话故 230101。
- Task 6 Step 6：用户须先在飞书给机器人发一条消息（这也正是触发 `im.message.receive_v1` webhook 事件的前提）。建立会话后 bot 回卡片即可送达。
- 请求形状已由 dry-run 确认 ✅，无需改代码。

### 4c. 事件 schema im.message.receive_v1
**核对方法**：`lark-cli event schema im.message.receive_v1`

**真实形状（lark-cli 归一化扁平视图）**：
```
{ chat_id, chat_type, content, create_time, event_id, message_id, message_type,
  sender_id(open_id), timestamp, type }
```

**Gate 结论：⚠️ 视图 delta（字段一致，层级不同）**
- lark-cli `event schema` 给的是**归一化扁平**视图（content / sender_id 在顶层）。`bot.py` 解析的是飞书**原始 v2 webhook 嵌套**载荷：`event.event.message.content`（JSON 字符串含 `text`）、`event.event.sender.sender_id.open_id`。
- 两者**字段存在性一致**（content 为 JSON 字符串、sender 为 open_id）✅；`bot.py` 的嵌套解析符合飞书 event v2（schema 2.0）webhook 实际投递格式，正确。
- lark-cli 的扁平 schema 是其消费抽象，与 webhook 实投的嵌套 JSON 不同——核对时勿混淆。Task 6 用真实 webhook 投递端到端验证 `bot.py` 解析路径。

## 待 Task 6 确认项

1. **`exchange_oauth` 的 `user_id`**：`real.py exchange_oauth` 调 `/authen/v1/access_token`（OAuth 换码端点）读 `data["user_id"]`。该端点 lark-cli 不直接暴露、需真实 OAuth code 才能调，**本任务无法验证**。Task 6 真实 OAuth 登录时确认：若 authen 响应不含 `user_id`（部分应用类型仅返回 open_id/union_id），`exchange_oauth` 会 `KeyError`，需改 `data.get("user_id") or data.get("open_id")` 容错，并相应调整超管判断（`SUPER_ADMIN_FEISHU_USER_IDS` 改用 open_id）。
2. **`SUPER_ADMIN_FEISHU_USER_IDS` 取值**：依赖上一项——超管判断（`app/api/deps.py`、`app/api/auth.py`、`app/services/auth_service.py`）比对 `user.feishu_user_id`。真实登录后用实际返回的 ID（user_id 或 open_id）填入 `.env`。
3. **`/contact/v3/users` 列表端点是否返回 `user_id`**：Task 6 真实通讯录同步实测，见第 1 节 delta。
4. **`/drive/v1/files` 列表端点实测 + docx raw_content 实测**：Task 6 绑定真实 docx 文件夹端到端验证，见第 2、3 节。
5. **webhook `im.message.receive_v1` 实投嵌套载荷**：Task 6 配置公网 webhook 地址 + 用户先给 bot 发消息后实测 `bot.py` 解析，见第 4c 节。

## 端到端联调

（Task 6 填写：通过项 / 遗留项）
