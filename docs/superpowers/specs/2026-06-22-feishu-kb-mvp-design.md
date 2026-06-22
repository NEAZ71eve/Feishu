# 企业级飞书联动知识库 MVP 设计文档

- 文档版本：V1.0
- 日期：2026-06-22
- 状态：设计待评审
- 关联 PRD：企业级飞书联动知识库产品需求文档 V1.0

## 1. 背景与范围

PRD 描述的是一个完整的企业级产品，包含六大核心模块、四端联动、三期迭代。作为单一工程任务无法整体交付，需分解为多个子项目，每个子项目走独立的「设计→计划→实现」周期。

本文档是**第一个子项目：一期 MVP** 的设计。MVP 目标是跑通一条可运行的核心闭环，验证飞书生态对接与知识沉淀检索的主链路。

### 1.1 MVP 范围（含）

| 维度 | MVP 决定 |
|---|---|
| 目标 | 可运行的一期核心闭环 |
| 飞书凭证 | 暂无，系统配置驱动，支持 mock 降级；用户后续申请真实凭证后切换即联调 |
| 技术栈 | Python FastAPI + React + PostgreSQL |
| AI 能力 | 不接（纯关键词检索，无 LLM / 向量库） |
| 权限 | 按部门过滤可见 |
| 部署 | docker-compose 单机 |

MVP 功能清单：
- 飞书 OAuth 免登
- 通讯录同步（部门 + 人员，含离职标记）
- 云文档自动入库（绑定文件夹，定时增量同步 + webhook 实时增量）
- 关键词全文检索（PostgreSQL zhparser + pg_trgm）
- 飞书机器人提问 → 返回文档卡片
- 按部门过滤可见性
- 管理操作（绑定入库文件夹、配置文档可见部门）——由超管在网页端简化页面完成

### 超管认定（MVP）

MVP 不做四级权限，仅区分「普通用户」与「超管」二态。超管通过配置认定：`.env` 中 `SUPER_ADMIN_FEISHU_USER_IDS=feishu_id1,feishu_id2`，登录后比对该列表授予管理页面入口。普通用户仅可见检索与机器人问答。

### 1.2 MVP 范围外（留二期及以后）

AI 加工流水线（摘要/打标/向量化）、向量语义检索、LLM RAG 问答、飞书审批联动、知识过期管控、版本回溯、归档删除、全量操作日志审计、数据可视化看板、运营推送（新人包/周报）、项目群知识归集、多维表 FAQ 同步、四级权限中的编辑/管理/超管区分、PC 管理后台完整版。

## 2. 可行性评估结论

- **飞书生态对接**：通讯录、云文档、机器人、OAuth 均有官方 API 支持，可行。
  - 限制：机器人无法监听普通群消息，MVP 收敛为「单聊 + 群内 @机器人」。
  - 限制：云文档内容解析对部分加密/受限文档有边界，抽取失败的文档标记 failed 跳过。
- **关键词检索**：PostgreSQL + zhparser 中文分词 + pg_trgm 模糊兜底，万级文档、≤1s 响应可行。
- **权限按部门过滤**：基于同步的通讯录组织架构，SQL 过滤即可，可行。
- **PRD 内部矛盾的处理**：
  - PRD 要求「版本管理/回溯对比」与「飞书文档历史 API 有限」冲突 → MVP 不做版本管理。
  - PRD SaaS「1-3 天上线」与实际开发量不符 → 本设计以「可运行 MVP」为目标，不承诺上线周期。
  - PRD「离职员工自动失效所有权限」与「归档永久可查」→ MVP 处理：离职用户 `active=false` 拒绝登录，其历史文档保留不删。
- **核心结论**：方案技术可行，作为 MVP 可落地；凭证待申请，故必须支持 mock 降级。

## 3. 架构总览

单 FastAPI 进程 + APScheduler 后台定时任务，4 个 docker 服务。

```
┌──────────────────────── 前端交互层 ────────────────────────┐
│  飞书机器人(回调入口)      飞书内嵌H5/网页(React)             │
└──────────┬───────────────────────┬──────────────────────────┘
           │ webhook/event          │ HTTP/REST
┌──────────▼───────────────────────▼──────────────────────────┐
│                业务核心层 (FastAPI 单进程)                     │
│  API: OAuth免登 / 检索API / 机器人回调 / 文档元信息 / 管理操作  │
│  APScheduler: 定时全量/增量同步 + webhook事件消费             │
└──────────┬───────────────────────────────┬──────────────────┘
           │                                │
┌──────────▼───────────┐        ┌──────────▼─────────────────┐
│  飞书接入层(适配器)    │        │      数据存储层              │
│  FeishuProvider接口   │        │  PostgreSQL(业务+全文检索)    │
│  ├ RealFeishuProvider │        │  文档正文存PG(MVP不接对象存储) │
│  └ MockProvider       │        │  向量库→二期(MVP不引入)       │
└───────────────────────┘        └────────────────────────────┘
```

