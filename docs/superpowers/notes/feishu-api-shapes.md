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

> 联调时间：2026-06-23。cloudflared quick tunnel `https://aware-marker-opposite-jason.trycloudflare.com` → `localhost:8000`。测试文件夹 `YFU2fpDyClwVOkdXxDpcf5jgnyb`（用户已授权应用为协作者 + 后台开通并发布 `drive:drive:readonly`）。测试 docx `PTUWdctofofGEKxm7i7ciXUrncg`（《请假流程说明》，lark-cli docs +create 创建）。

### ✅ 通过项

1. **通讯录同步**：`/contact/v3/users` 列表端点对该应用仅返回 `open_id`/`union_id`（无 `user_id`/`department_ids`，bot 通讯录权限范围所限）。`list_users` 的 `.get("user_id") or .get("open_id")` 容错生效，user 入库 `feishu_user_id=feishu_open_id=ou_9d4d576cf42ad46b709d532d1c729c1c`、name=`不想于勒`。**Task 2 预测的 delta 1 证实并已修复。**

2. **OAuth 免登**（commit ae3ee8a）：
   - `exchange_oauth` 调 `/authen/v1/access_token` 实测：**成功响应不含 `user_id`**，`data.get("user_id") or data.get("open_id")` 回退 open_id 生效。**Task 2 预测的 delta「exchange_oauth user_id」证实。**
   - **新发现 bug**：authen 错误响应（OAuth code 一次性，重复消费时）返回顶层 `{code:20003,msg:'code has been used'}`，**无 `data` 字段**。原代码 `r.json()["data"]` → `KeyError` 黑盒。改为检测 `data` 缺失抛含响应体的可读 RuntimeError。TDD 覆盖 `test_real_exchange_oauth_raises_readable_error_on_used_code`。
   - **新发现 bug**：前端 `Login.tsx` `useEffect` 依赖 `[params,nav]`，React StrictMode 开发模式双调用 effect → `/api/auth/login` 重复调用 → 第二次 `code has been used` 500。`useRef` 守卫确保 OAuth code 只消费一次。登录链路打通，JWT 颁发，超管 `SUPER_ADMIN_FEISHU_USER_IDS=ou_9d4d...` 命中 → 管理页无 403。

3. **文档入库**（Step 4）：
   - `/drive/v1/files?folder_token=` 实测 ✅（Task 2 未实测项补全）：返回 `data.files[]`，字段 `token`/`type`/`name`/`modified_time`(epoch秒字符串) 与代码一致。**注意 `name` 可能为空字符串**（部分 docx 无标题），`item.get("name","")` 容错正确。
   - **前置条件**：bot tenant token 默认无权访问用户私有文档，需 (a) 后台开通并**发布版本** `drive:drive:readonly` scope；(b) 用户把文件夹**分享给应用**（添加协作者）。缺任一即 99991672/1770032 forbidden。
   - `/docx/v1/documents/{token}/raw_content` 实测 ✅（Task 2 唯一未实测项补全）：返回 `data.content` 纯文本，对空文档返回 `\n\n`，对有正文文档返回完整文本。`get_doc_content` 形状假设全部正确。
   - 入库结果：2 篇 docx `sync_status=ok`，`feishu_updated_at` 由 epoch 秒正确解析为 ISO（`2026-06-23 11:36:08`）——**Task 3 的 `_epoch_to_iso` 修复在真实数据上验证生效**。

4. **检索**（Step 5）：`search("请假")` / `search("审批")` 均命中测试文档，空文档不误命中。ILIKE 检索 + 部门可见性过滤逻辑正确。

5. **bot webhook 公网可达**：cloudflared tunnel `/api/bot/webhook` 经 `https://...trycloudflare.com` 可达后端，`/health` 200。事件订阅地址可配置。

### ⏳ Step 6 待完成

（已完成，见下）

### 遗留项（MVP 可接受）

- 通讯录仅同步到 1 个 user / 0 department（bot 通讯录权限范围所限，非代码缺陷）。`visible_dept_ids` 部门可见性过滤在真实环境因无部门数据暂未端到端验证（mock 已覆盖）。
- 用户云空间原多为 BITABLE，`ftype` 映射把 bitable 落到 docx → `get_doc_content` 会失败（`sync_status=failed`）。本次联调用 docx 文件夹规避；生产建议显式跳过非 docx 类型或特殊处理 bitable。
- cloudflared quick tunnel URL 每次启动变化，生产需固定域名或 named tunnel。

### ✅ Step 6 bot Q&A 回卡片（commit 见 reply 路径提交）

**联调实测发现第 3 个真实 bug**：bot 主动 `send_message` 给用户 p2p 消息触发 `230101 "Sending messages to users is temporarily unavailable"`（飞书限制 bot 主动发消息给用户）。即便 bot 已发布、`im:message` scope 已开通、用户已主动给 bot 发消息建立会话，主动 send 仍 230101。

**正确路径**：webhook 收到 `im.message.receive_v1` 后，取 `event.event.message.message_id`，用 **reply API** `POST /im/v1/messages/{message_id}/reply`（body `{msg_type, content}`，无 `receive_id`）回复用户消息。reply 不受 230101 限制。

实测：手动调 reply API → `code=0 success`；webhook 端到端 → `reply_message code=0`，飞书端收到检索卡片。

**改动**：
- `FeishuProvider` 协议 + Real/Mock 实现新增 `reply_message(message_id, card)`。
- `handle_message` 新增可选 `message_id` 参数：有则走 `reply_message`（webhook 路径），无则回退 `send_message`（兼容 mock 测试与无 webhook 上下文调用）。
- `bot.py` 取 `message_id` 传入 `handle_message`。
- TDD：`test_real_reply_message_uses_reply_api_endpoint` 断言打 reply 端点 + body 无 receive_id。40/40 测试通过。

**应用收敛**：联调中发现 OAuth/通讯录/入库与 bot 事件分属两个 app（`open_id` 应用维度，跨应用报 `cross app` 99992361）。最终收敛到单一知识库应用 `cli_aab256cb44f8dbe5`：开通 `drive:drive:readonly` + `im:message` + `contact:contact`（contact 应用态 scope 仍未完全生效，通讯录同步报 400 非致命）+ 注册重定向 URI + 发布版本。`SUPER_ADMIN_FEISHU_USER_IDS` 改为该应用维度 open_id `ou_df4b67415565521009970e35d3c155a8`。

### 端到端联调总结

三个 deferred 的真实模式 bug 全部在联调中实测发现并 TDD 修复：
1. ingest 时间戳 epoch→ISO（Task 3，真实数据验证 `_epoch_to_iso` 生效）
2. bot 按 open_id 查用户（Task 4，真实 webhook `sender.sender_id.open_id` 验证）
3. webhook url_verification 握手 + AES 解密（Task 5，经隧道握手验证通过）

联调额外发现并修复 3 个真实 bug：
4. `exchange_oauth` authen 错误响应（code used）顶层无 `data` → KeyError 黑盒（改可读错误）
5. 前端 Login.tsx StrictMode 双调用导致 OAuth code 复用（useRef 守卫）
6. bot 主动 send_message 230101 → 改 reply API 路径

唯一未完全解决：contact 应用态 scope（通讯录同步报 400，非致命，部门可见性过滤 mock 已覆盖）。


