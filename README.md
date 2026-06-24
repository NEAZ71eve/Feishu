# 飞书知识库 MVP

飞书生态企业知识库一期 MVP：免登登录、通讯录同步、文档自动入库、关键词检索、机器人问答、按部门过滤可见。

## 快速开始（零凭证 mock 模式）

```bash
cp .env.example .env
docker-compose up --build
```

- 前端：http://localhost:5173 → 点「Mock 登录」
- 后端健康检查：http://localhost:8000/health
- mock 模式自带 2 部门 / 5 用户 / 3 文档测试数据，登录后即可检索。

## 接入真实飞书

1. 在飞书开放平台创建企业自建应用，开启网页授权、机器人、事件回调。
2. 获取 app_id / app_secret / verification_token / encrypt_key，填入 `.env`。
3. `FEISHU_MODE=real`，配置 `FEISHU_REDIRECT_URI` 为公网回调地址。
4. 重启 backend。

## 架构与设计

见 `docs/superpowers/specs/2026-06-22-feishu-kb-mvp-design.md`。

## 开发

```bash
cd backend && pip install -e ".[dev]" && pytest -v
cd frontend && npm install && npm run dev
```
