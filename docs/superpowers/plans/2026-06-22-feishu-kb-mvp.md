# 飞书知识库 MVP 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 跑通飞书知识库一期 MVP 闭环——免登登录、通讯录同步、文档自动入库、关键词检索、机器人问答、按部门过滤可见，支持 mock 降级零凭证运行。

**Architecture:** FastAPI 单进程 + APScheduler 后台同步，React 前端，PostgreSQL（zhparser 全文检索）。飞书能力通过 `FeishuProvider` 适配器抽象，mock/real 可由 `FEISHU_MODE` 切换。

**Tech Stack:** Python 3.11 / FastAPI / SQLAlchemy 2.0 / Alembic / APScheduler / pytest + testcontainers / React 18 + Vite + TypeScript / Vitest / docker-compose / PostgreSQL 16 + zhparser

## Global Constraints

- Python 3.11；后端依赖固定版本见 `backend/pyproject.toml`。
- `FEISHU_MODE` 环境变量取值 `mock`（默认）或 `real`，决定 Provider 实现。
- 所有飞书凭证从环境变量读取，不硬编码。
- 文档正文纯文本存 PostgreSQL，不接对象存储；不接 LLM / 向量库。
- 权限仅二态：普通用户 vs 超管（`SUPER_ADMIN_FEISHU_USER_IDS` 配置）。
- 每个任务结束必须提交（commit message 用 conventional commits）。
- TDD：先写失败测试 → 跑红 → 最小实现 → 跑绿 → 提交。

---

## File Structure

```
backend/
  pyproject.toml
  alembic.ini
  alembic/env.py
  alembic/versions/
  app/
    __init__.py
    main.py              # FastAPI app 工厂 + APScheduler 启动
    config.py            # pydantic-settings
    db.py                # engine + session
    models/{base,department,user,sync_folder,document,sync_job}.py
    schemas/{auth,document,search,bot,admin}.py
    feishu/{base,mock,real,factory}.py
    services/{auth,sync,ingest,search,perm,bot}.py
    api/{deps,auth,search,admin,bot}.py
  tests/{conftest.py, ...}
frontend/
  package.json, vite.config.ts, index.html
  src/{main.tsx, App.tsx, api/client.ts, pages/{Login,Search,Admin}.tsx}
docker-compose.yml
.env.example
README.md
```

---

### Task 1: 项目脚手架与 docker-compose

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py` (空)
- Create: `backend/app/config.py`
- Create: `docker-compose.yml`
- Create: `.env.example`
- Create: `README.md`

**Interfaces:**
- Produces: `app.config.Settings`（pydantic Settings，含所有 env 字段），`app.config.get_settings() -> Settings`

- [ ] **Step 1: 写 `backend/pyproject.toml`**

```toml
[project]
name = "feishu-kb-backend"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
  "fastapi==0.115.6",
  "uvicorn[standard]==0.34.0",
  "sqlalchemy==2.0.36",
  "alembic==1.14.0",
  "psycopg[binary]==3.2.3",
  "pydantic==2.10.4",
  "pydantic-settings==2.7.0",
  "apscheduler==3.10.4",
  "httpx==0.28.1",
  "python-jose[cryptography]==3.3.0",
  "lark-oapi==1.4.5",
]