### 关键设计决定

- **单进程**：API 与定时同步在同一 uvicorn 进程，APScheduler 跑后台任务。webhook 回调写 `sync_jobs` 记录后由同进程 scheduler 消费，API 永不阻塞。二期扩容时再拆 worker，无需重写。
- **FeishuProvider 适配器**：`FEISHU_MODE=mock|real` 切换实现。real 封装飞书官方 Python SDK；mock 返回固定测试数据，保证零凭证跑通全流程。
- **检索**：PostgreSQL `content_tsv`（zhparser tsvector）全文 + `pg_trgm` ILIKE 模糊兜底。二期换向量库时，检索接口预留，MVP 不实现向量。
- **三端收敛为两端**：MVP 只做飞书机器人 + React 网页（可飞书内嵌）。管理操作在网页端简化页面完成，不做独立 PC 后台。
- **对象存储**：MVP 不引入。文档抽取后的纯文本存 PostgreSQL `documents.content_text`（万级文档、单文档 MB 级可接受）；原文仍以飞书链接为准，知识库只存检索用纯文本。二期再迁对象存储。

### 目录结构（monorepo）

```
D:\s\Feishu\
  backend/
    app/{api,core,feishu,models,schemas,services,scheduler}/
    app/feishu/{base.py,real.py,mock.py}   # Provider 三件套
    tests/
    alembic/                                # 迁移
  frontend/
    src/{pages,components,api,hooks}/
  docker-compose.yml
  .env.example
  README.md
```

## 4. 模块拆分

| 模块 | 职责 | MVP 实现 |
|---|---|---|
| `feishu` | 飞书能力适配 | Provider 接口 + mock/real 两实现 |
| `auth` | OAuth 免登 + 会话 | 飞书 OAuth 换 user info，签发 JWT cookie |
| `sync` | 通讯录 + 文档同步 | 定时全量/增量 + webhook 触发增量 |
| `ingest` | 文档抽取入库 | 拉文档正文→纯文本→写 documents 表 |
| `search` | 关键词检索 | Postgres tsvector + pg_trgm，按部门过滤 |
| `bot` | 机器人回调 | 接收 @/消息→检索→回卡片 |
| `perm` | 部门级可见性 | 文档绑定可见部门，检索时按用户部门过滤 |

## 5. 数据模型（PostgreSQL）

6 张表：

```sql
-- 通讯录同步
departments(
  id PK, feishu_dept_id UNIQUE, name, parent_id, path, synced_at
)

users(
  id PK, feishu_user_id UNIQUE, name, dept_id FK->departments.id,
  active bool,          -- 离职=false，拒绝登录
  synced_at
)

-- 管理员绑定的入库文件夹
sync_folders(
  id PK, feishu_folder_token, name, enabled bool
)

-- 知识文档
documents(
  id PK,
  feishu_doc_token, feishu_doc_type,   -- docx/wiki/sheet...
  title, author_user_id FK->users.id,
  content_text text,                   -- 抽取的纯文本，仅用于检索
  content_tsv tsvector,                -- zhparser 自动维护
  feishu_url,
  owner_dept_id FK->departments.id,
  visible_dept_ids jsonb,              -- 可见部门列表，空数组=全员可见
  feishu_updated_at, synced_at, sync_status  -- pending/ok/failed
)

-- webhook/定时投递的同步任务
sync_jobs(
  id PK, type, payload jsonb, status,  -- pending/done/failed
  created_at, done_at
)
```

- `content_tsv` 用 `GENERATED ALWAYS AS (to_tsvector('chinese_zh', content_text))` 自动维护，检索走 `@@` 操作符。
- `visible_dept_ids` 为空数组表示全员可见；非空时检索 SQL 加 `user.dept_id = ANY(visible_dept_ids)`。
- 离职用户 `active=false`，登录即拒；其历史文档保留（owner 不删）。

## 6. 飞书对接细节

### 6.1 Provider 接口（`app/feishu/base.py`）

```python
class FeishuProvider(Protocol):
    def exchange_oauth(self, code) -> UserInfo           # OAuth免登
    def list_departments(self) -> list[Dept]             # 通讯录-部门
    def list_users(self, dept_id) -> list[User]          # 通讯录-人员(含离职标记)
    def list_folder_docs(self, folder_token) -> list[DocMeta]   # 列文件夹下文档
    def get_doc_content(self, doc_token, doc_type) -> str       # 抽取正文纯文本
    def send_message(self, user_id, card) -> None        # 机器人发卡片
    def verify_webhook(self, headers, body) -> dict      # 校验+解密事件回调
```