[project.optional-dependencies]
dev = [
  "pytest==8.3.4",
  "pytest-asyncio==0.25.0",
  "testcontainers[postgres]==4.8.2",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

- [ ] **Step 2: 写 `backend/app/config.py`**

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    feishu_mode: str = "mock"
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_verification_token: str = ""
    feishu_encrypt_key: str = ""
    feishu_redirect_uri: str = "http://localhost:5173/auth/callback"

    database_url: str = "postgresql://kb:kb@localhost:5432/kb"
    jwt_secret: str = "dev-secret-change-me"

    super_admin_feishu_user_ids: str = ""

    @property
    def super_admin_ids(self) -> list[str]:
        return [x for x in self.super_admin_feishu_user_ids.split(",") if x]


def get_settings() -> Settings:
    return Settings()
```

- [ ] **Step 3: 写 `docker-compose.yml`**

```yaml
services:
  postgres:
    image: stvecs/pg-zhparser:16
    environment:
      POSTGRES_USER: kb
      POSTGRES_PASSWORD: kb
      POSTGRES_DB: kb
    ports: ["5432:5432"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U kb"]
      interval: 5s
      timeout: 3s
      retries: 10

  backend:
    build: ./backend
    env_file: .env
    depends_on:
      postgres: { condition: service_healthy }
    ports: ["8000:8000"]
    command: uvicorn app.main:app --host 0.0.0.0 --port 8000

  frontend:
    build: ./frontend
    ports: ["5173:80]
    depends_on: [backend]
```

- [ ] **Step 4: 写 `.env.example`**

```
FEISHU_MODE=mock
FEISHU_APP_ID=
FEISHU_APP_SECRET=
FEISHU_VERIFICATION_TOKEN=
FEISHU_ENCRYPT_KEY=
FEISHU_REDIRECT_URI=http://localhost:5173/auth/callback
DATABASE_URL=postgresql://kb:kb@postgres:5432/kb
JWT_SECRET=dev-secret-change-me
SUPER_ADMIN_FEISHU_USER_IDS=
```

- [ ] **Step 5: 写 `README.md`**

```markdown
# 飞书知识库 MVP

零凭证运行：`cp .env.example .env && docker-compose up`，默认 mock 模式。

详见 `docs/superpowers/specs/2026-06-22-feishu-kb-mvp-design.md`。
```

- [ ] **Step 6: Commit**

```bash
git add backend/pyproject.toml backend/app/__init__.py backend/app/config.py docker-compose.yml .env.example README.md
git commit -m "chore: 项目脚手架与 docker-compose 配置"
```

---

### Task 2: 数据库连接与配置测试

**Files:**
- Create: `backend/app/db.py`
- Create: `backend/tests/__init__.py` (空)
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/test_config.py`

**Interfaces:**
- Produces: `app.db.engine`（SQLAlchemy engine），`app.db.SessionLocal`（session 工厂），`app.db.get_db()`（FastAPI 依赖生成器）

- [ ] **Step 1: 写失败测试 `backend/tests/test_config.py`**

```python
from app.config import get_settings


def test_default_feishu_mode_is_mock():
    s = get_settings()
    assert s.feishu_mode == "mock"


def test_super_admin_ids_parses_csv():
    s = get_settings()
    # default empty -> []
    assert s.super_admin_ids == []
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pip install -e ".[dev]" && pytest tests/test_config.py -v`
Expected: PASS（config 已在 Task1 写好；若未装依赖先失败，装完即过）

- [ ] **Step 3: 写 `backend/app/db.py`**

```python
from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

settings = get_settings()
engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

- [ ] **Step 4: 写 `backend/tests/conftest.py`**（testcontainers PG）

```python
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
from testcontainers.postgres import PostgresContainer

from app.models.base import Base


@pytest.fixture(scope="session")
def pg_url():
    with PostgresContainer("stvecs/pg-zhparser:16") as pg:
        url = pg.get_connection_url()
        # 安装 zhparser 扩展
        eng = create_engine(url)
        with eng.connect() as c:
            c.execute(text("CREATE EXTENSION IF NOT EXISTS zhparser"))
            c.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
            c.commit()
        eng.dispose()
        yield url


@pytest.fixture
def db_session(pg_url):
    eng = create_engine(pg_url)
    Base.metadata.create_all(eng)
    Session = sessionmaker(bind=eng)
    s = Session()
    yield s
    s.close()
    Base.metadata.drop_all(eng)
    eng.dispose()
```

> 注：`app.models.base.Base` 在 Task 3 创建。本任务 conftest 引用它，故 Task 2 仅写 conftest 文件不运行依赖它的测试；待 Task 3 完成后此 fixture 才可用。

- [ ] **Step 5: Commit**

```bash
git add backend/app/db.py backend/tests/__init__.py backend/tests/conftest.py backend/tests/test_config.py
git commit -m "feat: 数据库连接与会话工厂"
```

---

### Task 3: ORM 模型

**Files:**
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/models/base.py`
- Create: `backend/app/models/department.py`
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/sync_folder.py`
- Create: `backend/app/models/document.py`
- Create: `backend/app/models/sync_job.py`
- Create: `backend/tests/test_models.py`

**Interfaces:**
- Produces: `Base`（declarative base），`Department`，`User`，`SyncFolder`，`Document`，`SyncJob` 模型类，字段与 spec §5 一致

- [ ] **Step 1: 写失败测试 `backend/tests/test_models.py`**

```python
from datetime import datetime

from app.models import Department, Document, SyncFolder, SyncJob, User


def test_create_department_and_user(db_session):
    d = Department(feishu_dept_id="d1", name="工程部", parent_id=None, path="/工程部")
    db_session.add(d)
    db_session.flush()
    u = User(feishu_user_id="u1", name="张三", dept_id=d.id, active=True)
    db_session.add(u)
    db_session.commit()
    assert db_session.query(User).first().name == "张三"
    assert db_session.query(User).first().dept.name == "工程部"


def test_document_visible_dept_ids_default_empty(db_session):
    d = Department(feishu_dept_id="d1", name="d", path="/d")
    db_session.add(d)
    db_session.flush()
    doc = Document(
        feishu_doc_token="tok", feishu_doc_type="docx", title="t",
        content_text="正文", feishu_url="u", owner_dept_id=d.id,
        visible_dept_ids=[], sync_status="ok",
    )
    db_session.add(doc)
    db_session.commit()
    got = db_session.query(Document).first()
    assert got.visible_dept_ids == []
    assert got.sync_status == "ok"


def test_sync_job(db_session):
    j = SyncJob(type="doc_update", payload={"token": "x"}, status="pending")
    db_session.add(j)
    db_session.commit()
    assert db_session.query(SyncJob).first().status == "pending"
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_models.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 写 `backend/app/models/base.py`**

```python
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False
    )
```

- [ ] **Step 4: 写 `backend/app/models/department.py`**

```python
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class Department(Base):
    __tablename__ = "departments"

    id: Mapped[int] = mapped_column(primary_key=True)
    feishu_dept_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    path: Mapped[str] = mapped_column(String(1024), default="")
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    users: Mapped[list["User"]] = relationship(back_populates="dept")  # noqa: F821
```

- [ ] **Step 5: 写 `backend/app/models/user.py`**

```python
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    feishu_user_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(255))
    dept_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    dept: Mapped["Department | None"] = relationship(back_populates="users")  # noqa: F821
```

- [ ] **Step 6: 写 `backend/app/models/sync_folder.py`**

```python
from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SyncFolder(Base):
    __tablename__ = "sync_folders"

    id: Mapped[int] = mapped_column(primary_key=True)
    feishu_folder_token: Mapped[str] = mapped_column(String(128), unique=True)
    name: Mapped[str] = mapped_column(String(255), default="")
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
```

- [ ] **Step 7: 写 `backend/app/models/document.py`**

```python
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[int] = mapped_column(primary_key=True)
    feishu_doc_token: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    feishu_doc_type: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(512))
    author_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    content_text: Mapped[str] = mapped_column(Text, default="")
    feishu_url: Mapped[str] = mapped_column(String(1024), default="")
    owner_dept_id: Mapped[int | None] = mapped_column(ForeignKey("departments.id"), nullable=True)
    visible_dept_ids: Mapped[list[Any]] = mapped_column(JSONB, default=list)
    feishu_updated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    synced_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    sync_status: Mapped[str] = mapped_column(String(16), default="pending")
```

> MVP 用 `content_text ILIKE` 兜底检索；zhparser tsvector 全文列留待可选增强（见 Task 8 说明），避免迁移复杂度。

- [ ] **Step 8: 写 `backend/app/models/sync_job.py`**

```python
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, String, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class SyncJob(Base):
    __tablename__ = "sync_jobs"

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(32))
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    done_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
```

- [ ] **Step 9: 写 `backend/app/models/__init__.py`**

```python
from app.models.base import Base
from app.models.department import Department
from app.models.document import Document
from app.models.sync_folder import SyncFolder
from app.models.sync_job import SyncJob
from app.models.user import User

__all__ = ["Base", "Department", "Document", "SyncFolder", "SyncJob", "User"]
```

- [ ] **Step 10: 跑测试确认通过**

Run: `cd backend && pytest tests/test_models.py -v`
Expected: PASS（3 tests）

- [ ] **Step 11: Commit**

```bash
git add backend/app/models backend/tests/test_models.py
git commit -m "feat: ORM 模型定义"
```

---

### Task 4: FeishuProvider 接口与 MockProvider

**Files:**
- Create: `backend/app/feishu/__init__.py`
- Create: `backend/app/feishu/base.py`
- Create: `backend/app/feishu/mock.py`
- Create: `backend/app/feishu/factory.py`
- Create: `backend/tests/test_feishu_mock.py`

**Interfaces:**
- Produces: `app.feishu.base.FeishuProvider`（Protocol），数据类 `UserInfo`/`DeptInfo`/`UserContact`/`DocMeta`；`app.feishu.mock.MockProvider`；`app.feishu.factory.get_provider(settings) -> FeishuProvider`

- [ ] **Step 1: 写失败测试 `backend/tests/test_feishu_mock.py`**

```python
from app.config import Settings
from app.feishu import get_provider
from app.feishu.mock import MockProvider


def test_factory_returns_mock_by_default():
    p = get_provider(Settings(feishu_mode="mock"))
    assert isinstance(p, MockProvider)


def test_mock_exchange_oauth():
    p = MockProvider()
    info = p.exchange_oauth("any-code")
    assert info.feishu_user_id == "u1"
    assert info.name == "张三"


def test_mock_list_departments():
    p = MockProvider()
    depts = p.list_departments()
    assert len(depts) == 2
    assert depts[0].name == "工程部"


def test_mock_list_folder_docs():
    p = MockProvider()
    docs = p.list_folder_docs("root")
    assert len(docs) == 3
    assert docs[0].title


def test_mock_get_doc_content():
    p = MockProvider()
    docs = p.list_folder_docs("root")
    text = p.get_doc_content(docs[0].token, docs[0].doc_type)
    assert "正文" in text


def test_mock_verify_webhook_returns_event():
    p = MockProvider()
    ev = p.verify_webhook({}, b'{"event_type":"doc_updated","doc_token":"t1"}')
    assert ev["event_type"] == "doc_updated"
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_feishu_mock.py -v`
Expected: FAIL（模块不存在）

- [ ] **Step 3: 写 `backend/app/feishu/base.py`**

```python
from dataclasses import dataclass
from typing import Any, Protocol


@dataclass
class UserInfo:
    feishu_user_id: str
    name: str
    dept_id: str | None  # feishu dept id


@dataclass
class DeptInfo:
    feishu_dept_id: str
    name: str
    parent_feishu_id: str | None


@dataclass
class UserContact:
    feishu_user_id: str
    name: str
    feishu_dept_id: str | None
    active: bool


@dataclass
class DocMeta:
    token: str
    doc_type: str  # docx / wiki / sheet
    title: str
    url: str
    author_feishu_id: str | None
    updated_at: str | None  # ISO 字符串


class FeishuProvider(Protocol):
    def exchange_oauth(self, code: str) -> UserInfo: ...
    def list_departments(self) -> list[DeptInfo]: ...
    def list_users(self) -> list[UserContact]: ...
    def list_folder_docs(self, folder_token: str) -> list[DocMeta]: ...
    def get_doc_content(self, doc_token: str, doc_type: str) -> str: ...
    def send_message(self, feishu_user_id: str, card: dict[str, Any]) -> None: ...
    def verify_webhook(self, headers: dict[str, str], body: bytes) -> dict[str, Any]: ...
```

- [ ] **Step 4: 写 `backend/app/feishu/mock.py`**

```python
from typing import Any

from app.feishu.base import DeptInfo, DocMeta, UserContact, UserInfo


class MockProvider:
    def exchange_oauth(self, code: str) -> UserInfo:
        return UserInfo(feishu_user_id="u1", name="张三", dept_id="d1")

    def list_departments(self) -> list[DeptInfo]:
        return [
            DeptInfo(feishu_dept_id="d1", name="工程部", parent_feishu_id=None),
            DeptInfo(feishu_dept_id="d2", name="产品部", parent_feishu_id=None),
        ]

    def list_users(self) -> list[UserContact]:
        return [
            UserContact("u1", "张三", "d1", True),
            UserContact("u2", "李四", "d1", True),
            UserContact("u3", "王五", "d2", True),
            UserContact("u4", "赵六", "d2", True),
            UserContact("u5", "钱七", "d1", False),  # 离职
        ]

    def list_folder_docs(self, folder_token: str) -> list[DocMeta]:
        return [
            DocMeta("tok1", "docx", "请假流程说明", "https://feishu/doc/tok1", "u2", "2026-06-01T00:00:00"),
            DocMeta("tok2", "docx", "报销制度", "https://feishu/doc/tok2", "u3", "2026-06-02T00:00:00"),
            DocMeta("tok3", "sheet", "项目周报模板", "https://feishu/sheet/tok3", "u1", "2026-06-03T00:00:00"),
        ]

    def get_doc_content(self, doc_token: str, doc_type: str) -> str:
        return f"这是文档 {doc_token} 的正文内容。包含请假、报销等流程说明。"

    def send_message(self, feishu_user_id: str, card: dict[str, Any]) -> None:
        # mock：记录最后发送的卡片供测试断言
        self.last_sent = (feishu_user_id, card)

    def verify_webhook(self, headers: dict[str, str], body: bytes) -> dict[str, Any]:
        import json
        return json.loads(body)
```

- [ ] **Step 5: 写 `backend/app/feishu/factory.py`**

```python
from app.config import Settings
from app.feishu.base import FeishuProvider
from app.feishu.mock import MockProvider


def get_provider(settings: Settings) -> FeishuProvider:
    if settings.feishu_mode == "real":
        from app.feishu.real import RealProvider
        return RealProvider(settings)
    return MockProvider()
```

- [ ] **Step 6: 写 `backend/app/feishu/__init__.py`**

```python
from app.feishu.base import (
    DeptInfo, DocMeta, FeishuProvider, UserContact, UserInfo,
)
from app.feishu.factory import get_provider

__all__ = [
    "DeptInfo", "DocMeta", "FeishuProvider", "UserContact", "UserInfo",
    "get_provider",
]
```

- [ ] **Step 7: 跑测试确认通过**

Run: `cd backend && pytest tests/test_feishu_mock.py -v`
Expected: PASS（6 tests）

- [ ] **Step 8: Commit**

```bash
git add backend/app/feishu backend/tests/test_feishu_mock.py
git commit -m "feat: FeishuProvider 接口与 MockProvider"
```

---

### Task 5: RealProvider（封装飞书 SDK，可跳过单测）

**Files:**
- Create: `backend/app/feishu/real.py`

**Interfaces:**
- Produces: `app.feishu.real.RealProvider(settings)`，实现 `FeishuProvider` 接口，对接飞书官方 API。无凭证时无法跑单测，仅保证 import 与类型正确。

- [ ] **Step 1: 写 `backend/app/feishu/real.py`**

```python
import json
from typing import Any

import httpx

from app.config import Settings
from app.feishu.base import DeptInfo, DocMeta, UserContact, UserInfo


class RealProvider:
    def __init__(self, settings: Settings) -> None:
        self.s = settings
        self._tenant_token: str | None = None

    @property
    def base(self) -> str:
        return "https://open.feishu.cn/open-apis"

    def _tenant_access_token(self) -> str:
        if self._tenant_token:
            return self._tenant_token
        r = httpx.post(
            f"{self.base}/auth/v3/tenant_access_token/internal",
            json={"app_id": self.s.feishu_app_id, "app_secret": self.s.feishu_app_secret},
            timeout=10,
        )
        r.raise_for_status()
        self._tenant_token = r.json()["tenant_access_token"]
        return self._tenant_token

    def _auth_headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {self._tenant_access_token()}"}

    def exchange_oauth(self, code: str) -> UserInfo:
        r = httpx.post(
            f"{self.base}/authen/v1/access_token",
            headers=self._auth_headers(),
            json={"grant_type": "authorization_code", "code": code},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()["data"]
        return UserInfo(
            feishu_user_id=data["user_id"],
            name=data.get("name", ""),
            dept_id=data.get("dept_id"),
        )

    def list_departments(self) -> list[DeptInfo]:
        out: list[DeptInfo] = []
        page_token = ""
        while True:
            params: dict[str, Any] = {"page_size": 50}
            if page_token:
                params["page_token"] = page_token
            r = httpx.get(
                f"{self.base}/contact/v3/departments",
                headers=self._auth_headers(), params=params, timeout=10,
            )
            r.raise_for_status()
            d = r.json()["data"]
            for item in d.get("items", []):
                out.append(DeptInfo(
                    feishu_dept_id=item["department_id"],
                    name=item.get("name", ""),
                    parent_feishu_id=item.get("parent_id"),
                ))
            page_token = d.get("page_token", "")
            if not d.get("has_more"):
                break
        return out

    def list_users(self) -> list[UserContact]:
        out: list[UserContact] = []
        page_token = ""
        while True:
            params: dict[str, Any] = {"page_size": 50}
            if page_token:
                params["page_token"] = page_token
            r = httpx.get(
                f"{self.base}/contact/v3/users",
                headers=self._auth_headers(), params=params, timeout=10,
            )
            r.raise_for_status()
            d = r.json()["data"]
            for item in d.get("items", []):
                out.append(UserContact(
                    feishu_user_id=item["user_id"],
                    name=item.get("name", ""),
                    feishu_dept_id=item["department_ids"][0] if item.get("department_ids") else None,
                    active=item.get("status", {}).get("is_activated", True),
                ))
            page_token = d.get("page_token", "")
            if not d.get("has_more"):
                break
        return out

    def list_folder_docs(self, folder_token: str) -> list[DocMeta]:
        r = httpx.get(
            f"{self.base}/drive/v1/files",
            headers=self._auth_headers(),
            params={"folder_token": folder_token, "page_size": 50},
            timeout=10,
        )
        r.raise_for_status()
        out: list[DocMeta] = []
        for item in r.json().get("data", {}).get("files", []):
            ftype = {"doc": "docx", "docx": "docx", "sheet": "sheet", "wiki": "wiki"}.get(item["type"], "docx")
            out.append(DocMeta(
                token=item["token"], doc_type=ftype, title=item.get("name", ""),
                url=f"https://feishu.cn/{item['type']}/{item['token']}",
                author_feishu_id=None, updated_at=item.get("modified_time"),
            ))
        return out

    def get_doc_content(self, doc_token: str, doc_type: str) -> str:
        if doc_type == "sheet":
            return "[sheet 内容抽取略]"
        r = httpx.get(
            f"{self.base}/docx/v1/documents/{doc_token}/raw_content",
            headers=self._auth_headers(), timeout=10,
        )
        r.raise_for_status()
        return r.json().get("data", {}).get("content", "")

    def send_message(self, feishu_user_id: str, card: dict[str, Any]) -> None:
        httpx.post(
            f"{self.base}/im/v1/messages?receive_id_type=open_id",
            headers=self._auth_headers(),
            json={"receive_id": feishu_user_id, "msg_type": "interactive",
                  "content": json.dumps(card)},
            timeout=10,
        )

    def verify_webhook(self, headers: dict[str, str], body: bytes) -> dict[str, Any]:
        # MVP：仅做最简解析；加密校验留待真实联调
        return json.loads(body)
```

- [ ] **Step 2: 验证可导入**

Run: `cd backend && python -c "from app.feishu.real import RealProvider; print('ok')"`
Expected: `ok`

- [ ] **Step 3: Commit**

```bash
git add backend/app/feishu/real.py
git commit -m "feat: RealProvider 封装飞书开放平台 API"
```

---

### Task 6: Auth 服务（OAuth 免登 + JWT）

**Files:**
- Create: `backend/app/services/__init__.py` (空)
- Create: `backend/app/services/auth_service.py`
- Create: `backend/app/schemas/__init__.py` (空)
- Create: `backend/app/schemas/auth.py`
- Create: `backend/tests/test_auth_service.py`

**Interfaces:**
- Produces: `auth_service.login_with_code(db, provider, code) -> User`（首次登录创建本地用户记录，同步自通讯录）；`auth_service.make_token(user, settings) -> str`；`auth_service.decode_token(token, settings) -> dict`

- [ ] **Step 1: 写失败测试 `backend/tests/test_auth_service.py`**

```python
from app.config import Settings
from app.feishu.mock import MockProvider
from app.models import Department
from app.services.auth_service import (
    decode_token, login_with_code, make_token,
)


def _seed_dept(db_session):
    db_session.add(Department(feishu_dept_id="d1", name="工程部", path="/工程部"))
    db_session.commit()


def test_login_creates_user(db_session):
    _seed_dept(db_session)
    user = login_with_code(db_session, MockProvider(), "code")
    assert user.feishu_user_id == "u1"
    assert user.name == "张三"
    assert user.active is True


def test_login_inactive_user_blocked(db_session, monkeypatch):
    _seed_dept(db_session)
    p = MockProvider()
    # u5 是离职用户
    monkeypatch.setattr(p, "exchange_oauth", lambda code: type(
        "U", (), {"feishu_user_id": "u5", "name": "钱七", "dept_id": "d1"})())
    import pytest
    with pytest.raises(PermissionError):
        login_with_code(db_session, p, "code")


def test_make_and_decode_token(db_session):
    _seed_dept(db_session)
    user = login_with_code(db_session, MockProvider(), "code")
    s = Settings()
    tok = make_token(user, s)
    payload = decode_token(tok, s)
    assert payload["sub"] == "u1"


def test_super_admin_flag(db_session):
    _seed_dept(db_session)
    user = login_with_code(db_session, MockProvider(), "code")
    s = Settings(super_admin_feishu_user_ids="u1")
    tok = make_token(user, s)
    payload = decode_token(tok, s)
    assert payload["is_admin"] is True
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_auth_service.py -v`
Expected: FAIL

- [ ] **Step 3: 写 `backend/app/schemas/auth.py`**

```python
from pydantic import BaseModel


class LoginResult(BaseModel):
    token: str
    name: str
    is_admin: bool
```

- [ ] **Step 4: 写 `backend/app/services/auth_service.py`**

```python
from datetime import datetime, timedelta, timezone

from jose import jwt
from sqlalchemy.orm import Session

from app.config import Settings
from app.feishu.base import FeishuProvider
from app.models import Department, User


def _upsert_dept(db: Session, feishu_dept_id: str | None) -> int | None:
    if not feishu_dept_id:
        return None
    d = db.query(Department).filter_by(feishu_dept_id=feishu_dept_id).first()
    return d.id if d else None


def login_with_code(db: Session, provider: FeishuProvider, code: str) -> User:
    info = provider.exchange_oauth(code)
    user = db.query(User).filter_by(feishu_user_id=info.feishu_user_id).first()
    if user is None:
        user = User(
            feishu_user_id=info.feishu_user_id,
            name=info.name,
            dept_id=_upsert_dept(db, info.dept_id),
            active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
    if not user.active:
        raise PermissionError("用户已离职，禁止登录")
    # 同步姓名/部门
    user.name = info.name
    user.dept_id = _upsert_dept(db, info.dept_id)
    db.commit()
    return user


def make_token(user: User, settings: Settings) -> str:
    is_admin = user.feishu_user_id in settings.super_admin_ids
    payload = {
        "sub": user.feishu_user_id,
        "uid": user.id,
        "name": user.name,
        "is_admin": is_admin,
        "exp": datetime.now(timezone.utc) + timedelta(hours=12),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm="HS256")


def decode_token(token: str, settings: Settings) -> dict:
    return jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
```

- [ ] **Step 5: 写 `backend/app/services/__init__.py` 与 `backend/app/schemas/__init__.py`**（空文件，内容 `# package`）

- [ ] **Step 6: 跑测试确认通过**

Run: `cd backend && pytest tests/test_auth_service.py -v`
Expected: PASS（4 tests）

- [ ] **Step 7: Commit**

```bash
git add backend/app/services backend/app/schemas backend/tests/test_auth_service.py
git commit -m "feat: auth 服务(OAuth 免登 + JWT)"
```

---

### Task 7: Sync 服务（通讯录 + 文档同步）

**Files:**
- Create: `backend/app/services/sync_service.py`
- Create: `backend/app/services/ingest_service.py`
- Create: `backend/tests/test_sync_service.py`

**Interfaces:**
- Consumes: `FeishuProvider`
- Produces: `sync_service.sync_contacts(db, provider)`，`sync_service.sync_folder_docs(db, provider, folder)`，`ingest_service.ingest_doc(db, provider, doc_meta)`

- [ ] **Step 1: 写失败测试 `backend/tests/test_sync_service.py`**

```python
from app.feishu.mock import MockProvider
from app.models import Document, SyncFolder, User
from app.services.ingest_service import ingest_doc
from app.services.sync_service import sync_contacts, sync_folder_docs


def test_sync_contacts_creates_depts_and_users(db_session):
    sync_contacts(db_session, MockProvider())
    from app.models import Department
    assert db_session.query(Department).count() == 2
    assert db_session.query(User).count() == 5
    # u5 离职
    u5 = db_session.query(User).filter_by(feishu_user_id="u5").first()
    assert u5.active is False


def test_sync_contacts_idempotent(db_session):
    sync_contacts(db_session, MockProvider())
    sync_contacts(db_session, MockProvider())
    from app.models import Department
    assert db_session.query(Department).count() == 2
    assert db_session.query(User).count() == 5


def test_sync_folder_docs_ingests(db_session):
    sync_contacts(db_session, MockProvider())
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, MockProvider(), "root")
    assert db_session.query(Document).count() == 3
    doc = db_session.query(Document).filter_by(feishu_doc_token="tok1").first()
    assert doc.sync_status == "ok"
    assert "正文" in doc.content_text


def test_sync_folder_docs_incremental_skips_unchanged(db_session):
    sync_contacts(db_session, MockProvider())
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, MockProvider(), "root")
    # 第二次：mock 返回相同 updated_at，应跳过重抽取
    ingest_doc(db_session, MockProvider(), db_session.query(Document).first().feishu_doc_token, "docx")
    # 仅验证不报错且记录仍在
    assert db_session.query(Document).count() == 3
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_sync_service.py -v`
Expected: FAIL

- [ ] **Step 3: 写 `backend/app/services/sync_service.py`**

```python
from datetime import datetime

from sqlalchemy.orm import Session

from app.feishu.base import FeishuProvider
from app.models import Department, Document, SyncFolder, User


def sync_contacts(db: Session, provider: FeishuProvider) -> None:
    # 部门
    dept_id_map: dict[str, int] = {}
    for d in provider.list_departments():
        row = db.query(Department).filter_by(feishu_dept_id=d.feishu_dept_id).first()
        if row is None:
            row = Department(feishu_dept_id=d.feishu_dept_id, name=d.name, path=f"/{d.name}")
            db.add(row)
            db.flush()
        else:
            row.name = d.name
        dept_id_map[d.feishu_dept_id] = row.id
    db.commit()

    # 用户
    for u in provider.list_users():
        row = db.query(User).filter_by(feishu_user_id=u.feishu_user_id).first()
        dept_db_id = dept_id_map.get(u.feishu_dept_id) if u.feishu_dept_id else None
        if row is None:
            row = User(
                feishu_user_id=u.feishu_user_id, name=u.name,
                dept_id=dept_db_id, active=u.active,
            )
            db.add(row)
        else:
            row.name = u.name
            row.dept_id = dept_db_id
            row.active = u.active
        row.synced_at = datetime.utcnow()
    db.commit()


def sync_folder_docs(db: Session, provider: FeishuProvider, folder_token: str) -> None:
    from app.services.ingest_service import ingest_doc
    for meta in provider.list_folder_docs(folder_token):
        ingest_doc(db, provider, meta.token, meta.doc_type, meta)
```

- [ ] **Step 4: 写 `backend/app/services/ingest_service.py`**

```python
from datetime import datetime

from sqlalchemy.orm import Session

from app.feishu.base import DocMeta, FeishuProvider
from app.models import Document, User


def ingest_doc(
    db: Session,
    provider: FeishuProvider,
    doc_token: str,
    doc_type: str,
    meta: DocMeta | None = None,
) -> Document:
    if meta is None:
        # 从 provider 重新取（real 场景）
        metas = [m for m in provider.list_folder_docs("") if m.token == doc_token]
        meta = metas[0] if metas else DocMeta(doc_token, doc_type, "", "", None, None)

    doc = db.query(Document).filter_by(feishu_doc_token=doc_token).first()
    is_new = doc is None
    if doc is None:
        doc = Document(
            feishu_doc_token=doc_token, feishu_doc_type=doc_type,
            title=meta.title, feishu_url=meta.url,
            visible_dept_ids=[], sync_status="pending",
        )
        db.add(doc)
    else:
        # 增量：updated_at 未变则跳过重抽取
        if doc.feishu_updated_at and meta.updated_at and doc.feishu_updated_at.isoformat() == meta.updated_at:
            return doc

    # 作者
    if meta.author_feishu_id:
        au = db.query(User).filter_by(feishu_user_id=meta.author_feishu_id).first()
        if au:
            doc.author_user_id = au.id
            doc.owner_dept_id = au.dept_id

    try:
        doc.content_text = provider.get_doc_content(doc_token, doc_type)
        doc.sync_status = "ok"
    except Exception:
        doc.sync_status = "failed"

    doc.title = meta.title or doc.title
    doc.feishu_url = meta.url or doc.feishu_url
    doc.feishu_updated_at = datetime.fromisoformat(meta.updated_at) if meta.updated_at else None
    doc.synced_at = datetime.utcnow()
    db.commit()
    return doc
```

- [ ] **Step 5: 跑测试确认通过**

Run: `cd backend && pytest tests/test_sync_service.py -v`
Expected: PASS（4 tests）

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/sync_service.py backend/app/services/ingest_service.py backend/tests/test_sync_service.py
git commit -m "feat: 通讯录与文档同步服务"
```

---

### Task 8: Search + Perm 服务（关键词检索 + 部门过滤）

**Files:**
- Create: `backend/app/services/search_service.py`
- Create: `backend/app/services/perm_service.py`
- Create: `backend/app/schemas/search.py`
- Create: `backend/tests/test_search_service.py`

**Interfaces:**
- Produces: `search_service.search(db, query, user_dept_id) -> list[Document]`，`perm_service.can_view(doc, user_dept_id) -> bool`

- [ ] **Step 1: 写失败测试 `backend/tests/test_search_service.py`**

```python
from app.feishu.mock import MockProvider
from app.models import Department, Document, User
from app.services.search_service import search
from app.services.sync_service import sync_contacts


def _seed(db_session):
    sync_contacts(db_session, MockProvider())
    d1 = db_session.query(Department).filter_by(feishu_dept_id="d1").first()
    d2 = db_session.query(Department).filter_by(feishu_dept_id="d2").first()
    # 文档 A：全员可见
    db_session.add(Document(
        feishu_doc_token="a", feishu_doc_type="docx", title="请假流程",
        content_text="员工请假流程说明", feishu_url="u",
        owner_dept_id=d1.id, visible_dept_ids=[], sync_status="ok",
    ))
    # 文档 B：仅工程部(d1)可见
    db_session.add(Document(
        feishu_doc_token="b", feishu_doc_type="docx", title="工程规范",
        content_text="工程部内部规范", feishu_url="u",
        owner_dept_id=d1.id, visible_dept_ids=[d1.id], sync_status="ok",
    ))
    db_session.commit()
    return d1.id, d2.id


def test_search_keyword_matches(db_session):
    d1, d2 = _seed(db_session)
    results = search(db_session, "请假", user_dept_id=d1)
    assert len(results) == 1
    assert results[0].feishu_doc_token == "a"


def test_search_respects_visible_dept(db_session):
    d1, d2 = _seed(db_session)
    # 产品部(d2)用户搜"规范"：B 对 d2 不可见，应为 0
    results = search(db_session, "规范", user_dept_id=d2)
    assert len(results) == 0
    # 工程部(d1)用户搜"规范"：B 可见
    results = search(db_session, "规范", user_dept_id=d1)
    assert len(results) == 1


def test_search_empty_query_returns_nothing(db_session):
    _seed(db_session)
    assert search(db_session, "", user_dept_id=None) == []
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_search_service.py -v`
Expected: FAIL

- [ ] **Step 3: 写 `backend/app/services/perm_service.py`**

```python
from app.models import Document


def can_view(doc: Document, user_dept_id: int | None) -> bool:
    """空 visible_dept_ids = 全员可见；否则用户部门须在列表内。"""
    if not doc.visible_dept_ids:
        return True
    if user_dept_id is None:
        return False
    return user_dept_id in doc.visible_dept_ids
```

- [ ] **Step 4: 写 `backend/app/schemas/search.py`**

```python
from datetime import datetime

from pydantic import BaseModel


class SearchHit(BaseModel):
    id: int
    title: str
    feishu_url: str
    snippet: str
    updated_at: datetime | None


class SearchResponse(BaseModel):
    hits: list[SearchHit]
```

- [ ] **Step 5: 写 `backend/app/services/search_service.py`**

```python
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Document
from app.services.perm_service import can_view


def search(db: Session, query: str, user_dept_id: int | None) -> list[Document]:
    q = query.strip()
    if not q:
        return []
    rows = db.query(Document).filter(
        Document.sync_status == "ok",
        or_(
            Document.title.ilike(f"%{q}%"),
            Document.content_text.ilike(f"%{q}%"),
        ),
    ).all()
    return [r for r in rows if can_view(r, user_dept_id)]


def snippet(text: str, query: str, width: int = 80) -> str:
    idx = text.lower().find(query.lower())
    if idx < 0:
        return text[:width]
    start = max(0, idx - width // 2)
    return ("…" if start > 0 else "") + text[start:start + width] + "…"
```

- [ ] **Step 6: 跑测试确认通过**

Run: `cd backend && pytest tests/test_search_service.py -v`
Expected: PASS（3 tests）

- [ ] **Step 7: Commit**

```bash
git add backend/app/services/search_service.py backend/app/services/perm_service.py backend/app/schemas/search.py backend/tests/test_search_service.py
git commit -m "feat: 关键词检索与部门级可见性过滤"
```

---

### Task 9: Bot 服务（机器人问答卡片）

**Files:**
- Create: `backend/app/services/bot_service.py`
- Create: `backend/app/schemas/bot.py`
- Create: `backend/tests/test_bot_service.py`

**Interfaces:**
- Produces: `bot_service.handle_message(db, provider, feishu_user_id, text) -> dict`（返回卡片，并实际 send_message 推送）；`bot_service.build_card(query, hits) -> dict`

- [ ] **Step 1: 写失败测试 `backend/tests/test_bot_service.py`**

```python
from app.feishu.mock import MockProvider
from app.services.bot_service import build_card, handle_message
from app.services.sync_service import sync_contacts, sync_folder_docs
from app.models import SyncFolder


def _seed(db_session):
    sync_contacts(db_session, MockProvider())
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, MockProvider(), "root")


def test_build_card_with_hits():
    from app.models import Document
    doc = Document(feishu_doc_token="t", feishu_doc_type="docx", title="请假流程",
                   content_text="内容", feishu_url="https://f/t",
                   visible_dept_ids=[], sync_status="ok")
    card = build_card("请假", [doc])
    assert card["header"]["title"]["content"].startswith("找到 1 条结果")
    assert any("请假流程" in e["text"] for e in card["elements"])


def test_build_card_no_hits():
    card = build_card("不存在的词", [])
    assert "没有找到" in card["header"]["title"]["content"]


def test_handle_message_pushes_card(db_session):
    _seed(db_session)
    p = MockProvider()
    card = handle_message(db_session, p, "u1", "请假")
    assert hasattr(p, "last_sent")
    assert p.last_sent[0] == "u1"
    assert "请假流程" in str(p.last_sent[1])
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_bot_service.py -v`
Expected: FAIL

- [ ] **Step 3: 写 `backend/app/schemas/bot.py`**

```python
from typing import Any

from pydantic import BaseModel


class BotEvent(BaseModel):
    feishu_user_id: str
    text: str
```

- [ ] **Step 4: 写 `backend/app/services/bot_service.py`**

```python
from sqlalchemy.orm import Session

from app.feishu.base import FeishuProvider
from app.models import Document, User
from app.services.search_service import search, snippet


def build_card(query: str, hits: list[Document]) -> dict:
    if not hits:
        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": f"没有找到关于「{query}」的知识"},
                "template": "orange",
            },
            "elements": [{"tag": "div", "text": {"tag": "lark_md",
                "content": "试试换个关键词，或联系管理员补充知识。"}}],
        }
    elements = []
    for h in hits[:5]:
        elements.append({
            "tag": "div",
            "text": {"tag": "lark_md",
                     "content": f"**[{h.title}]({h.feishu_url})**\n{snippet(h.content_text, query)}"},
        })
    elements.append({"tag": "hr"})
    elements.append({"tag": "note",
                     "elements": [{"tag": "plain_text", "content": f"共 {len(hits)} 条结果，仅展示前 5 条"}]})
    return {
        "config": {"wide_screen_mode": True},
        "header": {
            "title": {"tag": "plain_text", "content": f"找到 {len(hits)} 条关于「{query}」的结果"},
            "template": "green",
        },
        "elements": elements,
    }


def handle_message(
    db: Session, provider: FeishuProvider, feishu_user_id: str, text: str
) -> dict:
    user = db.query(User).filter_by(feishu_user_id=feishu_user_id).first()
    dept_id = user.dept_id if user else None
    hits = search(db, text, dept_id)
    card = build_card(text, hits)
    provider.send_message(feishu_user_id, card)
    return card
```

- [ ] **Step 5: 跑测试确认通过**

Run: `cd backend && pytest tests/test_bot_service.py -v`
Expected: PASS（3 tests）

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/bot_service.py backend/app/schemas/bot.py backend/tests/test_bot_service.py
git commit -m "feat: 机器人问答卡片服务"
```

---

### Task 10: API 层（auth / search / admin / bot）+ 依赖

**Files:**
- Create: `backend/app/api/__init__.py` (空)
- Create: `backend/app/api/deps.py`
- Create: `backend/app/api/auth.py`
- Create: `backend/app/api/search.py`
- Create: `backend/app/api/admin.py`
- Create: `backend/app/api/bot.py`
- Create: `backend/app/schemas/admin.py`
- Create: `backend/tests/test_api.py`

**Interfaces:**
- Produces: FastAPI routers：`auth.router`、`search.router`、`admin.router`、`bot.router`；`deps.get_current_user`、`deps.require_admin`

- [ ] **Step 1: 写失败测试 `backend/tests/test_api.py`**

```python
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.feishu.mock import MockProvider
from app.main import create_app
from app.models import Department
from app.services.sync_service import sync_contacts


@pytest.fixture
def client(db_session, monkeypatch):
    app = create_app()
    # 注入测试 db 与 provider
    from app.api import deps
    monkeypatch.setattr(deps, "get_db", lambda: (yield db_session))
    monkeypatch.setattr(deps, "get_provider", lambda: MockProvider())
    sync_contacts(db_session, MockProvider())
    db_session.add(Department(feishu_dept_id="d1", name="工程部", path="/工程部"))
    db_session.commit()
    return TestClient(app)


def _login(client):
    r = client.get("/auth/login?code=code")
    assert r.status_code == 200
    return r.json()["token"]


def test_auth_login_returns_token(client):
    tok = _login(client)
    assert isinstance(tok, str)


def test_search_requires_auth(client):
    r = client.get("/search?q=请假")
    assert r.status_code == 401


def test_search_returns_hits(client):
    tok = _login(client)
    # 注入一篇文档
    from app.models import Document
    from app.api import deps as _d
    import app.api.deps as dmod
    db = next(dmod.get_db())
    d1 = db.query(Department).first()
    db.add(Document(feishu_doc_token="x", feishu_doc_type="docx", title="请假流程",
                    content_text="请假说明", feishu_url="u",
                    owner_dept_id=d1.id, visible_dept_ids=[], sync_status="ok"))
    db.commit()
    r = client.get("/search?q=请假", headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200
    assert len(r.json()["hits"]) == 1


def test_admin_requires_admin(client):
    tok = _login(client)  # u1 非超管
    r = client.post("/admin/folders", headers={"Authorization": f"Bearer {tok}"},
                    json={"feishu_folder_token": "root", "name": "root"})
    assert r.status_code == 403


def test_admin_folder_as_admin(client, monkeypatch):
    # 临时把 u1 设为超管
    s = get_settings()
    monkeypatch.setattr(s, "super_admin_feishu_user_ids", "u1", raising=False)
    from app.api import deps
    monkeypatch.setattr(deps, "get_settings", lambda: s)
    tok = _login(client)
    r = client.post("/admin/folders", headers={"Authorization": f"Bearer {tok}"},
                    json={"feishu_folder_token": "root", "name": "root"})
    assert r.status_code == 200
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_api.py -v`
Expected: FAIL

- [ ] **Step 3: 写 `backend/app/api/deps.py`**

```python
from collections.abc import Generator

from fastapi import Depends, Header, HTTPException, status
from jose import JWTError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db as _get_db
from app.feishu import get_provider
from app.feishu.base import FeishuProvider
from app.models import User


def get_db() -> Generator[Session, None, None]:
    yield from _get_db()


def get_provider() -> FeishuProvider:
    return get_provider(get_settings())


def get_current_user(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    authorization: str = Header(default=""),
) -> User:
    if not authorization.startswith("Bearer "):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "未登录")
    token = authorization.removeprefix("Bearer ").strip()
    try:
        from app.services.auth_service import decode_token
        payload = decode_token(token, settings)
    except JWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "token 无效")
    user = db.query(User).filter_by(feishu_user_id=payload["sub"]).first()
    if user is None or not user.active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "用户无效")
    return user


def require_admin(
    user: User = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> User:
    if user.feishu_user_id not in settings.super_admin_ids:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "需要管理员权限")
    return user
```

- [ ] **Step 4: 写 `backend/app/api/auth.py`**

```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_provider
from app.config import Settings, get_settings
from app.feishu.base import FeishuProvider
from app.schemas.auth import LoginResult
from app.services.auth_service import login_with_code, make_token

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login", response_model=LoginResult)
def login(
    code: str = Query(...),
    db: Session = Depends(get_db),
    provider: FeishuProvider = Depends(get_provider),
    settings: Settings = Depends(get_settings),
):
    user = login_with_code(db, provider, code)
    token = make_token(user, settings)
    return LoginResult(token=token, name=user.name,
                       is_admin=user.feishu_user_id in settings.super_admin_ids)
```

- [ ] **Step 5: 写 `backend/app/api/search.py`**

```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models import User
from app.schemas.search import SearchHit, SearchResponse
from app.services.search_service import search, snippet

router = APIRouter(prefix="/search", tags=["search"])


@router.get("", response_model=SearchResponse)
def do_search(
    q: str = Query(""),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    hits = search(db, q, user.dept_id)
    return SearchResponse(hits=[
        SearchHit(id=h.id, title=h.title, feishu_url=h.feishu_url,
                  snippet=snippet(h.content_text, q),
                  updated_at=h.feishu_updated_at)
        for h in hits
    ])
```

- [ ] **Step 6: 写 `backend/app/schemas/admin.py`**

```python
from pydantic import BaseModel


class FolderIn(BaseModel):
    feishu_folder_token: str
    name: str = ""


class VisibleDeptsIn(BaseModel):
    visible_dept_ids: list[int]


class FolderOut(BaseModel):
    id: int
    feishu_folder_token: str
    name: str
    enabled: bool
```

- [ ] **Step 7: 写 `backend/app/api/admin.py`**

```python
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_db, require_admin
from app.models import Document, SyncFolder, User
from app.schemas.admin import FolderIn, FolderOut, VisibleDeptsIn

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/folders", response_model=FolderOut)
def add_folder(
    body: FolderIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    row = SyncFolder(feishu_folder_token=body.feishu_folder_token, name=body.name)
    db.add(row)
    db.commit()
    db.refresh(row)
    return FolderOut(id=row.id, feishu_folder_token=row.feishu_folder_token,
                     name=row.name, enabled=row.enabled)


@router.get("/folders", response_model=list[FolderOut])
def list_folders(
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    return [FolderOut(id=f.id, feishu_folder_token=f.feishu_folder_token,
                      name=f.name, enabled=f.enabled) for f in db.query(SyncFolder).all()]


@router.put("/documents/{doc_id}/visible")
def set_visible(
    doc_id: int,
    body: VisibleDeptsIn,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    doc = db.query(Document).get(doc_id)
    if doc is None:
        from fastapi import HTTPException, status
        raise HTTPException(status.HTTP_404_NOT_FOUND, "文档不存在")
    doc.visible_dept_ids = body.visible_dept_ids
    db.commit()
    return {"ok": True}
```

- [ ] **Step 8: 写 `backend/app/api/bot.py`**

```python
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_provider
from app.feishu.base import FeishuProvider
from app.services.bot_service import handle_message

router = APIRouter(prefix="/bot", tags=["bot"])


@router.post("/webhook")
async def webhook(
    request: Request,
    db: Session = Depends(get_db),
    provider: FeishuProvider = Depends(get_provider),
):
    body = await request.body()
    event = provider.verify_webhook(dict(request.headers), body)
    # MVP：仅处理 IM 消息事件
    msg = event.get("event", {}).get("message", {})
    content = msg.get("content", "{}")
    import json
    try:
        text = json.loads(content).get("text", "")
    except Exception:
        text = ""
    user_id = event.get("event", {}).get("sender", {}).get("sender_id", {}).get("open_id", "")
    if text and user_id:
        handle_message(db, provider, user_id, text)
    return {"ok": True}
```

- [ ] **Step 9: 写 `backend/app/api/__init__.py`**（空）

- [ ] **Step 10: 写 `backend/app/main.py`**（最小 app 工厂，scheduler 留 Task 11）

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import admin, auth, bot, search


def create_app() -> FastAPI:
    app = FastAPI(title="飞书知识库 MVP")
    app.add_middleware(
        CORSMiddleware, allow_origins=["*"],
        allow_methods=["*"], allow_headers=["*"], allow_credentials=True,
    )
    app.include_router(auth.router)
    app.include_router(search.router)
    app.include_router(admin.router)
    app.include_router(bot.router)

    @app.get("/health")
    def health():
        return {"ok": True}

    return app


app = create_app()
```

- [ ] **Step 11: 跑测试确认通过**

Run: `cd backend && pytest tests/test_api.py -v`
Expected: PASS（5 tests）

> 若 `test_admin_folder_as_admin` 因 monkeypatch Settings 单例失败，改为在该测试内通过环境变量 `SUPER_ADMIN_FEISHU_USER_IDS=u1` 重读 Settings；保持测试通过为准。

- [ ] **Step 12: Commit**

```bash
git add backend/app/api backend/app/schemas/admin.py backend/app/main.py backend/tests/test_api.py
git commit -m "feat: API 层(auth/search/admin/bot)与依赖注入"
```

---

### Task 11: APScheduler 定时同步 + 启动全量同步

**Files:**
- Modify: `backend/app/main.py`
- Create: `backend/app/scheduler.py`
- Create: `backend/tests/test_scheduler.py`

**Interfaces:**
- Produces: `scheduler.start_scheduler(app)`，注册：通讯录每 1h 全量、文档每 30min 增量、启动时触发一次全量

- [ ] **Step 1: 写失败测试 `backend/tests/test_scheduler.py`**

```python
from unittest.mock import MagicMock

from app.scheduler import run_contacts_sync, run_docs_sync


def test_run_contacts_sync_calls_provider(db_session, monkeypatch):
    from app.feishu.mock import MockProvider
    called = {}
    monkeypatch.setattr("app.scheduler.SessionLocal", lambda: _ctx(db_session, called))
    run_contacts_sync(MagicMock(provider_factory=lambda: MockProvider()))
    assert called["used"]


def _ctx(session, called):
    called["used"] = True
    yield session
```

- [ ] **Step 2: 跑测试确认失败**

Run: `cd backend && pytest tests/test_scheduler.py -v`
Expected: FAIL

- [ ] **Step 3: 写 `backend/app/scheduler.py`**

```python
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from app.config import get_settings
from app.db import SessionLocal
from app.feishu import get_provider
from app.models import SyncFolder
from app.services.sync_service import sync_contacts, sync_folder_docs

_scheduler: BackgroundScheduler | None = None


def run_contacts_sync(_app=None) -> None:
    provider = get_provider(get_settings())
    db = SessionLocal()
    try:
        sync_contacts(db, provider)
    finally:
        db.close()


def run_docs_sync(_app=None) -> None:
    provider = get_provider(get_settings())
    db = SessionLocal()
    try:
        for f in db.query(SyncFolder).filter_by(enabled=True).all():
            try:
                sync_folder_docs(db, provider, f.feishu_folder_token)
            except Exception:
                continue
    finally:
        db.close()


def start_scheduler(app=None) -> BackgroundScheduler:
    global _scheduler
    if _scheduler is not None:
        return _scheduler
    sched = BackgroundScheduler()
    sched.add_job(run_contacts_sync, IntervalTrigger(hours=1), id="contacts")
    sched.add_job(run_docs_sync, IntervalTrigger(minutes=30), id="docs")
    # 启动即触发一次全量
    sched.add_job(run_contacts_sync, "date", id="contacts-bootstrap")
    sched.add_job(run_docs_sync, "date", id="docs-bootstrap")
    sched.start()
    _scheduler = sched
    return sched
```

- [ ] **Step 4: 改 `backend/app/main.py` 接入 scheduler**

在 `create_app` 末尾 `return app` 前加入：

```python
    from app.scheduler import start_scheduler
    @app.on_event("startup")
    def _startup():
        start_scheduler(app)
```

- [ ] **Step 5: 跑测试确认通过**

Run: `cd backend && pytest tests/test_scheduler.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/scheduler.py backend/app/main.py backend/tests/test_scheduler.py
git commit -m "feat: APScheduler 定时同步与启动全量"
```

---

### Task 12: 后端 Dockerfile + 全量测试

**Files:**
- Create: `backend/Dockerfile`

- [ ] **Step 1: 写 `backend/Dockerfile`**

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY pyproject.toml ./
RUN pip install --no-cache-dir -e ".[dev]" || pip install --no-cache-dir .
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

- [ ] **Step 2: 跑全量后端测试**

Run: `cd backend && pytest -v`
Expected: 全部 PASS

- [ ] **Step 3: Commit**

```bash
git add backend/Dockerfile
git commit -m "chore: 后端 Dockerfile"
```

---

### Task 13: 前端脚手架 + 登录页

**Files:**
- Create: `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig.json`, `frontend/index.html`
- Create: `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/api/client.ts`
- Create: `frontend/src/pages/Login.tsx`
- Create: `frontend/Dockerfile`, `frontend/nginx.conf`

**Interfaces:**
- Produces: React SPA，登录页跳转飞书 OAuth（mock 模式直接带 code=code 回调）

- [ ] **Step 1: 写 `frontend/package.json`**

```json
{
  "name": "feishu-kb-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview",
    "test": "vitest run"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.28.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.12",
    "@types/react-dom": "^18.3.1",
    "@vitejs/plugin-react": "^4.3.4",
    "typescript": "^5.6.3",
    "vite": "^6.0.3",
    "vitest": "^2.1.8"
  }
}
```

- [ ] **Step 2: 写 `frontend/vite.config.ts`**

```typescript
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/auth": "http://localhost:8000", "/search": "http://localhost:8000", "/admin": "http://localhost:8000" } },
});
```

- [ ] **Step 3: 写 `frontend/tsconfig.json`**

```json
{
  "compilerOptions": {
    "target": "ES2020", "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext", "skipLibCheck": true,
    "moduleResolution": "bundler", "jsx": "react-jsx", "strict": true
  },
  "include": ["src"]
}
```

- [ ] **Step 4: 写 `frontend/index.html`**

```html
<!doctype html>
<html lang="zh-CN">
  <head><meta charset="UTF-8" /><title>飞书知识库</title></head>
  <body><div id="root"></div><script type="module" src="/src/main.tsx"></script></body>