- **real 实现**：封装飞书官方 Python SDK，token 用 `tenant_access_token`（应用维度，读通讯录/文档无需用户授权）。
- **mock 实现**：返回内置测试数据（2 个部门、5 个用户、3 篇文档正文），webhook verify 返回固定事件——零凭证跑通全流程。

### 6.2 配置（`.env`）

```
FEISHU_MODE=mock              # mock | real
FEISHU_APP_ID=
FEISHU_APP_SECRET=
FEISHU_VERIFICATION_TOKEN=    # webhook 校验
FEISHU_ENCRYPT_KEY=           # webhook 解密，可为空
FEISHU_REDIRECT_URI=https://.../auth/callback
DATABASE_URL=postgresql://...
JWT_SECRET=
```

### 6.3 同步机制（单进程内 APScheduler）

- **通讯录**：每 1 小时全量拉取一次（MVP 不做增量，全量简单可靠）。
- **文档**：每 30 分钟扫描绑定的 `sync_folders`，比对 `feishu_updated_at` 做增量入库。
- **webhook**：飞书文档变更/通讯录变更事件到达 → 写一条 `sync_jobs` → 同进程立即消费。webhook 为实时通道，定时扫描为兜底（满足 PRD 双机制要求）。
- 无公网回调地址时（凭证申请中），webhook 不生效，仅靠定时扫描——MVP 可接受。

### 6.4 文档正文抽取

飞书云文档分 docx/wiki/sheet 等，`get_doc_content` 按 `doc_type` 分支调对应 API；sheet 抽成 CSV 文本。抽取失败的文档 `sync_status=failed`，不阻塞其他文档。

## 7. 部署（docker-compose）

4 个服务：

```yaml
services:
  postgres:    # 镜像内置 zhparser 扩展
  backend:     # FastAPI 单进程(uvicorn)，含 APScheduler
  frontend:    # nginx 静态托管 React build
  # 飞书机器人/webhook 回调直接打到 backend
```

- 本地开发：`docker-compose up` 即起。回调地址用 ngrok/cloudflared 暴露（README 给命令）。
- 首次启动：backend 跑迁移 + 触发一次全量同步（mock 模式立即有测试数据可看）。
- `.env.example` 提供全部配置项，`FEISHU_MODE=mock` 默认值，零凭证即可体验。

## 8. 错误处理与测试

### 8.1 错误处理

- **飞书 API 调用**：超时/限流重试 3 次（指数退避），仍失败记 `sync_jobs.status=failed` 并告警日志，不抛到上层中断同步。
- **webhook 校验失败**：返回 403，记录可疑请求。
- **OAuth 失败**：前端跳回登录页带错误提示。
- **文档抽取失败**：单文档标记 failed，跳过继续。

### 8.2 测试策略

- **Provider 层**：对 `FeishuProvider` 接口用 mock 实现写契约测试；real 实现用 VCR 录制飞书响应做回放（CI 不依赖真实凭证）。
- **业务层**：pytest + testcontainers(PG)，覆盖同步→入库→检索→权限过滤主链路。
- **前端**：Vitest 跑组件关键交互；E2E 暂不引入。
- **冒烟测试**：mock 模式下「登录→看到 3 篇测试文档→机器人提问→回卡片」一条端到端 happy path。

## 9. 演进路径（二期衔接点）

下列接口/结构在 MVP 即预留，二期扩展时无需推倒：

- `FeishuProvider` 接口可加 `create_approval` 等方法接入审批。
- `documents` 表可加 `embedding vector` 列接入向量检索，`search` 模块加语义分支。
- `content_text` 可迁出至对象存储，`documents` 仅留指针。
- 单进程可拆出独立 worker 进程消费 `sync_jobs`，引入 MQ。
- 权限可从「按部门过滤」扩展为四级 + 目录继承 + 涉密白名单。

## 10. 风险与对策

| 风险 | MVP 对策 |
|---|---|
| 飞书凭证未到位 | mock 模式降级，全流程可跑通；real 模式切换即联调 |
| webhook 无公网回调地址 | 定时扫描兜底，webhook 暂不生效可接受 |
| 中文全文分词 | zhparser 扩展 + pg_trgm 兜底 |
| 文档抽取失败 | 单文档 failed 标记，不阻塞批次 |
| 离职用户权限残留 | 通讯录同步置 active=false，登录即拒 |