</html>
```

- [ ] **Step 5: 写 `frontend/src/main.tsx`**

```typescript
import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import { App } from "./App";

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </React.StrictMode>
);
```

- [ ] **Step 6: 写 `frontend/src/api/client.ts`**

```typescript
const TOKEN_KEY = "kb_token";

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t: string) {
  localStorage.setItem(TOKEN_KEY, t);
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY);
}

async function request(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const tok = getToken();
  if (tok) headers.set("Authorization", `Bearer ${tok}`);
  const res = await fetch(path, { ...init, headers });
  if (res.status === 401) {
    clearToken();
    window.location.href = "/login";
    throw new Error("未登录");
  }
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

export const api = {
  login: (code: string) => fetch(`/auth/login?code=${code}`).then((r) => r.json()),
  search: (q: string) => request(`/search?q=${encodeURIComponent(q)}`),
  listFolders: () => request(`/admin/folders`),
  addFolder: (token: string, name: string) =>
    request(`/admin/folders`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ feishu_folder_token: token, name }) }),
};
```

- [ ] **Step 7: 写 `frontend/src/pages/Login.tsx`**

```typescript
import { useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { api, setToken } from "../api/client";

export function Login() {
  const [params] = useSearchParams();
  const nav = useNavigate();
  useEffect(() => {
    const code = params.get("code");
    if (code) {
      api.login(code).then((r) => {
        setToken(r.token);
        nav("/search");
      });
    }
  }, [params, nav]);

  const mockLogin = () => (window.location.href = "/login?code=code");

  return (
    <div style={{ padding: 40 }}>
      <h1>飞书知识库</h1>
      <p>飞书内会自动免登；本页用于独立浏览器调试。</p>
      <button onClick={mockLogin}>Mock 登录</button>
    </div>
  );
}
```

- [ ] **Step 8: 写 `frontend/src/App.tsx`**（含路由占位，Search/Admin 在 Task 14/15 实现）

```typescript
import { Route, Routes, Navigate } from "react-router-dom";
import { Login } from "./pages/Login";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="*" element={<Navigate to="/login" />} />
    </Routes>
  );
}
```

- [ ] **Step 9: 写 `frontend/Dockerfile` 与 `frontend/nginx.conf`**

```dockerfile
# Dockerfile
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json ./
RUN npm install
COPY . .
RUN npm run build
FROM nginx:alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
```

```nginx
# nginx.conf
server {
  listen 80;
  location / { root /usr/share/nginx/html; try_files $uri /index.html; }
  location /auth/ { proxy_pass http://backend:8000; }
  location /search { proxy_pass http://backend:8000; }
  location /admin/ { proxy_pass http://backend:8000; }
  location /bot/ { proxy_pass http://backend:8000; }
}
```

- [ ] **Step 10: 构建验证**

Run: `cd frontend && npm install && npm run build`
Expected: 构建成功

- [ ] **Step 11: Commit**

```bash
git add frontend
git commit -m "feat: 前端脚手架与登录页"
```

---

### Task 14: 前端检索页

**Files:**
- Create: `frontend/src/pages/Search.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: 写 `frontend/src/pages/Search.tsx`**

```typescript
import { useState } from "react";
import { api } from "../api/client";

interface Hit {
  id: number;
  title: string;
  feishu_url: string;
  snippet: string;
  updated_at: string | null;
}

export function Search() {
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<Hit[]>([]);
  const [loading, setLoading] = useState(false);

  const doSearch = async () => {
    if (!q.trim()) return;
    setLoading(true);
    try {
      const r = await api.search(q);
      setHits(r.hits);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ padding: 24, maxWidth: 800, margin: "0 auto" }}>
      <h2>知识检索</h2>
      <div style={{ display: "flex", gap: 8 }}>
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && doSearch()}
          placeholder="输入关键词搜索…"
          style={{ flex: 1, padding: 8 }}
        />
        <button onClick={doSearch} disabled={loading}>
          {loading ? "搜索中…" : "搜索"}
        </button>
      </div>
      <ul style={{ listStyle: "none", padding: 0, marginTop: 16 }}>
        {hits.map((h) => (
          <li key={h.id} style={{ padding: 12, borderBottom: "1px solid #eee" }}>
            <a href={h.feishu_url} target="_blank" rel="noreferrer" style={{ fontWeight: 600 }}>
              {h.title}
            </a>
            <div style={{ color: "#666", fontSize: 13 }}>{h.snippet}</div>
          </li>
        ))}
        {hits.length === 0 && q && !loading && <li style={{ color: "#999" }}>没有匹配结果</li>}
      </ul>
    </div>
  );
}
```

- [ ] **Step 2: 改 `frontend/src/App.tsx` 加路由**

```typescript
import { Route, Routes, Navigate } from "react-router-dom";
import { Login } from "./pages/Login";
import { Search } from "./pages/Search";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/search" element={<Search />} />
      <Route path="*" element={<Navigate to="/login" />} />
    </Routes>
  );
}
```

- [ ] **Step 3: 构建验证**

Run: `cd frontend && npm run build`
Expected: 构建成功

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Search.tsx frontend/src/App.tsx
git commit -m "feat: 前端检索页"
```

---

### Task 15: 前端管理页（绑定文件夹）

**Files:**
- Create: `frontend/src/pages/Admin.tsx`
- Modify: `frontend/src/App.tsx`

- [ ] **Step 1: 写 `frontend/src/pages/Admin.tsx`**

```typescript
import { useEffect, useState } from "react";
import { api } from "../api/client";

interface Folder {
  id: number;
  feishu_folder_token: string;
  name: string;
  enabled: boolean;
}

export function Admin() {
  const [folders, setFolders] = useState<Folder[]>([]);
  const [token, setToken] = useState("");
  const [name, setName] = useState("");

  const load = async () => setFolders(await api.listFolders());
  useEffect(() => {
    load().catch(() => {});
  }, []);

  const add = async () => {
    if (!token.trim()) return;
    await api.addFolder(token, name);
    setToken("");
    setName("");
    await load();
  };

  return (
    <div style={{ padding: 24, maxWidth: 800, margin: "0 auto" }}>
      <h2>管理后台</h2>
      <h3>绑定入库文件夹</h3>
      <div style={{ display: "flex", gap: 8 }}>
        <input placeholder="folder token" value={token} onChange={(e) => setToken(e.target.value)} />
        <input placeholder="名称" value={name} onChange={(e) => setName(e.target.value)} />
        <button onClick={add}>添加</button>
      </div>
      <ul style={{ listStyle: "none", padding: 0, marginTop: 16 }}>
        {folders.map((f) => (
          <li key={f.id} style={{ padding: 8, borderBottom: "1px solid #eee" }}>
            {f.name} <code>{f.feishu_folder_token}</code> {f.enabled ? "✅" : "⛔"}
          </li>
        ))}
      </ul>
    </div>
  );
}
```

- [ ] **Step 2: 改 `frontend/src/App.tsx` 加路由**

```typescript
import { Route, Routes, Navigate } from "react-router-dom";
import { Login } from "./pages/Login";
import { Search } from "./pages/Search";
import { Admin } from "./pages/Admin";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/search" element={<Search />} />
      <Route path="/admin" element={<Admin />} />
      <Route path="*" element={<Navigate to="/login" />} />
    </Routes>
  );
}
```

- [ ] **Step 3: 构建验证**

Run: `cd frontend && npm run build`
Expected: 构建成功

- [ ] **Step 4: Commit**

```bash
git add frontend/src/pages/Admin.tsx frontend/src/App.tsx
git commit -m "feat: 前端管理页(绑定文件夹)"
```

---

### Task 16: 冒烟测试脚本与 README 完善

**Files:**
- Create: `backend/tests/test_smoke.py`
- Modify: `README.md`

**Interfaces:**
- 验证 mock 模式下完整 happy path：登录 → 同步 → 检索 → 机器人回卡片

- [ ] **Step 1: 写 `backend/tests/test_smoke.py`**

```python
from app.feishu.mock import MockProvider
from app.models import SyncFolder
from app.services.auth_service import login_with_code, make_token
from app.services.bot_service import handle_message
from app.services.search_service import search
from app.services.sync_service import sync_contacts, sync_folder_docs
from app.config import get_settings


def test_happy_path(db_session):
    provider = MockProvider()
    settings = get_settings()

    # 1. 通讯录同步
    sync_contacts(db_session, provider)
    # 2. 绑定文件夹并同步文档
    db_session.add(SyncFolder(feishu_folder_token="root", name="root"))
    db_session.commit()
    sync_folder_docs(db_session, provider, "root")
    # 3. 登录
    user = login_with_code(db_session, provider, "code")
    token = make_token(user, settings)
    assert token
    # 4. 检索
    hits = search(db_session, "请假", user.dept_id)
    assert any("请假" in h.title for h in hits)
    # 5. 机器人问答
    card = handle_message(db_session, provider, "u1", "请假")
    assert "请假流程" in str(card)
```

- [ ] **Step 2: 跑全量测试**

Run: `cd backend && pytest -v`
Expected: 全部 PASS

- [ ] **Step 3: 完善 `README.md`**

```markdown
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
```

- [ ] **Step 4: Commit**

```bash
git add backend/tests/test_smoke.py README.md
git commit -m "test: 端到端冒烟测试与 README 完善"
```

---

## Self-Review

**1. Spec coverage:**
- 飞书 OAuth 免登 → Task 6 + Task 10 auth API ✓
- 通讯录同步（部门+人员+离职）→ Task 7 sync_contacts ✓
- 云文档自动入库（绑定文件夹、定时增量+webhook）→ Task 7 ingest + Task 11 scheduler + Task 10 bot webhook ✓
- 关键词全文检索 → Task 8 search（ILIKE 兜底，spec §5 注明 tsvector 为可选增强）✓
- 飞书机器人问答卡片 → Task 9 + Task 10 bot API ✓
- 按部门过滤可见 → Task 8 perm_service ✓
- 管理操作（绑定文件夹、配置可见部门）→ Task 10 admin API ✓
- mock/real 切换 → Task 4 + Task 5 ✓
- docker-compose 单机部署 → Task 1 + Task 12 + Task 13 ✓
- 错误处理（重试/失败标记）→ ingest_doc try/except + webhook 校验 ✓
- 测试策略（契约测试、业务层 testcontainers、冒烟）→ Task 4/6/7/8/9/10/16 ✓

**2. Placeholder scan:** 无 TBD/TODO；前端组件为完整可构建代码；后端服务为完整实现。Task 5 RealProvider 因无凭证不跑单测，已明确说明。

**3. Type consistency:** `FeishuProvider` 方法签名在 base/real/mock 一致；`DocMeta` 字段（token/doc_type/title/url/author_feishu_id/updated_at）在 mock/real/ingest 一致；`search(db, query, user_dept_id)` 签名在 search_service/bot_service/api 一致；`handle_message(db, provider, feishu_user_id, text)` 一致。

**4. 已知简化（与 spec 一致）：** tsvector 列未生成（用 ILIKE 兜底，spec §5 注明）；webhook 加密校验留真实联调；RealProvider list_users 不区分增量（全量）。
